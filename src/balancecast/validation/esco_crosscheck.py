"""Independent cross-extraction for ESCO balance PDFs: poppler `pdftotext -layout`.

Per page, the multiset of numeric tokens printed by poppler must equal the parser's tokens: every cell value plus the
tokens the parser classified as outside the table (day counts above the header, footer page numbers and years).
Poppler and pdfplumber are separate code bases; poppler places text by its own layout, so agreement of the full token
multiset means no printed number was lost, duplicated or invented by the grid assignment.
"""
from __future__ import annotations

import re
import subprocess
from collections import Counter

TOKEN = re.compile(r"(?<![\w.,])-?(?:\d{1,3}(?: \d{3})+|\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?![\w.,])")


NUMTOK = re.compile(r"-?\d+(?:[.,]\d+)*")


def tokens(lines) -> Counter:
    """Digit groups of printed text, one tokenizer for both extractors. "1 154.883" counts as "1" and "154.883" on
    both sides (the space is not interpreted), "1,047.539" as one token."""
    out = Counter()
    for line in lines:
        for m in NUMTOK.finditer(line):
            out[m.group(0).lstrip("-")] += 1
    return out


def poppler_tokens(path, page: int) -> Counter:
    txt = subprocess.run(["pdftotext", "-layout", "-f", str(page), "-l", str(page), str(path), "-"],
                         capture_output=True, text=True, check=True).stdout
    return tokens(txt.splitlines())


def parser_tokens(parsed, page: int) -> Counter:
    cells = [c.raw for c in parsed.cells if c.page == page and c.raw]
    return tokens(cells) + tokens(t for p, t in parsed.other_text if p == page)


def compare(path, parsed, pages: int) -> dict:
    res = {}
    for pg in range(1, pages + 1):
        a, b = parser_tokens(parsed, pg), poppler_tokens(path, pg)
        res[pg] = {"ok": a == b, "parser": sum(a.values()), "poppler": sum(b.values()),
                   "only_parser": dict(a - b), "only_poppler": dict(b - a)}
    return res
