"""Parser for GSE annual actual electricity balance PDFs (page 125, English edition).

Each file is a one-page Excel export: rows = balance items / plants, columns =
January..December + annual total, unit "Mln.kWh" (= GWh). Cells are located by
word coordinates relative to the month header, so a blank cell is recorded as
blank (value None) and never as zero.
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
_NUMERIC = re.compile(r"^[\-\u2212]?[\d.,]+$")


@dataclass
class Cell:
    row_no: int
    label: str         # original label as printed
    qualified: str     # label qualified by its parent for "- Import"/"- Export" style rows
    column: str        # "01".."12" or "total"
    raw: str | None
    value: Decimal | None


@dataclass
class ParsedBalance:
    title: str
    year: int | None
    unit: str | None
    columns: list[str]
    cells: list[Cell] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    parser_version: str = PARSER_VERSION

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


def parse_words(words) -> ParsedBalance:
    rows = _group_rows(words)
    title = year = unit = None
    header_idx, header = None, None
    for i, r in enumerate(rows):
        text = " ".join(w["text"] for w in r)
        if title is None and ("BALANCE" in text.upper()):
            title = text
            m = re.search(r"(19|20)\d{2}", text)
            year = int(m.group(0)) if m else None
        um = re.search(r"\(([^)]*kwh[^)]*)\)", text, re.I)
        if um and unit is None:
            unit = um.group(1)
        months = [w for w in r if month_number(w["text"])]
        if len(months) >= 10:
            header_idx, header = i, r
            top = r[0]["top"]
            # the annual total header may sit a few points above/below the month header
            extra = [w for w in words if abs(w["top"] - top) <= 14 and w not in r
                     and (w["text"].strip().lower() == "total" or (year and w["text"] == str(year)))
                     and w["x0"] > max(m["x1"] for m in months)]
            header = r + extra[:1]
            break
    if header is None:
        raise ValueError("month header row not found: unexpected document structure")

    centers: list[tuple[str, float]] = []
    for w in header:
        m = month_number(w["text"])
        if m:
            centers.append((f"{m:02d}", (w["x0"] + w["x1"]) / 2))
        elif w["text"].strip().lower() == "total" or (year and w["text"] == str(year)):
            centers.append(("total", (w["x0"] + w["x1"]) / 2))
    if not any(c == "total" for c, _ in centers):
        # older files print the year as the total column header
        pass
    centers.sort(key=lambda c: c[1])
    cols = [c for c, _ in centers]
    edges = [x for _, x in centers]
    first_left = min(w["x0"] for w in header if month_number(w["text"])) - 8

    spacing = min(b - a for a, b in zip(edges, edges[1:]))
    accept = 0.55 * spacing

    def col_for(x0: float, x1: float) -> str | None:
        """Nearest column by horizontal centre; GSE alignment varies by year
        (right-aligned decimals, centred integers), so edges are not reliable."""
        xc = (x0 + x1) / 2
        best = min(range(len(edges)), key=lambda k: abs(edges[k] - xc))
        return cols[best] if abs(edges[best] - xc) <= accept else None

    out = ParsedBalance(title=title or "", year=year, unit=unit, columns=cols)
    row_no = 0
    parent_label = ""
    seen_labels: dict[str, int] = {}
    for r in rows[header_idx + 1:]:
        label_words = [w for w in r if w["x1"] <= first_left]
        num_words = [w for w in r if w not in label_words]
        label = " ".join(w["text"] for w in label_words).strip()
        if not label:
            if num_words:
                out.warnings.append(f"numbers without label at top={r[0]['top']:.0f}")
            continue
        # merge thousand-separated fragments ("1" + "102,67"): only physically adjacent tokens
        groups: list[list[dict]] = []
        for w in num_words:
            if not _NUMERIC.match(w["text"]):
                out.warnings.append(f"{label}: non-numeric token {w['text']!r}")
                continue
            if groups and w["x0"] - groups[-1][-1]["x1"] < MERGE_GAP and len(groups[-1][-1]["text"].lstrip("-")) <= 3 \
                    and not any(ch in groups[-1][-1]["text"] for ch in ",."):
                groups[-1].append(w)
            else:
                groups.append([w])
        by_col: dict[str, list[dict]] = {}
        for g in groups:
            c = col_for(g[0]["x0"], g[-1]["x1"])
            if c is None:
                out.warnings.append(f"{label}: token {' '.join(x['text'] for x in g)!r} at x={g[-1]['x1']:.0f} outside known columns (not loaded)")
            elif c in by_col:
                out.warnings.append(f"{label}/{c}: second value {' '.join(x['text'] for x in g)!r} in same column (not loaded)")
            else:
                by_col[c] = g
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
            out.warnings.append(f"repeated row label {label!r}: stored as {qualified!r}")
        for c in cols:
            ws = by_col.get(c)
            raw = " ".join(w["text"] for w in ws) if ws else None
            try:
                val = parse_number(raw)
            except ValueError as e:
                out.warnings.append(f"{label}/{c}: {e}")
                val = None
            out.cells.append(Cell(row_no, label, qualified, c, raw, val))
    return out


def parse_pdf(path) -> ParsedBalance:
    with pdfplumber.open(path) as pdf:
        if len(pdf.pages) != 1:
            raise ValueError(f"expected 1 page, got {len(pdf.pages)}")
        words = pdf.pages[0].extract_words(keep_blank_chars=False)
    return parse_words(words)
