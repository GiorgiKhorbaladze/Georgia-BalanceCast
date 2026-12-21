"""ESCO monthly electricity balance PDFs (esco.ge, 2006 - latest), cell by cell.

Layout (verified on all editions 2006-2026, see docs/evidence/SPOT_CHECK_1B_C.md):
* one table per page, a header row with "დასახელება" and the month names in calendar order, and a "სულ" (total)
  column to the right; 2006 starts in September (ESCO's first month);
* 2006-2018 print Georgian text in legacy Latin-mapped fonts (AcadNusx, AcadMtavr, BolnisiMtavruli); 2019+ use
  Unicode (Sylfaen). Numbers are always plain digits;
* the grid is drawn with filled rectangles: horizontal rules exist on every page, vertical rules from 2007.
  Row bands come from the horizontal rules, column bands from the vertical rules around each header cell, or, where
  the vertical rules are missing (2006), from the midpoints between the header cells;
* thousands are separated by a space ("1 154.883"), extracted as two words and joined here.

Nothing is corrected. A blank cell is `blank`, never zero. Any numeric token that is not inside a column band of a
labelled row is an issue (error), so that the build fails closed unless the token is a reviewed anomaly.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal

from .georgian import decode_acadnusx

PARSER_VERSION = "esco-balance-pdf/0.1.0"

LEGACY_FONTS = ("AcadNusx", "AcadMtavr", "BolnisiMtavruli")
MONTHS_KA = ["იანვარი", "თებერვალი", "მარტი", "აპრილი", "მაისი", "ივნისი", "ივლისი", "აგვისტო", "სექტემბერი",
             "ოქტომბერი", "ნოემბერი", "დეკემბერი"]
NUM = re.compile(r"^-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?$")
THOUSANDS_HEAD = re.compile(r"^-?\d{1,3}$")
THOUSANDS_TAIL = re.compile(r"^\d{3}(?:\.\d+)?$")
CONSUMPTION_START = "მომხმარებლებზე მიწოდება"
TITLE = re.compile(r"ელექტროენერგიის (მიწოდება|მოხმარება)")
UNIT_ANY = re.compile(r"\((?:მლნ|ათას|მლრდ)?(?:კვტ|მვტ|გვტ|ტვტ)(?:სთ)?\)")
UNIT = re.compile(r"\(მლნ?კვტსთ\)")
CODE = re.compile(r"^\d+(?:\.\d+)*\.?$")       # printed row numbering in 2006-2012 ("1.2.1")


class StructureError(Exception):
    pass


@dataclass
class Issue:
    code: str
    message: str
    page: int
    severity: str = "error"


@dataclass
class ECell:
    page: int
    row_no: int            # 1-based row index within the page table
    printed_code: str      # "1.2.1" where printed, else ""
    label: str             # decoded Unicode Georgian label, exactly as printed (spacing normalised to one blank)
    label_raw: str         # label as extracted (legacy Latin letters for 2006-2018)
    column: str            # "01".."12" or "total"
    month: int | None
    raw: str | None        # printed token ("1 154.883" kept with its space)
    value: Decimal | None
    decimals: int | None
    status: str            # value / blank
    section: str = ""      # supply / consumption (the title above the header)


@dataclass
class ParsedEsco:
    year: int
    pages: list[dict] = field(default_factory=list)
    cells: list[ECell] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)
    units: list[tuple] = field(default_factory=list)
    section: str = "supply"
    page_units: list[tuple] = field(default_factory=list)
    other_text: list[tuple] = field(default_factory=list)  # (page, line) of every word not in a cell, labels included  # every unit-like string per printed line     # (page, printed unit) wherever a unit is printed
    parser_version: str = PARSER_VERSION


def _decode(w: dict) -> str:
    if any(f in w["fontname"] for f in LEGACY_FONTS):
        return decode_acadnusx(w["text"])
    return w["text"]


def _cluster(vals: list[float], tol: float) -> list[float]:
    out: list[list[float]] = []
    for v in sorted(vals):
        if out and v - out[-1][-1] <= tol:
            out[-1].append(v)
        else:
            out.append([v])
    return [sum(c) / len(c) for c in out]


def _edges(page):
    hs = _cluster([e["top"] for e in page.edges if e["orientation"] == "h"], 1.5)
    vs = _cluster([e["x0"] for e in page.edges if e["orientation"] == "v"], 1.5)
    return hs, vs


def _header(words):
    """Header row: the word "დასახელება" and the month names to its right on (almost) the same line."""
    anchors = [w for w in words if w["ka"] == "დასახელება"]
    if len(anchors) != 1:
        raise StructureError(f"expected one 'დასახელება' header, found {len(anchors)}")
    a = anchors[0]
    mid = (a["top"] + a["bottom"]) / 2
    same = [w for w in words if abs((w["top"] + w["bottom"]) / 2 - mid) <= 4 and w["x0"] > a["x1"]]
    months = sorted((w for w in same if w["ka"] in MONTHS_KA), key=lambda w: w["x0"])
    idx = [MONTHS_KA.index(w["ka"]) + 1 for w in months]
    if not idx or idx != list(range(idx[0], idx[0] + len(idx))):
        raise StructureError(f"month header not consecutive: {idx}")
    totals = [w for w in words if w["ka"] == "სულ" and abs((w["top"] + w["bottom"]) / 2 - mid) <= 12
              and w["x0"] > months[-1]["x1"]]
    if len(totals) != 1:
        raise StructureError(f"expected one total header right of the months, found {len(totals)}")
    return a, months, idx, totals[0]


def _bands(heads, vs, label_right):
    """Column bands [x0, x1) for the header cells, from the enclosing vertical rules, else midpoints."""
    centers = [(h["x0"] + h["x1"]) / 2 for h in heads]
    bands = []
    for i, c in enumerate(centers):
        left = [v for v in vs if v < c - 3]
        right = [v for v in vs if v > c + 3]
        if left and right and (i == 0 or left[-1] >= centers[i - 1]) and \
                (i == len(centers) - 1 or right[0] <= centers[i + 1]):
            bands.append((left[-1], right[0]))
        else:
            lo = (centers[i - 1] + c) / 2 if i else label_right
            hi = (c + centers[i + 1]) / 2 if i < len(centers) - 1 else c + (c - lo)
            bands.append((lo, hi))
    return bands


def _join_thousands(tokens):
    """[(x0, x1, text)] sorted by x0 -> merged '1' + '154.883' into one token with the printed space kept."""
    out = []
    for t in tokens:
        if out and THOUSANDS_HEAD.match(out[-1][2]) and THOUSANDS_TAIL.match(t[2]) and t[0] - out[-1][1] < 6:
            p = out.pop()
            out.append((p[0], t[1], f"{p[2]} {t[2]}"))
        else:
            out.append(t)
    return out


def _parse_rows(words, rules, bands, cols, page_no, out, used, section):
    first_col = bands[0][0]
    row_no = max([c.row_no for c in out.cells if c.page == page_no], default=0)
    for top, bottom in zip(rules, rules[1:]):
        inside = [w for w in words if top - 0.5 <= (w["top"] + w["bottom"]) / 2 < bottom + 0.5 and id(w) not in used]
        if not inside:
            continue
        lab = sorted((w for w in inside if w["x1"] <= first_col + 1), key=lambda w: (round(w["top"]), w["x0"]))
        right = [w for w in inside if w["x1"] > first_col + 1]
        for w in right:
            w["_cell"] = True
        units = [w for w in right if UNIT.search(w["ka"].replace(".", "").replace(" ", ""))]
        nums = sorted(((w["x0"], w["x1"], w["text"]) for w in right if w not in units), key=lambda t: t[0])
        for w in inside:
            used.add(id(w))
        for u in units:
            out.units.append((page_no, u["ka"]))
        tokens = _join_thousands(nums)
        if units and not tokens:
            lab_text = " ".join(w["ka"] for w in inside if w["x1"] <= first_col + 1)
            t = TITLE.search(lab_text)
            if t:
                out.section = "supply" if t.group(1) == "მიწოდება" else "consumption"
            continue                     # a section title row with the unit
        code = ""
        if lab and CODE.match(lab[0]["ka"]) and len(lab) > 1:
            code, lab = lab[0]["ka"].rstrip("."), lab[1:]
        label = " ".join(w["ka"] for w in lab)
        label_raw = " ".join(w["text"] for w in lab)
        if not tokens and not label:
            continue
        t = TITLE.match(label.replace(" (", "(").split("(")[0].strip())
        if t and not tokens:
            out.section = "supply" if t.group(1) == "მიწოდება" else "consumption"
            continue
        if not label:
            # values in a band without a label (a label printed across two ruled lines): never guessed
            out.issues.append(Issue("values_without_label", f"values {[t[2] for t in tokens]} at y={top:.1f}",
                                    page_no))
            continue
        row_no += 1
        placed = {}
        for x0, x1, raw in tokens:
            c = (x0 + x1) / 2
            hit = [i for i, (lo, hi) in enumerate(bands) if lo - 1 <= c < hi + 1]
            if len(hit) != 1 or not NUM.match(raw.replace(" ", "")):
                out.issues.append(Issue("token_outside_columns", f"row {row_no} '{label}': '{raw}' at x={c:.1f}",
                                        page_no))
                continue
            if hit[0] in placed:
                out.issues.append(Issue("two_tokens_in_cell", f"row {row_no} '{label}' col {cols[hit[0]]}", page_no))
                continue
            placed[hit[0]] = raw
        for i, col in enumerate(cols):
            raw = placed.get(i)
            v = Decimal(raw.replace(" ", "").replace(",", "")) if raw else None
            dec = (len(raw.split(".")[1]) if "." in raw else 0) if raw else None
            out.cells.append(ECell(page_no, row_no, code, label, label_raw, col,
                                   None if col == "total" else int(col), raw, v, dec,
                                   "value" if raw else "blank", out.section))


def parse_page(page, page_no: int, out: ParsedEsco, carry: dict) -> None:
    """`carry` holds the header (centers, columns, section) of the table that continues from the previous page."""
    words = page.extract_words(extra_attrs=["fontname", "size"], keep_blank_chars=False)
    for w in words:
        w["ka"] = _decode(w)
    hs, vs = _edges(page)
    used: set = set()
    anchors = [w for w in words if w["ka"] == "დასახელება"]
    if len(anchors) > 1:
        raise StructureError(f"page {page_no}: {len(anchors)} header rows")
    rules_all = sorted(hs)
    if not rules_all:
        raise StructureError(f"page {page_no}: no horizontal rules")
    last_rule = rules_all[-1]
    header_top = None
    if anchors:
        anchor, months, idx, total = _header(words)
        heads = months + [total]
        header_top = min(w["top"] for w in heads + [anchor])
        header_bottom = max(w["bottom"] for w in heads + [anchor])
        above_text = " ".join(w["ka"] for w in sorted(words, key=lambda w: (round(w["top"]), w["x0"]))
                              if w["bottom"] < header_top)
        # rows above this header continue the previous page's table
        if carry:
            above = [h for h in rules_all if h < header_top - 1]
            if len(above) >= 2:
                bands = _bands_for(carry["centers"], vs, carry["label_right"])
                _parse_rows(words, above, bands, carry["cols"], page_no, out, used, None)
        t = TITLE.findall(above_text)
        if t:
            out.section = "supply" if t[-1] == "მიწოდება" else "consumption"
        section = out.section
        cols = [f"{m:02d}" for m in idx] + ["total"]
        centers = [(h["x0"] + h["x1"]) / 2 for h in heads]
        carry.clear()
        carry.update(centers=centers, cols=cols, label_right=months[0]["x0"] - 2, section=section)
        out.pages.append({"page": page_no, "months": idx, "columns": cols, "section": section})
        below = [h for h in rules_all if h > header_bottom - 1]
        bands = _bands_for(centers, vs, carry["label_right"])
        for w in words:
            if w in heads or w is anchor:
                used.add(id(w))
        _parse_rows(words, below, bands, cols, page_no, out, used, section)
    elif carry:
        bands = _bands_for(carry["centers"], vs, carry["label_right"])
        out.pages.append({"page": page_no, "months": [int(c) for c in carry["cols"] if c != "total"],
                          "columns": carry["cols"], "section": carry["section"], "continued": True})
        _parse_rows(words, rules_all, bands, carry["cols"], page_no, out, used, carry["section"])
    else:
        out.issues.append(Issue("no_table", "page without a table header", page_no, "warning"))
    cell_words = {id(w) for w in words if id(w) in used and w.get("_cell")}
    other: dict = {}
    for w in words:
        if id(w) not in cell_words:
            other.setdefault(round((w["top"] + w["bottom"]) / 4), []).append(w)
    for k in sorted(other):
        out.other_text.append((page_no, " ".join(w["text"] for w in sorted(other[k], key=lambda w: w["x0"]))))
    lines: dict = {}
    for w in words:
        lines.setdefault(round((w["top"] + w["bottom"]) / 4), []).append(w)       # 2 pt buckets
    for ws in lines.values():
        txt = "".join(w["ka"] for w in sorted(ws, key=lambda w: w["x0"])).replace(".", "").replace(" ", "")
        for m in UNIT_ANY.findall(txt):
            out.page_units.append((page_no, m))
    for w in words:
        if id(w) in used or not NUM.match(w["text"].replace(",", "")):
            continue
        if w["top"] > last_rule:
            where = "footer_token"
        elif header_top is not None and w["bottom"] <= header_top + 1:
            where = "token_above_header"        # day counts and helper cells printed above the table header
        else:
            where = "token_outside_table"
        out.issues.append(Issue(where, f"'{w['text']}' at x={w['x0']:.1f} y={w['top']:.1f}", page_no,
                                "error" if where == "token_outside_table" else "warning"))


def _supply_title(words, header_top) -> bool:
    t = " ".join(w["ka"] for w in words if w["bottom"] < header_top)
    return "მიწოდება" in t and t.index("მიწოდება") > t.find("მოხმარება")


def _bands_for(centers, vs, label_right):
    return _bands([{"x0": c, "x1": c} for c in centers], vs, label_right)


def parse_pdf(path, year: int) -> ParsedEsco:
    import pdfplumber
    out = ParsedEsco(year)
    carry: dict = {}
    with pdfplumber.open(path) as pdf:
        for i, page in enumerate(pdf.pages, 1):
            parse_page(page, i, out, carry)
    if not out.pages:
        raise StructureError("no table found")
    # The consumption side starts at "მომხმარებლებზე მიწოდება" in every edition (2006-2010 also print a title,
    # 2011+ only repeat the header); everything before it is the supply side.
    starts = [i for i, c in enumerate(out.cells) if c.label.startswith(CONSUMPTION_START)]
    if not starts:
        raise StructureError(f"no '{CONSUMPTION_START}' row")
    for i, c in enumerate(out.cells):
        c.section = "consumption" if i >= starts[0] else "supply"
    return out
