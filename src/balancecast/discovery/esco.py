"""Discovery of ESCO annual electricity balance PDFs (supplementary/validation source)."""
from __future__ import annotations

import re
from urllib.parse import urljoin

INDEX = "https://esco.ge/energy-balance/by-year-1"
_PDF = re.compile(r'href="([^"]*energobalans_(\d{4})_geo\.pdf)"')
_SUB = re.compile(r'href="(https://esco\.ge/energy-balance/by-year-1/[^"#?]+)"')


def year_pages(index_html: str) -> list[str]:
    return sorted(set(_SUB.findall(index_html)))


def pdf_links(page_html: str, base: str) -> dict[int, str]:
    return {int(y): urljoin(base + "/", href) for href, y in _PDF.findall(page_html)}
