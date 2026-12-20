"""Independent second-extractor check for GSE actual balance PDFs.

Uses poppler `pdftotext -layout` (a different PDF text engine from pdfplumber)
to re-read each row, and compares the ORDERED sequence of non-blank values with
the coordinate-based parser output. Accounting is two-sided (QA round 2,
P1-3): every parser row must be found in the text, AND every numeric data row in the
text after the month header must be consumed by a parser row. Unconsumed source rows
fail the audit. Excluded explicitly: lines before the month header (title, unit, the
day-count line "30 31 30"), and lines without any numeric token (headings, footers).

What it detects: lost or extra rows, lost or extra values, swapped values within a row,
values moved to a neighbouring row. What it does NOT prove: the column (month) of a value.
Ordered non-blank sequences can agree while a blank sits in the wrong column; column
placement rests on the strict header and acceptance-band rules, the per-month
identities and the visual spot check (docs/evidence/SPOT_CHECK.md).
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


_MONTH_HEADER = re.compile(r"(January|ianvari|იანვარი).*(December|dekemberi|დეკემბერი)", re.I)


def source_rows(lines: list[str]) -> tuple[list[tuple[str, list[str]]], int]:
    """Numeric data rows after the month header. Returns (rows, excluded_line_count)."""
    start = next((i for i, l in enumerate(lines) if _MONTH_HEADER.search(l)), None)
    if start is None:
        raise ValueError("month header not found in pdftotext output")
    rows, excluded = [], start + 1
    for l in lines[start + 1:]:
        parts = [p for p in _SPLIT.split(l.strip()) if p]
        if not parts:
            continue
        nums = []
        for p in parts:
            try:
                parse_number(p)
                nums.append(p)
            except ValueError:
                pass
        if not nums:
            excluded += 1
            continue
        lab, toks = row_tokens(l)
        rows.append((lab, toks if lab else nums))  # unlabelled numeric lines are kept, never ignored
    return rows, excluded


def compare(parsed, lines: list[str]) -> dict:
    by_row: dict[int, list] = {}
    labels: dict[int, str] = {}
    for c in parsed.cells:
        by_row.setdefault(c.row_no, []).append(c)
        labels[c.row_no] = c.label
    text_rows, excluded = source_rows(lines)
    used = set()
    res = {"rows": len(by_row), "source_numeric_rows": len(text_rows), "source_lines_excluded": excluded,
           "matched": 0, "blank_rows": 0, "mismatched": [], "not_found": [], "unconsumed_source_rows": []}
    for rn in sorted(by_row):
        mine = [c.value for c in sorted(by_row[rn], key=lambda c: (c.column == "total", c.column)) if c.value is not None]
        if not mine:
            # an all-blank row has no numeric line in the text; it must not consume the next
            # row with the same label (e.g. repeated "- Export"). Any numeric line left over
            # for it is still reported as an unconsumed source row.
            res["blank_rows"] += 1
            continue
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
            res["mismatched"].append({"row_no": rn, "row": labels[rn], "pdfplumber": [str(v) for v in mine],
                                      "pdftotext": text_rows[i][1]})
    for i, (lab, nums) in enumerate(text_rows):
        if i not in used:
            res["unconsumed_source_rows"].append({"label": lab, "values": nums})
    res["ok"] = not (res["mismatched"] or res["not_found"] or res["unconsumed_source_rows"])
    return res


def esco_annual_total_generation(path, n_months: int) -> Decimal | None:
    """Annual (or YTD) total generation from a Unicode ESCO energobalans PDF (2019+)."""
    for line in pdftotext_lines(path):
        lab, nums = row_tokens(line)
        if lab == "სულ გამომუშავება" and len(nums) >= n_months + 1:
            return parse_number(nums[n_months])
    return None
