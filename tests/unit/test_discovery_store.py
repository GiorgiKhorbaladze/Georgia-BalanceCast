import json

import pytest

from balancecast.discovery import esco, gse
from balancecast.http import sniff_type
from balancecast.raw_store import RawStore

# Synthetic structures mirroring the shape of the public GSE API (no GSE content redistributed)
MENU = {"data": [{"id": 60, "slug": "x-60", "children": [
    {"id": 125, "slug": "faqtiuri-balansi-125", "slugs": {"ka": "faqtiuri-balansi-125", "en": "actual-balance-125"}},
    {"id": 66, "slug": "tsliuri-66", "slugs": {"en": "annual-balance-66"}}]}]}
PAGE = {"data": {"id": 66, "contents": [{"id": 79, "files": [
    {"id": 182, "name": "2026 Balance", "path": "https://example.invalid/a.pdf"},
    {"id": 183, "name": "January 8, 2026, order № 1-1/1", "path": "https://example.invalid/b.pdf"}]}]}}


def test_find_slug_by_stable_id():
    assert gse.find_slug(MENU, 125, "en") == "actual-balance-125"
    assert gse.find_slug(MENU, 125, "ka") == "faqtiuri-balansi-125"
    assert gse.find_slug(MENU, 999, "en") is None


def test_documents_classified():
    docs = gse.documents_from_page(PAGE, "forecast_balance", 66, "en")
    assert [(d.doc_kind, d.reference_year) for d in docs] == [("forecast_annual", 2026), ("ministerial_order", None)]


def test_discover_raises_on_structure_change():
    class C:
        def get_json(self, url):
            return {"data": []}
    with pytest.raises(LookupError):
        gse.discover(C(), langs=("en",), pages={"actual_balance": 125})


def test_esco_links():
    html = '<a href="https://esco.ge/energy-balance/by-year-1/balance-2025">x</a><a href="files/data/Balance/energobalans_2025_geo.pdf">'
    assert esco.year_pages(html) == ["https://esco.ge/energy-balance/by-year-1/balance-2025"]
    assert esco.pdf_links(html, "https://esco.ge") == {2025: "https://esco.ge/files/data/Balance/energobalans_2025_geo.pdf"}


def test_sniff():
    assert sniff_type(b"%PDF-1.7 ...") == "pdf"
    assert sniff_type(b"<!DOCTYPE html><html>") == "html"
    assert sniff_type(b"\x00\x01") == "unknown"


def test_store_new_unchanged_changed_and_idempotent(tmp_path):
    m = tmp_path / "manifest.json"
    s = RawStore(tmp_path / "raw", m)
    assert s.ingest("k", "u", b"%PDF-1 a")["status"] == "new"
    assert s.ingest("k", "u", b"%PDF-1 a")["status"] == "unchanged"
    assert s.ingest("k", "u", b"%PDF-1 b")["status"] == "changed"
    s.save()
    data = json.loads(m.read_text())
    assert len(data["documents"]["k"]["versions"]) == 2  # previous version retained
    s2 = RawStore(tmp_path / "raw", m)
    assert s2.ingest("k", "u", b"%PDF-1 b")["status"] == "unchanged"


def test_store_rejects_html_error_page(tmp_path):
    s = RawStore(tmp_path / "raw", tmp_path / "m.json")
    with pytest.raises(ValueError):
        s.ingest("k", "u", b"<html>404</html>")
    assert "k" not in s.manifest["documents"]
