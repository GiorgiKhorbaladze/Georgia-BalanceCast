"""Parser for GSE annual actual electricity balance PDFs (page 125, English edition).

Each file is a one-page Excel export: rows = balance items / plants, columns =
January..December + annual total, unit "Mln.kWh" (= GWh). Cells are located by
word coordinates relative to the month header.

Strictness (QA PR #2):
* the header must contain each month January..December exactly once and exactly
  one total column (labelled "Total" or the year), otherwise StructureError;
* title year and unit are mandatory; the unit must be a known unit;
* an optional expected year (from the source inventory) must match the title;
* every numeric token must land in exactly one known column; anything else is an
  ERROR-severity issue and the affected cell gets status "failed" - never dropped
  silently and never confused with a blank cell.
Cell status: "value" (parsed number), "blank" (nothing printed), "failed".
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal

import pdfplumber

from .. import PARSER_VERSION
from .calendar import month_number
from .numbers import parse_number

ROW_TOL = 3.0
MERGE_GAP = 3.0
KNOWN_UNITS = {"mln.kwh": "GWh", "mlnkvtst": "GWh", "mln.kvtst": "GWh", "მლნკვტსთ": "GWh", "მლნ.კვტ.სთ": "GWh"}
TITLE_WORDS = ("BALANCE", "BALANSI", "ბალანსი")  # EN, KA legacy-font, KA Unicode
_UNIT = re.compile(r"\(([^)]*(?:kwh|kvtst|კვტ)[^)]*)\)", re.I)
_NUMERIC = re.compile(r"^[\-\u2212]?[\d.,]+$")


class StructureError(ValueError):
    """Document does not have the expected structure; nothing is extracted."""


@dataclass
class Issue:
    severity: str      # error | warning | info
    code: str
    message: str
    row_label: str | None = None
    column: str | None = None
    x: float | None = None
    top: float | None = None

    def as_dict(self):
        return dict(self.__dict__)


@dataclass
class Cell:
    row_no: int
    label: str         # original label as printed
    qualified: str     # label qualified by its parent for "- Import"/"- Export" style rows
    column: str        # "01".."12" or "total"
    raw: str | None
    value: Decimal | None
    status: str = "value"   # value | blank | failed
    x: float | None = None  # page coordinates of the token (PDF points), for traceability
    top: float | None = None


@dataclass
class ParsedBalance:
    title: str
    year: int
    unit: str
    columns: list[str]
    page: int = 1
    cells: list[Cell] = field(default_factory=list)
    excluded_text: list[str] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)
    parser_version: str = PARSER_VERSION

    @property
    def warnings(self) -> list[str]:  # backwards-compatible view
        return [f"{i.severity}:{i.code}: {i.message}" for i in self.issues]

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == "error"]

    def labels(self) -> list[str]:
        seen, out = set(), []
        for c in self.cells:
            if c.row_no not in seen:
                seen.add(c.row_no)
                out.append(c.qualified)
        return out


def _group_rows(words):
    rows: list[list[dict]] = []
    for w in sorted(words, key=lambda w: (w["top"], w["x0"])):
        if rows and abs(rows[-1][0]["top"] - w["top"]) <= ROW_TOL:
            rows[-1].append(w)
        else:
            rows.append([w])
    return [sorted(r, key=lambda w: w["x0"]) for r in rows]


def _is_total_word(w, year):
    t = w["text"].strip()
    return t.lower() in ("total", "sul", "სულ") or (year is not None and t == str(year))


def _cluster(values, tol=2.0, min_count=1):
    """Cluster 1-D coordinates; returns sorted cluster centres with at least min_count members."""
    out = []
    for v in sorted(values):
        if out and v - out[-1][-1] <= tol:
            out[-1].append(v)
        else:
            out.append([v])
    return [sum(c) / len(c) for c in out if len(c) >= min_count]


def _grid(edges):
    """Cell boundaries from the printed table ruling lines.

    Vertical boundaries: x positions of vertical edges; horizontal: y (top) of horizontal edges.
    Double lines (e.g. 125/126) collapse into one boundary."""
    vx = _cluster([e["x0"] for e in edges if e["orientation"] == "v"], tol=2.5)
    hy = _cluster([e["top"] for e in edges if e["orientation"] == "h"], tol=1.5)
    return vx, hy


def _band(v: float, bounds: list[float]) -> int | None:
    for i in range(len(bounds) - 1):
        if bounds[i] <= v < bounds[i + 1]:
            return i
    return None


def parse_words(words, edges, expected_year: int | None = None) -> ParsedBalance:
    """Parse one GSE actual balance page from pdfplumber words and ruling-line edges.

    Placement is by printed cell borders (QA: column placement must not rest on alignment
    heuristics): a token belongs to the grid cell that contains its centre. Text outside the
    table grid (title, unit, day-count line, page footer) is not data and is counted as excluded.
    """
    vx, hy = _grid(edges or [])
    if len(vx) < 15 or len(hy) < 3:
        raise StructureError(f"table grid not found (vertical boundaries={len(vx)}, horizontal={len(hy)})")
    title = None
    year = unit = None
    for r in _group_rows(words):
        text = " ".join(w["text"] for w in r)
        if title is None and any(t in text.upper() for t in TITLE_WORDS):
            title = text
            m = re.search(r"(19|20)\d{2}", text)
            year = int(m.group(0)) if m else None
        um = _UNIT.search(text)
        if um and unit is None:
            unit = um.group(1)
    if title is None or year is None:
        raise StructureError("title with reference year not found")
    if expected_year is not None and year != expected_year:
        raise StructureError(f"title year {year} does not match expected year {expected_year} from source inventory")
    if unit is None:
        raise StructureError("measurement unit not found")
    if unit.strip().lower() not in KNOWN_UNITS:
        raise StructureError(f"unsupported unit {unit!r}")

    # assign every word to a grid cell (row band, column band) by its centre
    cells: dict[tuple[int, int], list[dict]] = {}
    excluded = []
    for w in words:
        xc, yc = (w["x0"] + w["x1"]) / 2, (w["top"] + w.get("bottom", w["top"] + 6)) / 2
        ri, ci = _band(yc, hy), _band(xc, vx)
        if ri is None:
            excluded.append(w)  # above/below the table: title, unit, day counts, footer
            continue
        if ci is None:
            # inside a table row but outside the grid columns: never silently ignored
            cells.setdefault((ri, -1), []).append(w)
            continue
        cells.setdefault((ri, ci), []).append(w)

    # header row: the row band holding the month names
    header_row = None
    for ri in range(len(hy) - 1):
        names = [w for (r, c), ws in cells.items() if r == ri for w in ws if month_number(w["text"])]
        if len(names) >= 6:
            header_row = ri
            break
    if header_row is None:
        raise StructureError("month header row not found: unexpected document structure")
    col_of: dict[int, str] = {}
    month_seen: list[int] = []
    totals = 0
    for (r, c), ws in cells.items():
        if r != header_row:
            continue
        text = " ".join(w["text"] for w in sorted(ws, key=lambda w: w["x0"]))
        m = month_number(text)
        if m:
            month_seen.append(m)
            col_of[c] = f"{m:02d}"
        elif any(_is_total_word(w, year) for w in ws):
            totals += 1
            col_of[c] = "total"
    missing = sorted(set(range(1, 13)) - set(month_seen))
    dups = sorted({n for n in month_seen if month_seen.count(n) > 1})
    if missing or dups:
        raise StructureError(f"month header incomplete: missing={missing} duplicated={dups}")
    if totals != 1:
        raise StructureError(f"expected exactly one total column header, found {totals}")
    ordered = [col_of[c] for c in sorted(col_of)]
    if ordered != [f"{m:02d}" for m in range(1, 13)] + ["total"]:
        raise StructureError(f"unexpected column order {ordered}")
    first_data_col = min(col_of)
    cols = ordered

    out = ParsedBalance(title=title, year=year, unit=unit, columns=cols)
    out.excluded_text = [w["text"] for w in excluded]
    row_no = 0
    parent_label = ""
    seen_labels: dict[str, int] = {}
    for ri in range(header_row + 1, len(hy) - 1):
        row_cells = {c: ws for (r, c), ws in cells.items() if r == ri}
        if not row_cells:
            continue
        label_ws = sorted((w for c, ws in row_cells.items() if 0 <= c < first_data_col for w in ws),
                          key=lambda w: (round(w["top"]), w["x0"]))
        label = " ".join(w["text"] for w in label_ws).strip()
        stray = {c: ws for c, ws in row_cells.items() if (c >= first_data_col and c not in col_of) or c == -1}
        for c, ws in stray.items():
            out.issues.append(Issue("error", "outside_columns", " ".join(w["text"] for w in ws), label or None,
                                    None, ws[0]["x0"], ws[0]["top"]))
        data = {col_of[c]: ws for c, ws in row_cells.items() if c in col_of}
        if not label:
            if data:
                out.issues.append(Issue("error", "unlabelled_numbers",
                                        " ".join(w["text"] for ws in data.values() for w in ws), top=hy[ri]))
            continue
        row_no += 1
        if label.startswith("-"):
            qualified = f"{parent_label} > {label.lstrip('- ').strip()}"
        else:
            parent_label = label
            qualified = label
        n_seen = seen_labels.get(qualified, 0) + 1
        seen_labels[qualified] = n_seen
        if n_seen > 1:
            qualified = f"{qualified} [{n_seen}]"
            out.issues.append(Issue("warning", "repeated_label", f"stored as {qualified!r}", label))
        for c in cols:
            ws = sorted(data.get(c, []), key=lambda w: w["x0"])
            if not ws:
                out.cells.append(Cell(row_no, label, qualified, c, None, None, "blank"))
                continue
            raw = " ".join(w["text"] for w in ws)
            x, top = ws[0]["x0"], ws[0]["top"]
            # tokens of one cell must form a single number (thousands groups are adjacent on one line)
            single_line = len({round(w["top"]) for w in ws}) == 1
            adjacent = all(b["x0"] - a["x1"] < MERGE_GAP for a, b in zip(ws, ws[1:]))
            if not (single_line and adjacent) or not all(_NUMERIC.match(w["text"]) for w in ws):
                code = "non_numeric_token" if not all(_NUMERIC.match(w["text"]) for w in ws) else "multiple_values_in_cell"
                out.issues.append(Issue("error", code, raw, qualified, c, x, top))
                out.cells.append(Cell(row_no, label, qualified, c, raw, None, "failed", x, top))
                continue
            try:
                val = parse_number(raw)
            except ValueError as e:
                out.issues.append(Issue("error", "unparseable_number", str(e), qualified, c, x, top))
                out.cells.append(Cell(row_no, label, qualified, c, raw, None, "failed", x, top))
                continue
            out.cells.append(Cell(row_no, label, qualified, c, raw, val, "value", x, top))
    if row_no == 0:
        raise StructureError("no data rows found")
    return out


def parse_pdf(path, expected_year: int | None = None) -> ParsedBalance:
    with pdfplumber.open(path) as pdf:
        if len(pdf.pages) != 1:
            raise StructureError(f"expected 1 page, got {len(pdf.pages)}")
        page = pdf.pages[0]
        words = page.extract_words(keep_blank_chars=False)
        edges = page.edges
    return parse_words(words, edges, expected_year)


def expected_months(file_name: str, year: int) -> list[str]:
    """Months a GSE annual file is expected to cover.

    Current-year files are named like `2026_11_Eng.pdf` (data to November);
    completed years have opaque names and cover 12 months. Returns column ids."""
    m = re.search(rf"{year}_(\d{{2}})_", file_name)
    last = int(m.group(1)) if m else 12
    if not 1 <= last <= 12:
        raise StructureError(f"invalid month in file name {file_name!r}")
    return [f"{i:02d}" for i in range(1, last + 1)]
