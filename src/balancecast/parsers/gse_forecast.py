"""Parser for GSE official forecast electricity balances (page 66), 2019+.

Each file is a multi-page Excel export in Georgian. Observed layout (2019-2026 files):
blocks of four pages - the balance, power-plant participation, small-HPP participation,
company/direct-consumer participation - first for the calendar year (12 months + total,
energy in მლნკვტსთ = GWh) and then for each quarter (per month: energy მლნკვტსთ, minimum and
maximum capacity მგვტ = MW).

Cells are placed by the PDF ruling lines (grid) and by the header block of each table:
* annual table: the header must hold the 12 month names exactly once, in order, plus one
  total column (სულ);
* quarterly table: per month group the header must read თვე / მინიმ(უმი) / მაქსიმ(უმი),
  the month names must be the three months of the quarter in the page title, in order;
otherwise StructureError. Every numeric token must fall in a data column of a labelled row;
anything else is an error issue. Blank cells stay blank. Nothing is guessed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal

import pdfplumber

from .calendar import KA, month_number
from .gse_actual import _band, _cluster
from .numbers import parse_number

FORECAST_PARSER_VERSION = "gse-forecast-pdf/0.2.0"
_NUMERIC = re.compile(r"^[\-\u2212]?[\d.,]+$")
MERGE_GAP = 3.0
QUARTERS = {1: (1, 2, 3), 2: (4, 5, 6), 3: (7, 8, 9), 4: (10, 11, 12)}
KIND_WORDS = {"თვე": "energy", "მინიმუმი": "min", "მინიმ.": "min", "მაქსიმუმი": "max", "მაქსიმ.": "max"}
UNIT_OF = {"energy": "მლნკვტსთ", "min": "მგვტ", "max": "მგვტ"}


class StructureError(ValueError):
    pass


@dataclass
class Issue:
    severity: str
    code: str
    message: str
    page: int | None = None
    row_label: str | None = None
    column: str | None = None

    def as_dict(self):
        return self.__dict__.copy()


@dataclass
class FCell:
    page: int
    table_no: int          # table index on the page (1-based)
    section: str           # supply | consumption | (empty for participation pages)
    row_no: int            # row order within the page
    label: str
    column: str            # "01".."12" | "total" | "01:energy" | "01:min" | "01:max"
    month: int | None
    measure: str           # energy | min | max
    unit: str
    raw: str | None
    value: Decimal | None
    status: str
    x: float | None = None
    top: float | None = None
    printed_no: str | None = None  # the printed "#" cell of the row (consumer pages), verbatim


@dataclass
class ForecastPage:
    page: int
    title: str
    page_kind: str         # balance | plants | small_hpp | consumers
    period: str            # year | q1..q4
    year: int


@dataclass
class ParsedForecast:
    year: int
    pages: list[ForecastPage] = field(default_factory=list)
    cells: list[FCell] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)
    parser_version: str = FORECAST_PARSER_VERSION

    @property
    def errors(self):
        return [i for i in self.issues if i.severity == "error"]


def _reading_order(ws: list, fs: float) -> list:
    """Words in reading order: lines clustered by top (tolerance 0.4 font size), then left to right."""
    lines: list[list] = []
    for w in sorted(ws, key=lambda w: w["top"]):
        if lines and w["top"] - lines[-1][0]["top"] <= 0.4 * fs:
            lines[-1].append(w)
        else:
            lines.append([w])
    return [w for line in lines for w in sorted(line, key=lambda w: w["x0"])]


def _page_kind(title: str) -> str:
    if "ელექტროსადგურების მონაწილეობა" in title:
        return "plants"
    if "მცირე ჰესების" in title:
        return "small_hpp"
    if "კომპანიების" in title and "მომხმარებლების" in title:
        return "consumers"
    if "საპროგნოზო ბალანსი" in title:
        return "balance"
    raise StructureError(f"unknown page title {title!r}")


def _period(sub: str, year: int) -> str:
    if re.fullmatch(rf"{year}\s*(კალენდარული\s+)?წელი", sub.strip()):
        return "year"
    months = [month_number(t) for t in re.split(r"[\s\-]+", sub) if month_number(t)]
    for q, ms in QUARTERS.items():
        if months == [ms[0], ms[-1]]:
            return f"q{q}"
    raise StructureError(f"unknown period {sub!r}")


def _norm_title(text: str) -> str:
    return re.sub(r"\s+", " ", text).replace("სიმძლა ვრის", "სიმძლავრის").replace("სა პროგნოზო", "საპროგნოზო") \
        .replace("ბა ლა ნსი", "ბალანსი").replace("კომპა ნიების", "კომპანიების").replace("პირდა პირი", "პირდაპირი")


def _is_footer(w, words) -> bool:
    """Legacy-font page footer "gverdi N" ("page N")."""
    if w["text"] == "gverdi":
        return True
    return bool(re.fullmatch(r"\d+", w["text"])) and any(
        o["text"] == "gverdi" and abs(o["top"] - w["top"]) < 2 and 0 < w["x0"] - o["x1"] < 8 for o in words)


def parse_page(words, edges, page_no: int, expected_year: int, out: ParsedForecast) -> None:
    words = [w for w in words if not _is_footer(w, words)]
    if not words:
        out.issues.append(Issue("warning", "empty_page", "only a page-number footer", page_no))
        return
    # all tolerances scale with the page's text size (one 2021 page is printed at ~1/3 scale)
    fs = sorted(w.get("size", 6.0) for w in words)[len(words) // 2]
    k = fs / 6.0
    vx = _cluster([e["x0"] for e in edges if e["orientation"] == "v"], tol=2.5 * k)
    hy = _cluster([e["top"] for e in edges if e["orientation"] == "h"], tol=1.5 * k)
    if len(vx) < 10 or len(hy) < 5:
        raise StructureError(f"page {page_no}: no table grid ({len(vx)}x{len(hy)})")
    # title: the first two text lines of the page
    lines: dict[int, list[dict]] = {}
    for w in sorted(words, key=lambda w: (w["top"], w["x0"])):
        key = next((t for t in lines if abs(t - w["top"]) <= 0.4 * fs), w["top"])
        lines.setdefault(key, []).append(w)
    tops = sorted(lines)
    title = _norm_title(" ".join(w["text"] for w in lines[tops[0]]))
    kind = _page_kind(title)
    # period text: "2026 წელი", "2026 წლის იანვარი - მარტი" or, on some annual pages, only
    # "2026 კალენდარული წელი" in the table header. Searched in the text above the first month header.
    # the table's month header: a line with >= 6 month names (annual) or months preceded by "წ." (quarterly)
    cand = []
    for t in tops:
        ln = sorted(lines[t], key=lambda w: w["x0"])
        n_month = sum(w["text"] in KA for w in ln)
        dotted = any(a["text"] == "წ." and b["text"] in KA for a, b in zip(ln, ln[1:]))
        if n_month >= 6 or dotted:
            cand.append(min(w["top"] for w in ln))
    first_month_top = min(cand, default=None)
    if first_month_top is None:
        raise StructureError(f"page {page_no}: no month header")
    head = " ".join(w["text"] for w in sorted(words, key=lambda w: (round(w["top"]), w["x0"]))
                    if w["top"] < first_month_top - 0.2 * fs and w["top"] > tops[0] + 0.3 * fs)
    m = re.search(r"(20\d\d)\s+წლის\s+(\S+?)\s*-\s*(\S+)", head) or re.search(r"(20\d\d)\s+(?:კალენდარული\s+)?წელი", head)
    if not m:
        raise StructureError(f"page {page_no}: no period text in {head[:80]!r}")
    period = _period(m.group(0), int(m.group(1)))
    title_year = int(m.group(1))
    # the table header carries the year again ("2026 წ. იანვარი", "2026 კალენდარული წელი"); it must equal the
    # inventory year. A different year in the page title alone is a source inconsistency, recorded as a warning.
    # year tokens of the table header: "2026 წ. <month>" (quarterly) or "2026 კალენდარული წელი" (annual)
    header_years = set()
    for t in tops:
        ln = sorted(lines[t], key=lambda w: w["x0"])
        for a, b, c in zip(ln, ln[1:], ln[2:] + [{"text": ""}]):
            if re.fullmatch(r"20\d\d", a["text"]) and abs(a["top"] - b["top"]) < 0.3 * fs and a["top"] >= first_month_top - 2 * fs \
                    and ((b["text"] == "წ." and c["text"] in KA) or b["text"] == "კალენდარული"):
                header_years.add(int(a["text"]))
    # Source inconsistencies seen in official files: a stale year in the page title or in one table header
    # (e.g. 2026 edition, page 14 titled 2025). Accepted with a warning only if the page also states the
    # inventory year; a page that never states it fails.
    stated = header_years | {title_year}
    if expected_year not in stated:
        raise StructureError(f"page {page_no}: page never states {expected_year} (title {title_year}, "
                             f"headers {sorted(header_years)})")
    if stated != {expected_year}:
        out.issues.append(Issue("warning", "page_year_inconsistent",
                                f"title {title_year}, table headers {sorted(header_years)}; inventory {expected_year}",
                                page_no))
    out.pages.append(ForecastPage(page_no, title, kind, period, expected_year))
    title_tops = {t for t in tops if t < first_month_top - 2 * fs}

    nb = len(vx) - 1
    rows: dict[int, dict[int, list[dict]]] = {}
    for w in words:
        if any(abs(w["top"] - t) <= 0.4 * fs for t in title_tops):
            continue
        r = _band((w["top"] + w.get("bottom", w["top"] + 6)) / 2, hy)
        c = _band((w["x0"] + w["x1"]) / 2, vx)
        if r is None or c is None:
            if _NUMERIC.match(w["text"]) and not re.fullmatch(r"20\d\d", w["text"]):
                out.issues.append(Issue("error", "number_outside_grid", w["text"], page_no))
            continue
        rows.setdefault(r, {}).setdefault(c, []).append(w)

    colmap: dict[int, tuple[str, int | None, str]] | None = None
    header_words: list[tuple[int, dict]] = []   # (band, word) collected since the last data row
    section, table_no, row_no, in_data = "", 0, 0, False
    if kind == "balance":
        # the supply heading sits above the first table, inside the title area
        page_text = " ".join(w["text"] for w in sorted(words, key=lambda w: (w["top"], w["x0"])))
        if "ელექტროენერგიის მიწოდება" not in page_text:
            raise StructureError(f"page {page_no}: balance page without the supply heading")
        section = "supply"

    def build_colmap():
        nonlocal colmap
        month_ws = [(c, w) for c, w in header_words if w["text"] in KA]
        if period != "year":  # only "2026 წ. იანვარი"-style group headers, not the page subtitle
            month_ws = [(c, w) for c, w in month_ws if any(
                o["text"] == "წ." and abs(o["top"] - w["top"]) < 0.3 * fs and 0 <= w["x0"] - o["x1"] < fs
                for _, o in header_words)]
        kind_ws = [(c, w) for c, w in header_words if w["text"] in KIND_WORDS]
        total_ws = [(c, w) for c, w in header_words if w["text"] == "სულ"]
        new: dict[int, tuple[str, int | None, str]] = {}
        if period == "year":
            ms = sorted(month_ws, key=lambda cw: cw[1]["x0"])
            if [month_number(w["text"]) for _, w in ms] != list(range(1, 13)) or len({c for c, _ in ms}) != 12:
                raise StructureError(f"page {page_no}: annual header months {[w['text'] for _, w in ms]}")
            if len(total_ws) != 1 or total_ws[0][0] <= max(c for c, _ in ms):
                raise StructureError(f"page {page_no}: annual header needs one total column after December: "
                                 f"{[(c, w['text'], round(w['top'])) for c, w in total_ws]}")
            for c, w in ms:
                new[c] = (f"{month_number(w['text']):02d}", month_number(w["text"]), "energy")
            new[total_ws[0][0]] = ("total", None, "energy")
        else:
            ks = sorted(kind_ws, key=lambda cw: cw[1]["x0"])
            kinds = [KIND_WORDS[w["text"]] for _, w in ks]
            if kinds != ["energy", "min", "max"] * 3 or len({c for c, _ in ks}) != 9:
                raise StructureError(f"page {page_no}: quarterly header kinds {kinds}")
            ms = sorted(month_ws, key=lambda cw: cw[1]["x0"])
            want = list(QUARTERS[int(period[1])])
            if [month_number(w["text"]) for _, w in ms] != want:
                raise StructureError(f"page {page_no}: quarter months {[w['text'] for _, w in ms]} != {want}")
            for g in range(3):
                group = ks[3 * g:3 * g + 3]
                lo, hi = group[0][0], group[2][0]
                mcols = [c for c, w in ms if lo <= c <= hi]
                if len(mcols) != 1:
                    raise StructureError(f"page {page_no}: month {want[g]} not over its column group")
                for c, w in group:
                    k = KIND_WORDS[w["text"]]
                    new[c] = (f"{want[g]:02d}:{k}", want[g], k)
        if colmap is not None and new != colmap:
            raise StructureError(f"page {page_no}: second table header differs from the first")
        colmap = new

    def in_data_row_like(cells):
        # a label row such as "მ.შ. 2025 წ. თელმიკოდან ..." inside a table with all values blank
        return in_data and colmap is not None and any(c < min(colmap) for c in cells)

    for r in sorted(rows):
        cells = rows[r]
        numeric_in = {c: ws for c, ws in cells.items()
                      if any(_NUMERIC.match(w["text"]) and not re.fullmatch(r"20\d\d", w["text"]) for w in ws)}
        if not numeric_in and any(re.fullmatch(r"20\d\d", w["text"]) for ws in cells.values() for w in ws) \
                and not in_data_row_like(cells):
            # "2026 კალენდარული წელი" / "2026 წ. იანვარი" header lines: header text, never data
            if in_data:
                header_words, in_data = [], False
            header_words += [(c, w) for c, ws in cells.items() for w in ws]
            continue
        has_header_word = any(w["text"] in KA or w["text"] in KIND_WORDS or w["text"] == "დასახელება"
                              for ws in cells.values() for w in ws)
        if has_header_word:
            if in_data:  # a new table starts
                header_words, in_data = [], False
            header_words += [(c, w) for c, ws in cells.items() for w in ws]
            continue
        if colmap is None or not in_data:
            # first non-header row after a header block: fix the column map
            if header_words and (colmap is None or not in_data) and numeric_in:
                build_colmap()
                table_no += 1
                in_data = True
        first_data = min(colmap) if colmap else nb
        printed_no = None
        lcols = sorted(c for c, ws in cells.items() if c < first_data and ws)
        lead = []
        if kind == "consumers" and lcols:
            # the printed "#" of a consumer row: its own cell (2019, 2022-2026) or, where the page has no
            # ruling line, glued to the name ("10შპს ..." in 2021); kept verbatim in printed_no
            first = _reading_order(cells[lcols[0]], fs)
            m = re.fullmatch(r"(\d{1,3})(?=\D|$)\s*(.*)", first[0]["text"]) if first else None
            if m and (len(lcols) >= 2 or m.group(2) or len(first) > 1):
                printed_no = m.group(1)
                lead = ([m.group(2)] if m.group(2) else []) + [w["text"] for w in first[1:]]
                lcols = lcols[1:] if len(lcols) >= 2 else []
        label = " ".join(lead + [w["text"] for c in lcols for w in _reading_order(cells[c], fs)]
                         if printed_no else
                         [w["text"] for w in _reading_order([w for c in lcols for w in cells[c]], fs)]).strip()
        data = {c: ws for c, ws in cells.items() if colmap and c in colmap}
        stray = {c: ws for c, ws in cells.items() if c >= first_data and (not colmap or c not in colmap)}
        if not in_data:
            # text between tables: section headings ("ელექტროენერგიის მიწოდება / მოხმარება"), unit notes
            txt = " ".join(w["text"] for ws in cells.values() for w in sorted(ws, key=lambda w: w["x0"]))
            if "მიწოდება" in txt and "ელექტროენერგიის" in txt:
                section = "supply"
            elif "მოხმარება" in txt and "ელექტროენერგიის" in txt:
                section = "consumption"
            if any(_NUMERIC.match(w["text"]) and not re.fullmatch(r"20\d\d", w["text"])
                   for ws in cells.values() for w in ws):
                out.issues.append(Issue("error", "number_before_table", txt, page_no))
            continue
        for c, ws in stray.items():
            out.issues.append(Issue("error", "outside_columns", " ".join(w["text"] for w in ws), page_no, label))
        if not data and not label:
            continue
        if not label:
            out.issues.append(Issue("error", "unlabelled_numbers",
                                    " ".join(w["text"] for ws in data.values() for w in ws), page_no))
            continue
        if not data:
            if label in ("ელექტროენერგიის მიწოდება", "ელექტროენერგიის მოხმარება"):
                # section heading between the two tables of a balance page
                section = "supply" if label.endswith("მიწოდება") else "consumption"
                header_words, in_data = [], False
                continue
            # any other label-only row inside a table: recorded, no cells
            out.issues.append(Issue("warning", "label_without_values", label, page_no))
            continue
        row_no += 1
        for c, (col, month, measure) in sorted(colmap.items()):
            ws = sorted(data.get(c, []), key=lambda w: w["x0"])
            base = dict(page=page_no, table_no=table_no, section=section, row_no=row_no, label=label,
                        printed_no=printed_no, column=col, month=month, measure=measure, unit=UNIT_OF[measure])
            if not ws:
                out.cells.append(FCell(**base, raw=None, value=None, status="blank"))
                continue
            raw = " ".join(w["text"] for w in ws)
            single = max(w["top"] for w in ws) - min(w["top"] for w in ws) < 0.3 * fs
            adjacent = all(b["x0"] - a["x1"] < MERGE_GAP * k for a, b in zip(ws, ws[1:]))
            if not (single and adjacent and all(_NUMERIC.match(w["text"]) for w in ws)):
                out.issues.append(Issue("error", "bad_cell", raw, page_no, label, col))
                out.cells.append(FCell(**base, raw=raw, value=None, status="failed", x=ws[0]["x0"], top=ws[0]["top"]))
                continue
            try:
                val = parse_number(raw)
            except ValueError as e:
                out.issues.append(Issue("error", "unparseable_number", str(e), page_no, label, col))
                out.cells.append(FCell(**base, raw=raw, value=None, status="failed", x=ws[0]["x0"], top=ws[0]["top"]))
                continue
            out.cells.append(FCell(**base, raw=raw, value=val, status="value", x=ws[0]["x0"], top=ws[0]["top"]))
    if colmap is None or row_no == 0:
        raise StructureError(f"page {page_no}: no data table")
    if kind == "balance" and section != "consumption":
        raise StructureError(f"page {page_no}: balance page without the consumption table")


_UNIT_LIKE = re.compile(r"\w{0,3}(?:კვტ|გვტ|მვტ|ვტსთ)")


def unit_markers(chars: list) -> tuple[int, int, list[str]]:
    """Count printed unit labels on a page from its characters.

    Lines are rebuilt from characters (same size, tops within 0.15 font size) because the
    quarterly headers print "ენერგია" and "(მლნ.კვტ.სთ)" interleaved, which word extraction merges.
    Returns (energy labels "მლნკვტსთ", capacity labels "მგვტ", any other unit-like strings)."""
    if not chars:
        return 0, 0, []
    fs = sorted(c["size"] for c in chars)[len(chars) // 2]
    lines: list[list] = []
    for c in sorted(chars, key=lambda c: c["top"]):
        for line in lines:
            if abs(line[0]["top"] - c["top"]) <= 0.15 * fs and line[0]["size"] == c["size"]:
                line.append(c)
                break
        else:
            lines.append([c])
    txt = [re.sub(r"[\s().]", "", "".join(c["text"] for c in sorted(l, key=lambda c: c["x0"]))) for l in lines]
    e = sum(t.count("მლნკვტსთ") for t in txt)
    m = sum(t.count("მგვტ") for t in txt)
    other = [x for t in txt for x in _UNIT_LIKE.findall(t.replace("მლნკვტსთ", "|").replace("მგვტ", "|"))]
    return e, m, other


def check_units(out: ParsedForecast, page_no: int, chars: list) -> None:
    """Fail unless the printed units match the fixed UNIT_OF mapping of this page's layout:
    annual pages state the energy unit and no capacity unit; quarterly pages state the energy unit
    and one capacity unit per min/max group pair (3 per table)."""
    pg = next(p for p in out.pages if p.page == page_no)
    tables = max((c.table_no for c in out.cells if c.page == page_no), default=0)
    e, m, other = unit_markers(chars)
    ok = not other and e >= 1 and (m == 0 if pg.period == "year" else m == 3 * tables)
    if not ok:
        raise StructureError(f"page {page_no}: printed units not as expected for a {pg.period} page "
                             f"(energy labels {e}, capacity labels {m}, tables {tables}, other {other})")


def parse_pdf(path, expected_year: int) -> ParsedForecast:
    out = ParsedForecast(expected_year)
    with pdfplumber.open(path) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            words = page.extract_words(keep_blank_chars=False, extra_attrs=["fontname", "size"])
            if not words:
                out.issues.append(Issue("warning", "empty_page", "page has no text", i))
                continue
            n = len(out.pages)
            parse_page(words, page.edges, i, expected_year, out)
            if len(out.pages) > n:
                check_units(out, i, page.chars)
    return out
