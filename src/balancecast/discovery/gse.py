"""Dynamic discovery of GSE balance documents.

gse.com.ge is a single-page application; its content is served by the public
JSON API at https://admin.gse.com.ge/api/{lang}/menu (menu tree) and
/api/{lang}/menu/{slug} (page contents with attached files). Pages are located
by stable numeric id embedded in the slug, not by hardcoded file URLs.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict

API = "https://admin.gse.com.ge/api"

# Menu ids verified on 2026-12-20 (see docs/DATA_SOURCES.md)
PAGES = {
    "actual_balance": 125,
    "forecast_balance": 66,
    "key_figures": 126,
    "grid_losses": 67,
    "seasonal_adequacy": 124,
    "power_system_data": 224,
}


@dataclass(frozen=True)
class SourceDocument:
    source_id: str          # "gse"
    page_key: str           # e.g. "actual_balance"
    page_id: int
    lang: str
    file_id: int            # GSE file id (stable across ka/en)
    title: str
    url: str
    doc_kind: str           # actual_annual | forecast_annual | ministerial_order | other
    reference_year: int | None

    def as_dict(self):
        return asdict(self)


def _walk(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from _walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk(v)


def find_slug(menu_json, page_id: int, lang: str) -> str | None:
    for n in _walk(menu_json):
        if n.get("id") == page_id and n.get("slug"):
            slugs = n.get("slugs") or {}
            return slugs.get(lang) or n["slug"]
    return None


_YEAR = re.compile(r"(19|20)\d{2}")


def classify(page_key: str, title: str) -> tuple[str, int | None]:
    t = title.strip()
    m = _YEAR.search(t)
    year = int(m.group(0)) if m else None
    if page_key == "actual_balance":
        return "actual_annual", year
    if page_key == "forecast_balance":
        low = t.lower()
        if "order" in low or "ბრძანება" in t:
            # The order's own date year is not necessarily the balance year
            return "ministerial_order", None
        return "forecast_annual", year
    return "other", year


def documents_from_page(page_json, page_key: str, page_id: int, lang: str) -> list[SourceDocument]:
    data = page_json.get("data", page_json)
    out = []
    for content in data.get("contents", []) or []:
        for f in content.get("files", []) or []:
            kind, year = classify(page_key, f.get("name", ""))
            out.append(SourceDocument("gse", page_key, page_id, lang, int(f["id"]),
                                      f.get("name", "").strip(), f["path"], kind, year))
    return out


def discover(client, langs=("ka", "en"), pages=None) -> list[SourceDocument]:
    pages = pages or PAGES
    docs: list[SourceDocument] = []
    for lang in langs:
        menu = client.get_json(f"{API}/{lang}/menu")
        for key, pid in pages.items():
            slug = find_slug(menu, pid, lang)
            if not slug:
                raise LookupError(f"GSE menu page {pid} ({key}) not found for {lang}: structure changed?")
            page = client.get_json(f"{API}/{lang}/menu/{slug}")
            docs.extend(documents_from_page(page, key, pid, lang))
    return docs
