"""Pairing, normalization, registry and coverage tests (synthetic; values invented)."""
import csv
from decimal import Decimal
from pathlib import Path

import pytest

from balancecast.normalize.actual import (load_label_map, lookup, observations, pair_editions, record_id)
from balancecast.parsers.gse_actual import Cell, ParsedBalance
from balancecast.validation.coverage import compare_coverage

COLS = [f"{m:02d}" for m in range(1, 13)] + ["total"]
ROOT = Path(__file__).resolve().parents[2]


def pb(rows, year=2025, unit="(Mln.kWh)"):
    """rows: list of (label, {col: raw or None})"""
    from balancecast.parsers.numbers import parse_number
    p = ParsedBalance("t", year, unit, COLS)
    for i, (label, vals) in enumerate(rows, 1):
        for c in COLS:
            raw = vals.get(c)
            p.cells.append(Cell(i, label, label, c, raw, parse_number(raw), "value" if raw else "blank"))
    return p


MAP = [{"qualified_label": "Total Generation", "year_from": 1995, "year_to": 2026, "status": "mapped",
        "indicator_id": "gen.total", "entity_id": "", "note": ""},
       {"qualified_label": "Odd", "year_from": 1995, "year_to": 2026, "status": "unresolved",
        "indicator_id": "", "entity_id": "", "note": ""}]
DOC = {"file_id": 1, "url": "u", "sha256": "a" * 64, "source_version": 1, "retrieved_at": "t"}


def test_pairing_ok_and_precision():
    en = pb([("Total Generation", {"01": "10,5", "total": "13837,7"})])
    ka = pb([("ენერგოსისტემა", {"01": "10,50", "total": "13 837,68"})])
    p = pair_editions(en, ka)
    assert p.status == "paired" and p.ka_label[1] == "ენერგოსისტემა"
    assert [f["code"] for f in p.findings] == ["precision_difference"]


def test_pairing_value_mismatch_is_error():
    p = pair_editions(pb([("A", {"01": "10,5"})]), pb([("ა", {"01": "10,7"})]))
    assert [(f["code"], f["severity"]) for f in p.findings] == [("value_mismatch", "error")]


def test_pairing_zero_vs_blank_flagged_not_altered():
    en = pb([("A", {"01": "0,0"})])
    p = pair_editions(en, pb([("ა", {})]))
    assert [f["code"] for f in p.findings] == ["zero_vs_blank"]
    recs = observations(en, DOC, p, MAP, COLS[:12])
    r = next(r for r in recs if r["reference_month"] == 1)
    assert r["value_mwh"] == 0 and r["cell_status"] == "value" and "ka_pairing:zero_vs_blank" in r["quality_flags"]


def test_pairing_value_vs_blank_is_error():
    p = pair_editions(pb([("A", {"01": "5,0"})]), pb([("ა", {})]))
    assert p.findings[0]["code"] == "value_vs_blank" and p.findings[0]["severity"] == "error"


def test_pairing_structure_mismatch_and_missing_edition():
    p = pair_editions(pb([("A", {}), ("B", {})]), pb([("ა", {})]))
    assert p.status == "structure_mismatch"
    p = pair_editions(pb([("A", {})]), pb([("A", {})]), ka_is_byte_identical=True)
    assert p.status == "no_georgian_edition"


def test_non_georgian_ka_label_warned():
    p = pair_editions(pb([("A", {})]), pb([("A", {})]))
    assert p.findings[0]["code"] == "ka_label_not_georgian"


def test_units_signs_and_blanks():
    en = pb([("Total Generation", {"01": "1 102,67", "02": "-360,9", "total": "0"}), ("Odd", {}), ("New", {})])
    recs = observations(en, DOC, pair_editions(en, None), MAP, COLS[:12])
    by = {(r["qualified_label"], r["reference_month"]): r for r in recs}
    assert by[("Total Generation", 1)]["value_mwh"] == Decimal("1102670")
    assert by[("Total Generation", 2)]["value_mwh"] == Decimal("-360900")      # sign kept as printed
    assert by[("Total Generation", None)]["value_mwh"] == 0
    blank = by[("Total Generation", 3)]
    assert blank["value_mwh"] is None and blank["cell_status"] == "blank" and blank["original_value_text"] is None
    assert by[("Odd", 1)]["indicator_id"] is None and "mapping:unresolved" in by[("Odd", 1)]["quality_flags"]
    assert "unmapped_label" in by[("New", 1)]["quality_flags"]
    assert by[("Total Generation", 1)]["original_unit"] == "(Mln.kWh)"


def test_unknown_unit_rejected():
    en = pb([("Total Generation", {})], unit="(MW)")
    with pytest.raises(ValueError):
        observations(en, DOC, pair_editions(en, None), MAP, COLS[:12])


def test_partial_year_flags():
    en = pb([("Total Generation", {"01": "1"})], year=2026)
    recs = observations(en, DOC, pair_editions(en, None), MAP, COLS[:11])
    by = {r["reference_month"]: r for r in recs}
    assert by[None]["period_type"] == "year_to_date" and "year_to_date_total" in by[None]["quality_flags"]
    assert "month_not_covered_by_edition" in by[12]["quality_flags"]


def test_record_id_distinct_and_deterministic():
    a = record_id("1:en", "a" * 64, 1, "main", 1, "01")
    assert a == record_id("1:en", "a" * 64, 1, "main", 1, "01")
    others = {record_id("1:ka", "a" * 64, 1, "main", 1, "01"), record_id("1:en", "b" * 64, 1, "main", 1, "01"),
              record_id("1:en", "a" * 64, 2, "main", 1, "01"), record_id("1:en", "a" * 64, 1, "main", 2, "01"),
              record_id("1:en", "a" * 64, 1, "main", 1, "02"), record_id("1:en", "a" * 64, 1, "x", 1, "01")}
    assert a not in others and len(others) == 6


def test_repo_label_map_is_valid_and_explicit():
    rows = load_label_map(ROOT / "data" / "registry" / "gse_actual_label_map.csv")
    assert lookup(rows, "Wind Power Plants", 2020)["status"] == "unresolved"
    assert lookup(rows, "Wind Power Plants", 2026)["indicator_id"] == "gen.wind.total"
    assert lookup(rows, "Net Consumption", 1997)["status"] == "unresolved"
    ents = [r["entity_id"] for r in rows if r["entity_id"]]
    assert len(ents) == len(set(ents))     # no two labels merged into one entity


def test_label_map_rejects_overlap(tmp_path):
    f = tmp_path / "m.csv"
    with open(f, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["qualified_label", "year_from", "year_to", "status", "indicator_id", "entity_id", "note"])
        w.writerow(["A", 2000, 2010, "mapped", "x", "", ""])
        w.writerow(["A", 2010, 2012, "mapped", "y", "", ""])
    with pytest.raises(ValueError):
        load_label_map(f)


def cov(months, sha="s", rows=10):
    return {"months": months, "sha256": sha, "rows": rows}


def test_coverage_monotonicity():
    full = [f"{m:02d}" for m in range(1, 13)]
    assert compare_coverage({"2026": cov(full[:10], "a")}, {"2026": cov(full[:11], "b")}) == []
    probs = lambda p, n, acc=frozenset(): [x["problem"] for x in compare_coverage(p, n, acc)]
    assert probs({"2026": cov(full[:11])}, {"2026": cov(full[:10])}) == ["coverage:months_regressed"]
    assert probs({"2025": cov(full)}, {}) == ["coverage:year_missing"]
    assert probs({"2025": cov(full, rows=10)}, {"2025": cov(full, rows=9)}) == ["coverage:rows_missing"]   # legacy baseline without row_labels: count fallback
    assert probs({"2025": cov(full, "a")}, {"2025": cov(full, "b")}) == ["coverage:complete_year_revised"]
    assert probs({"2025": cov(full, "a")}, {"2025": cov(full, "b")}, {2025}) == []
