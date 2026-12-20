"""Regression tests for QA correction round 2 (fail-closed gaps)."""
import importlib.util
import json
import shutil
from datetime import date
from pathlib import Path
from types import SimpleNamespace

from balancecast.parsers.gse_actual import parse_words
from balancecast.raw_store import RawStore
from balancecast.validation.crosscheck import compare
from balancecast.validation.inventory import check_inventory, check_series
from balancecast.validation.reconcile import PASS, rule_coverage, validate

from test_gse_actual_parser import ALL, layout

ROOT = Path(__file__).resolve().parents[2]
BASELINE = json.loads((ROOT / "data/manifests/expected_inventory.json").read_text())

CORE_1995 = ["Total Generation", "Thermal Power Plants", "Hydro Power Plants", "Including Regulated PPs",
             "Including Seasonal PPs", "Net Import/Export", "Net Consumption"]


def grid_1995(blank_month=None):
    vals = {"Total Generation": "10.0", "Thermal Power Plants": "4.0", "Hydro Power Plants": "6.0",
            "Including Regulated PPs": "2.0", "Including Seasonal PPs": "4.0", "Net Import/Export": "1.0",
            "Net Consumption": "11.0"}
    rows = []
    for r in CORE_1995:
        months = [None if i == blank_month else vals[r] for i in range(12)]
        n = 11 if blank_month is not None else 12
        total = f"{float(vals[r]) * n:.1f}"
        rows.append((r, months + [total]))
    return parse_words(layout(rows, year=1995))


# ---- P1-1 required-month coverage
def test_complete_1995_grid_passes():
    fs = validate(grid_1995(), ALL)
    assert all(f.status in PASS for f in fs)


def test_june_blank_on_every_row_fails():  # QA repro
    fs = validate(grid_1995(blank_month=5), ALL)
    bad = [f for f in fs if f.status not in PASS]
    june = [f for f in bad if f.column == "06"]
    assert {f.item for f in june if f.check == "core_presence"} == {"Total Generation", "Net Consumption"}
    assert any(f.check == "rule_coverage" for f in bad)


def test_ytd_unpublished_month_not_flagged():
    p = parse_words(layout([(r, ["1.0"] * 11 + [None] + ["11.0"]) for r in ["Total Generation", "Net Consumption"]],
                           year=2026))
    core = [f for f in validate(p, ALL[:11]) if f.check == "core_presence"]
    assert core and all(f.status == "ok" for f in core) and not any(f.column == "12" for f in core)


def test_rule_coverage_counts():
    fs = validate(grid_1995(), ALL)
    cov = rule_coverage(fs, ALL)
    assert cov["national_identity"] == {"expected_periods": 13, "evaluated_periods": 13, "status": "ok"}


# ---- P1-2 inventory gate
def docs(years, page="actual_balance", kind="actual_annual"):
    return [SimpleNamespace(page_key=page, lang="en", doc_kind=kind, reference_year=y) for y in years]


def full_docs():
    return docs(range(1995, 2027)) + docs(range(2019, 2027), "forecast_balance", "forecast_annual")


def test_inventory_baseline_ok():
    res = check_inventory(full_docs(), list(range(2006, 2027)), BASELINE, date(2026, 12, 20))
    assert [r["status"] for r in res] == ["ok", "ok", "ok"]


def test_inventory_empty_discovery_fails():
    res = check_inventory([], [], BASELINE, date(2026, 12, 20))
    assert all(r["status"] == "fail" for r in res) and "empty discovery" in res[0]["problems"]


def test_inventory_single_missing_year_fails():
    d = [x for x in full_docs() if x.reference_year != 2003 or x.page_key != "actual_balance"]
    assert check_inventory(d, list(range(2006, 2027)), BASELINE, date(2026, 12, 20))[0]["missing"] == [2003]


def test_inventory_duplicate_and_unknown_year_fail():
    r = check_series("x", [2019, 2019, None, 2020], 2019, 2020)
    assert r["status"] == "fail" and r["duplicates"] == [2019] and r["unknown_year_docs"] == 1


def test_inventory_new_year_accepted_and_current_year_required():
    assert check_series("x", [2019, 2020, 2021], 2019, 2020)["status"] == "ok"
    # on 2028-01-20 the expected period is 2027-12, so 2027 must exist
    r = check_series("x", list(range(2019, 2027)), 2019, 2026, date(2028, 1, 20), require_current=True)
    assert r["missing"] == [2027]


class EmptyClient:
    """Successful responses, but nothing to discover."""
    def get_json(self, url):
        if url.endswith("/menu"):
            return {"data": [{"id": i, "slug": f"s-{i}", "slugs": {"ka": f"s-{i}", "en": f"s-{i}"}}
                             for i in (125, 66, 126, 67, 124, 224)]}
        return {"data": {"contents": []}}

    def get(self, url):
        return SimpleNamespace(text="<html></html>", content=b"")


def test_audit_empty_discovery_exits_nonzero(tmp_path):  # QA repro
    (tmp_path / "data/manifests").mkdir(parents=True)
    shutil.copy(ROOT / "data/manifests/expected_inventory.json", tmp_path / "data/manifests/")
    spec = importlib.util.spec_from_file_location("audit", ROOT / "scripts/phase1a_audit.py")
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    rc = audit.main(["--cache", str(tmp_path / "raw")], client=EmptyClient(), root=tmp_path)
    assert rc != 0
    ev = json.loads((tmp_path / "docs/evidence/phase1a_validation.json").read_text())
    assert any(p["check"] == "inventory" for p in ev["summary"]["problems"])


# ---- P1-3 two-sided cross-extractor
HEADER = "     NAME      January   February   March   April   May   June   July   August   September   October   November   December   Total"


def test_unconsumed_source_row_detected():  # QA repro
    p = parse_words(layout([("Total Generation", ["10"] + [None] * 11 + ["10"])]))
    lines = ["ELECTRICITY BALANCE OF GEORGIA 2025", "    30    31    30", HEADER,
             "Total Generation      10       10", "Entire missing station      4      4", "", "  gverdi 1 footer"]
    r = compare(p, lines)
    assert r["matched"] == 1 and not r["ok"]
    assert r["unconsumed_source_rows"] == [{"label": "Entire missing station", "values": ["4", "4"]}]
    assert r["source_numeric_rows"] == 2  # title, day-count line and footer text are not data rows


def test_unlabelled_numeric_source_line_not_ignored():
    p = parse_words(layout([("Total Generation", ["10"] + [None] * 11 + ["10"])]))
    r = compare(p, [HEADER, "Total Generation      10       10", "        7      7"])
    assert not r["ok"] and r["unconsumed_source_rows"][0]["values"] == ["7", "7"]


# ---- P2 manifest legacy backfill
def test_legacy_manifest_backfill(tmp_path):
    m = tmp_path / "m.json"
    m.write_text(json.dumps({"documents": {
        "one": {"url": "https://a/1.pdf", "meta": {"t": 1},
                "versions": [{"sha256": "aa", "size": 1, "first_seen": "x", "last_seen": "y"}]},
        "two": {"url": "https://a/2.pdf", "versions": [{"sha256": "b1"}, {"sha256": "b2"}]},
        "three": {"urls": [], "versions": [{"sha256": "c", "url": "https://a/3.pdf", "meta": {}}]}}}))
    s = RawStore(tmp_path / "raw", m)
    one, two = s.manifest["documents"]["one"], s.manifest["documents"]["two"]
    assert one["versions"][0] == {"sha256": "aa", "size": 1, "first_seen": "x", "last_seen": "y",
                                  "url": "https://a/1.pdf", "meta": {"t": 1}, "provenance": "backfilled_from_record_level"}
    assert one["legacy_record"] == {"url": "https://a/1.pdf", "meta": {"t": 1}} and "url" not in one
    assert [v["provenance"] for v in two["versions"]] == ["legacy_unknown", "legacy_unknown"]
    assert "url" not in two["versions"][0]
    assert s.manifest["documents"]["three"]["versions"][0]["provenance"] == "observed"
    assert s.migrate_legacy() == 0  # idempotent
