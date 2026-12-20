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


def test_esco_predictable_url():
    assert esco.predictable_url(2018).endswith("energobalans_2018_geo.pdf")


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


def test_fresh_cache_with_committed_manifest_restores_file(tmp_path):  # QA P1 repro
    m = tmp_path / "manifest.json"
    s = RawStore(tmp_path / "raw1", m)
    s.ingest("k", "u", b"%PDF-1 a")
    s.save()
    fresh = RawStore(tmp_path / "empty_cache", m)  # fresh clone: manifest present, cache empty
    ev = fresh.ingest("k", "u", b"%PDF-1 a")
    assert ev["status"] == "unchanged" and ev["cache"] == "written"
    assert fresh.cached_path(ev["sha256"], "pdf") is not None


def test_corrupt_cache_is_repaired(tmp_path):
    s = RawStore(tmp_path / "raw", tmp_path / "m.json")
    ev = s.ingest("k", "u", b"%PDF-1 a")
    p = s.path_for(ev["sha256"], "pdf")
    p.write_bytes(b"garbage")
    assert s.cached_path(ev["sha256"], "pdf") is None
    assert s.ingest("k", "u", b"%PDF-1 a")["cache"] == "repaired"
    assert p.read_bytes() == b"%PDF-1 a"


def test_url_change_is_not_a_content_revision(tmp_path):
    s = RawStore(tmp_path / "raw", tmp_path / "m.json")
    s.ingest("k", "https://a/x.pdf", b"%PDF-1 a", meta={"title": "t1"})
    ev = s.ingest("k", "https://a/y.pdf", b"%PDF-1 a", meta={"title": "t1"})
    assert ev["status"] == "unchanged" and ev["url_changed"]
    rec = s.manifest["documents"]["k"]
    assert [u["url"] for u in rec["urls"]] == ["https://a/x.pdf", "https://a/y.pdf"]
    assert len(rec["versions"]) == 1 and rec["versions"][0]["url"] == "https://a/x.pdf"
    ev2 = s.ingest("k", "https://a/y.pdf", b"%PDF-1 b", meta={"title": "t2"})
    assert ev2["status"] == "changed" and not ev2["url_changed"]
    assert rec["versions"][1]["meta"] == {"title": "t2"} and rec["versions"][0]["meta"] == {"title": "t1"}


def test_store_rejects_html_error_page(tmp_path):
    s = RawStore(tmp_path / "raw", tmp_path / "m.json")
    with pytest.raises(ValueError):
        s.ingest("k", "u", b"<html>404</html>")
    assert "k" not in s.manifest["documents"]
