"""Independent second-extractor check for GSE forecast balance PDFs (per page).

poppler `pdftotext -layout` re-reads each page; all numeric tokens of the table area are
compared, in reading order, with the parser's values (row by row, left to right). Accounting
is two-sided: a value the parser has but the text lacks, or a numeric token in the text the
parser did not place, is a mismatch. Excluded from the text side, explicitly: header lines
(whole words: month names, კალენდარული, თვე, მინიმ., ...), every line above the first header (title, unit,
day-count line), the page-number footer ("gverdi N", removed from the line it overlaps), and a row
number printed before a label (the "#" column of the consumer pages).
Like the actuals check, this proves values and their order, not the column of each value.
"""
from __future__ import annotations

import re
import shutil
import subprocess

from ..parsers.calendar import KA
from ..parsers.numbers import parse_number

_SPLIT = re.compile(r"\s{2,}")
_HEADER_WORDS = set(KA) | {"კალენდარული", "თვე", "მინიმ.", "მაქსიმ.", "მინიმუმი", "მაქსიმუმი", "დასახელება"}


def _is_header(line: str) -> bool:
    return any(t in _HEADER_WORDS for t in line.split())


def page_lines(path, page: int) -> list[str]:
    if not shutil.which("pdftotext"):
        raise RuntimeError("pdftotext (poppler-utils) is required")
    return subprocess.run(["pdftotext", "-layout", "-f", str(page), "-l", str(page), str(path), "-"],
                          capture_output=True, text=True, check=True).stdout.splitlines()


def _num(p: str):
    try:
        return parse_number(p)
    except ValueError:
        return None


def text_values(lines: list[str], page: int | None = None) -> list[str]:
    out = []
    start = next((i for i, l in enumerate(lines) if _is_header(l)), len(lines))
    # lines above the first table header (title, unit, the day-count line "30 31 30 ...") are excluded
    for line in lines[start:]:
        # the page footer "gverdi N" can be printed over the last table row; remove it, keep the row
        if page is not None:
            line = re.sub(rf"gverdi\s*{page}", "  ", line)
        if not line.strip() or _is_header(line):
            continue
        parts = []
        for p in _SPLIT.split(line.strip()):
            toks = p.split()
            # forecast files print no thousands separators: a part of several numeric tokens is several values
            parts += toks if len(toks) > 1 and all(_num(t) is not None for t in toks) else ([p] if p else [])
        for i, p in enumerate(parts):
            if _num(p) is None:
                continue
            if i == 0 and len(parts) > 1 and re.fullmatch(r"\d{1,3}", p) and _num(parts[1]) is None:
                continue  # row number in the "#" column
            out.append(p)
    return out


def compare_page(parsed_values: list[str], lines: list[str], page: int | None = None) -> dict:
    theirs = text_values(lines, page)
    mine = parsed_values
    a = [parse_number(t) for t in mine]
    b = [parse_number(t) for t in theirs]
    ok = a == b
    first = None
    if not ok:
        first = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return {"ok": ok, "parser_values": len(a), "text_values": len(b), "first_difference": first,
            "context": None if ok else {"parser": mine[max(0, (first or 0) - 2):(first or 0) + 4],
                                        "text": theirs[max(0, (first or 0) - 2):(first or 0) + 4]}}
