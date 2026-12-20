"""Independent second-extractor check for GSE actual balance PDFs.

Uses poppler `pdftotext -layout` (a different PDF text engine from pdfplumber)
to re-read each row, and compares the ORDERED sequence of non-blank values with
the coordinate-based parser output. This detects swapped/shifted months, values
moved into a neighbouring row, and lost or extra cells - which internal sums alone
cannot detect. It cannot detect an error common to both engines (e.g. the PDF
itself), and it cannot tell WHICH column a value belongs to when the sequences
agree but a blank sits in the wrong place; those are covered by the visual
spot-check table in docs/evidence.
"""
from __future__ import annotations

import re
import shutil
import subprocess
from decimal import Decimal

from ..parsers.numbers import parse_number

_SPLIT = re.compile(r"\s{2,}")


def pdftotext_lines(path) -> list[str]:
    if not shutil.which("pdftotext"):
        raise RuntimeError("pdftotext (poppler-utils) is required for the cross-extractor check")
    return subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True,
                          check=True).stdout.splitlines()


def row_tokens(line: str) -> tuple[str, list[str]]:
    parts = [p for p in _SPLIT.split(line.strip()) if p]
    label_parts, nums = [], []
    for p in parts:
        try:
            parse_number(p)
            nums.append(p)
        except ValueError:
            if nums:  # text after numbers: not a simple data row
                return "", []
            label_parts.append(p)
    return " ".join(label_parts), nums


def compare(parsed, lines: list[str]) -> dict:
    by_row: dict[int, list] = {}
    labels: dict[int, str] = {}
    for c in parsed.cells:
        by_row.setdefault(c.row_no, []).append(c)
        labels[c.row_no] = c.label
    text_rows = [row_tokens(l) for l in lines]
    text_rows = [(lab, nums) for lab, nums in text_rows if lab]
    used = set()
    res = {"rows": len(by_row), "matched": 0, "mismatched": [], "not_found": []}
    for rn in sorted(by_row):
        mine = [c.value for c in sorted(by_row[rn], key=lambda c: (c.column == "total", c.column)) if c.value is not None]
        cand = [i for i, (lab, _) in enumerate(text_rows) if lab == labels[rn] and i not in used]
        if not cand:
            res["not_found"].append(labels[rn])
            continue
        i = cand[0]
        used.add(i)
        try:
            theirs = [parse_number(t) for t in text_rows[i][1]]
        except ValueError:
            theirs = None
        if theirs == mine:
            res["matched"] += 1
        else:
            res["mismatched"].append({"row": labels[rn], "pdfplumber": [str(v) for v in mine],
                                      "pdftotext": text_rows[i][1]})
    return res


def esco_annual_total_generation(path, n_months: int) -> Decimal | None:
    """Annual (or YTD) total generation from a Unicode ESCO energobalans PDF (2019+)."""
    for line in pdftotext_lines(path):
        lab, nums = row_tokens(line)
        if lab == "სულ გამომუშავება" and len(nums) >= n_months + 1:
            return parse_number(nums[n_months])
    return None
