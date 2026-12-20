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
KNOWN_UNITS = {"mln.kwh": "GWh"}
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
    return t.lower() == "total" or (year is not None and t == str(year))


def parse_words(words, expected_year: int | None = None) -> ParsedBalance:
    rows = _group_rows(words)
    title = None
    year = unit = None
    header_idx, header = None, None
    for i, r in enumerate(rows):
        text = " ".join(w["text"] for w in r)
        if title is None and "BALANCE" in text.upper():
            title = text
            m = re.search(r"(19|20)\d{2}", text)
            year = int(m.group(0)) if m else None
        um = re.search(r"\(([^)]*kwh[^)]*)\)", text, re.I)
        if um and unit is None:
            unit = um.group(1)
        months = [w for w in r if month_number(w["text"])]
        if len(months) >= 6:
            header_idx = i
            top = r[0]["top"]
            totals = [w for w in words if abs(w["top"] - top) <= 14 and _is_total_word(w, year)
                      and w["x0"] > max(m["x1"] for m in months)]
            header = (months, totals)
            break
    if title is None or year is None:
        raise StructureError("title with reference year not found")
    if expected_year is not None and year != expected_year:
        raise StructureError(f"title year {year} does not match expected year {expected_year} from source inventory")
    if unit is None:
        raise StructureError("measurement unit not found")
    if unit.strip().lower() not in KNOWN_UNITS:
        raise StructureError(f"unsupported unit {unit!r}")
    if header is None:
        raise StructureError("month header row not found: unexpected document structure")
    months, totals = header
    nums = [month_number(w["text"]) for w in months]
    missing = sorted(set(range(1, 13)) - set(nums))
    dups = sorted({n for n in nums if nums.count(n) > 1})
    if missing or dups:
        raise StructureError(f"month header incomplete: missing={missing} duplicated={dups}")
    if len(totals) != 1:
        raise StructureError(f"expected exactly one total column header, found {len(totals)}")

    centers = [(f"{month_number(w['text']):02d}", (w["x0"] + w["x1"]) / 2) for w in months]
    centers.append(("total", (totals[0]["x0"] + totals[0]["x1"]) / 2))
    centers.sort(key=lambda c: c[1])
    cols = [c for c, _ in centers]
    if cols != [f"{m:02d}" for m in range(1, 13)] + ["total"]:
        raise StructureError(f"unexpected column order {cols}")
    edges = [x for _, x in centers]
    spacing = min(b - a for a, b in zip(edges, edges[1:]))
    accept = 0.40 * spacing  # leaves a gap zone between columns: ambiguous tokens become errors
    first_left = min(w["x0"] for w in months) - 8

    def col_for(x0: float, x1: float) -> str | None:
        """Nearest column by horizontal centre; GSE alignment varies by year
        (right-aligned decimals, centred integers), so edges are not reliable."""
        xc = (x0 + x1) / 2
        best = min(range(len(edges)), key=lambda k: abs(edges[k] - xc))
        return cols[best] if abs(edges[best] - xc) <= accept else None

    out = ParsedBalance(title=title, year=year, unit=unit, columns=cols)
    row_no = 0
    parent_label = ""
    seen_labels: dict[str, int] = {}
    for r in rows[header_idx + 1:]:
        if any(month_number(w["text"]) for w in r) and sum(bool(month_number(w["text"])) for w in r) >= 6:
            raise StructureError("second month header found: multi-table layout not supported")
        label_words = [w for w in r if w["x1"] <= first_left]
        num_words = [w for w in r if w not in label_words]
        label = " ".join(w["text"] for w in label_words).strip()
        if not label:
            if num_words:
                out.issues.append(Issue("error", "unlabelled_numbers", " ".join(w["text"] for w in num_words),
                                        top=r[0]["top"]))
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

        groups: list[list[dict]] = []
        failed_cols: set[str] = set()
        for w in num_words:
            if not _NUMERIC.match(w["text"]):
                c = col_for(w["x0"], w["x1"])
                out.issues.append(Issue("error", "non_numeric_token", repr(w["text"]), qualified, c, w["x0"], w["top"]))
                if c:
                    failed_cols.add(c)
                continue
            if groups and w["x0"] - groups[-1][-1]["x1"] < MERGE_GAP and len(groups[-1][-1]["text"].lstrip("-")) <= 3 \
                    and not any(ch in groups[-1][-1]["text"] for ch in ",."):
                groups[-1].append(w)
            else:
                groups.append([w])
        by_col: dict[str, list[dict]] = {}
        for g in groups:
            text = " ".join(x["text"] for x in g)
            c = col_for(g[0]["x0"], g[-1]["x1"])
            if c is None:
                out.issues.append(Issue("error", "outside_columns", text, qualified, None, g[0]["x0"], g[0]["top"]))
            elif c in by_col:
                out.issues.append(Issue("error", "multiple_values_in_cell", text, qualified, c, g[0]["x0"], g[0]["top"]))
                failed_cols.add(c)
            else:
                by_col[c] = g
        for c in cols:
            ws = by_col.get(c)
            raw = " ".join(w["text"] for w in ws) if ws else None
            x = ws[0]["x0"] if ws else None
            top = ws[0]["top"] if ws else None
            if c in failed_cols:
                out.cells.append(Cell(row_no, label, qualified, c, raw, None, "failed", x, top))
                continue
            try:
                val = parse_number(raw)
            except ValueError as e:
                out.issues.append(Issue("error", "unparseable_number", str(e), qualified, c, x, top))
                out.cells.append(Cell(row_no, label, qualified, c, raw, None, "failed", x, top))
                continue
            out.cells.append(Cell(row_no, label, qualified, c, raw, val, "blank" if val is None else "value", x, top))
    if row_no == 0:
        raise StructureError("no data rows found")
    return out


def parse_pdf(path, expected_year: int | None = None) -> ParsedBalance:
    with pdfplumber.open(path) as pdf:
        if len(pdf.pages) != 1:
            raise StructureError(f"expected 1 page, got {len(pdf.pages)}")
        words = pdf.pages[0].extract_words(keep_blank_chars=False)
    return parse_words(words, expected_year)


def expected_months(file_name: str, year: int) -> list[str]:
    """Months a GSE annual file is expected to cover.

    Current-year files are named like `2026_11_Eng.pdf` (data to November);
    completed years have opaque names and cover 12 months. Returns column ids."""
    m = re.search(rf"{year}_(\d{{2}})_", file_name)
    last = int(m.group(1)) if m else 12
    if not 1 <= last <= 12:
        raise StructureError(f"invalid month in file name {file_name!r}")
    return [f"{i:02d}" for i in range(1, last + 1)]
