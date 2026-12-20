"""QA 1B(a) round 1 regressions: fresh-build completeness (P1-A), row-identity and KA revision
coverage (P1-B), bounded KA cross-extractor exception (P1-C). Synthetic data only."""
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

from balancecast.parsers.gse_actual import Cell, ParsedBalance
from balancecast.parsers.numbers import parse_number
from balancecast.validation.actual_gate import check_editions, check_ka_crosscheck, check_months
from balancecast.validation.coverage import carry_history, compare_coverage

ROOT = Path(__file__).resolve().parents[2]
FULL = [f"{m:02d}" for m in range(1, 13)]
COLS = FULL + ["total"]


# ---------- P1-A: inventory and months ----------
def test_editions_missing_duplicate_and_ka():
    en = {1995: ["a"], 1997: ["b", "c"]}
    ka = {1995: ["x"], 1997: ["y"]}
    probs = {p["problem"] for p in check_editions(en, ka, {}, 1995, 1997)}
    assert {"inventory:en_year_missing", "inventory:duplicate_en_edition",
            "inventory:en_years_not_contiguous"} <= probs
    assert {p["problem"] for p in check_editions({2001: ["a"]}, {}, {}, 2001, 2001)} == {"inventory:ka_edition_missing"}
    assert check_editions({2000: ["a"]}, {2000: ["b"]}, {2000: True}, 2000, 2000) == []   # known absence
    assert check_editions({2001: ["a"]}, {2001: ["b"]}, {2001: True}, 2001, 2001)[0]["problem"] == \
        "inventory:ka_edition_missing"                                                     # identical elsewhere
    assert check_editions({2000: ["a"]}, {2000: ["b"]}, {2000: False}, 2000, 2000)[0]["problem"] == \
        "inventory:known_absent_ka_edition_appeared"


def test_months_past_year_partial_fails_latest_ytd_ok():
    assert check_months({2025: FULL, 2026: FULL[:11]}) == []
    assert check_months({2024: FULL[:11], 2025: FULL})[0]["problem"] == "coverage:past_year_incomplete"
    assert check_months({}) == [{"problem": "inventory:no_years"}]


# ---------- P1-B: coverage ----------
def cov(months, sha="s", ka="k", labels=("A", "B"), pairing="paired"):
    return {"months": list(months), "sha256": sha, "ka_sha256": ka, "rows": len(labels),
            "row_labels": list(labels), "pairing": pairing}


def probs(p, n, acc=frozenset()):
    return [x["problem"] for x in compare_coverage(p, n, acc)]


def test_same_count_row_substitution_detected():
    assert probs({"2026": cov(FULL[:10], labels=("A", "B"))}, {"2026": cov(FULL[:11], "t", labels=("A", "C"))}) \
        == ["coverage:rows_missing"]
    assert probs({"2025": cov(FULL, labels=("A", "B"))}, {"2025": cov(FULL, labels=("A", "C"))}) == \
        ["coverage:rows_missing", "coverage:complete_year_rows_added"]


def test_ka_only_revision_of_complete_year_detected():
    assert probs({"2025": cov(FULL, ka="k1")}, {"2025": cov(FULL, ka="k2")}) == ["coverage:complete_year_revised"]
    assert probs({"2025": cov(FULL, ka="k1")}, {"2025": cov(FULL, ka="k2")}, {2025}) == []
    assert probs({"2025": cov(FULL)}, {"2025": cov(FULL, ka=None, pairing="no_georgian_edition")}) == \
        ["coverage:complete_year_revised", "coverage:ka_availability_changed"]


def test_current_year_update_accepted_and_history_kept():
    prev = {"2026": cov(FULL[:10], "a", "k1")}
    new = {"2026": cov(FULL[:11], "b", "k2", labels=("A", "B", "C"))}
    assert probs(prev, new) == []
    prev = {"2025": cov(FULL, "a")}
    new = {"2025": cov(FULL, "b")}
    carry_history(prev, new, {2025})
    assert new["2025"]["previous_revisions"][0]["sha256"] == "a"


def test_missing_year_and_months_regression():
    assert probs({"2025": cov(FULL)}, {}) == ["coverage:year_missing"]
    assert probs({"2026": cov(FULL[:11])}, {"2026": cov(FULL[:10])}) == ["coverage:months_regressed"]


# ---------- P1-C: KA cross-extractor exception ----------
def ka_parsed():
    p = ParsedBalance("t", 2016, "Mln.kWh", COLS)
    for c, raw in zip(COLS, ["89.726", "111.400", "125.5"] + [None] * 10):
        p.cells.append(Cell(36, "- მიღება", "რუსეთი > მიღება", c, raw, parse_number(raw), "value" if raw else "blank"))
    return p


EXC = [{"year": 2016, "ka_sha256": "s" * 64, "cells": [
    {"row_no": 36, "qualified_label": "რუსეთი > მიღება", "column": "01", "token": "89.726"},
    {"row_no": 36, "qualified_label": "რუსეთი > მიღება", "column": "02", "token": "111.400"}]}]


def xka(extra=None, mism_theirs=("125.5",)):
    x = {"ok": False, "not_found": [], "mismatched": [
        {"row_no": 36, "row": "- მიღება", "pdfplumber": ["89.726", "111.400", "125.5"], "pdftotext": list(mism_theirs)}],
         "unconsumed_source_rows": [{"label": "", "values": ["89.726", "111.400"]}]}
    if extra:
        x["unconsumed_source_rows"].append(extra)
    return x


def test_reviewed_exception_exact_match_passes():
    assert check_ka_crosscheck(2016, "s" * 64, ka_parsed(), xka(), EXC) == ([], "reviewed_exception")


def test_exception_rejects_extra_token_other_sha_and_changed_row():
    assert check_ka_crosscheck(2016, "s" * 64, ka_parsed(), xka({"label": "", "values": ["987"]}), EXC)[1] == "failed"
    assert check_ka_crosscheck(2016, "t" * 64, ka_parsed(), xka(), EXC)[1] == "failed"
    assert check_ka_crosscheck(1995, "s" * 64, ka_parsed(), xka(), EXC)[1] == "failed"
    assert check_ka_crosscheck(2016, "s" * 64, ka_parsed(), xka(mism_theirs=("125.6",)), EXC)[1] == "failed"
    x = xka()
    x["not_found"] = ["foo"]
    assert check_ka_crosscheck(2016, "s" * 64, ka_parsed(), x, EXC)[1] == "failed"


def test_any_ka_failure_without_exception_fails():
    assert check_ka_crosscheck(1995, "a" * 64, ka_parsed(), xka(), [])[1] == "failed"


def test_repo_exception_file_is_bound_to_reviewed_sha():
    e = json.loads((ROOT / "data" / "registry" / "ka_crosscheck_exceptions.json").read_text())["exceptions"]
    assert [(x["year"], x["ka_sha256"][:12], len(x["cells"])) for x in e] == [(2016, "e831e589ce38", 6)]


# ---------- P1-A: the actual builder on a fresh output path ----------
def _load_builder():
    spec = importlib.util.spec_from_file_location("build_gse_actual", ROOT / "scripts" / "build_gse_actual.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _fake_root(tmp_path, years, months_last=None, dup_year=None, first=None):
    root = tmp_path / "root"
    (root / "data" / "manifests").mkdir(parents=True)
    shutil.copytree(ROOT / "data" / "registry", root / "data" / "registry")
    (root / "data" / "manifests" / "expected_inventory.json").write_text(json.dumps(
        {"gse_actual_en": {"first": first or years[0], "last": years[-1]}}))
    docs = {}
    fid = 100
    for y in years + ([dup_year] if dup_year else []):
        fid += 1
        for lang in ("en", "ka"):
            name = f"{y}_{months_last:02d}_x.pdf" if (months_last and y == years[-1]) else f"f{fid}.pdf"
            docs[f"gse:actual_balance:{lang}:{fid}"] = {
                "current_meta": {"source_id": "gse", "page_id": 125, "doc_kind": "actual_annual", "lang": lang,
                                 "reference_year": y, "file_id": fid},
                "current_url": f"https://x/{name}",
                "versions": [{"sha256": f"{lang}{fid:062d}", "first_seen": "t"}]}
    (root / "data" / "manifests" / "source_documents.json").write_text(json.dumps({"documents": docs}))
    return root


def _patch(monkeypatch, m):
    def fake_parse(path, expected_year=None):
        lang = Path(path).name[:2]
        p = ParsedBalance("t", expected_year, "Mln.kWh", COLS)
        lab = "Total Generation" if lang == "en" else "ენერგოსისტემა"
        for c in COLS:
            p.cells.append(Cell(1, lab, lab, c, "1.0", parse_number("1.0"), "value"))
        return p
    monkeypatch.setattr(m, "parse_pdf", fake_parse)
    monkeypatch.setattr(m, "validate", lambda p, exp: [])
    monkeypatch.setattr(m, "pdftotext_lines", lambda p: [])
    monkeypatch.setattr(m, "compare", lambda p, lines: {"ok": True, "rows": 1, "matched": 1, "blank_rows": 0,
                                                         "mismatched": [], "not_found": [],
                                                         "unconsumed_source_rows": []})
    monkeypatch.setattr(m.RawStore, "cached_path", lambda self, sha, ext: Path(sha + ".pdf"))


def _run(tmp_path, monkeypatch, root, **kw):
    m = _load_builder()
    _patch(monkeypatch, m)
    out = tmp_path / "out"
    return m.build(root, out, set(), None, kw.get("baseline", tmp_path / "nobaseline.json"),
                   kw.get("bootstrap", False)), out


def test_fresh_output_without_baseline_fails(tmp_path, monkeypatch):
    rc, out = _run(tmp_path, monkeypatch, _fake_root(tmp_path, [2024, 2025]))
    assert rc == 1 and not out.exists()


def test_bootstrap_valid_ytd_passes(tmp_path, monkeypatch):
    rc, out = _run(tmp_path, monkeypatch, _fake_root(tmp_path, [2024, 2025, 2026], months_last=11), bootstrap=True)
    assert rc == 0 and json.loads((out / "coverage.json").read_text())["years"]["2026"]["months"] == FULL[:11]


def test_missing_inventory_year_fails_even_on_bootstrap(tmp_path, monkeypatch):
    rc, out = _run(tmp_path, monkeypatch, _fake_root(tmp_path, [2025], first=1995), bootstrap=True)
    assert rc == 1 and not out.exists()


def test_duplicate_year_fails(tmp_path, monkeypatch):
    rc, out = _run(tmp_path, monkeypatch, _fake_root(tmp_path, [2024, 2025], dup_year=2025), bootstrap=True)
    assert rc == 1 and not out.exists()


def test_partial_past_year_fails(tmp_path, monkeypatch):
    root = _fake_root(tmp_path, [2024, 2025])
    d = json.loads((root / "data" / "manifests" / "source_documents.json").read_text())
    for k, v in d["documents"].items():
        if v["current_meta"]["reference_year"] == 2024:
            v["current_url"] = "https://x/2024_11_x.pdf"
    (root / "data" / "manifests" / "source_documents.json").write_text(json.dumps(d))
    rc, out = _run(tmp_path, monkeypatch, root, bootstrap=True)
    assert rc == 1 and not out.exists()
