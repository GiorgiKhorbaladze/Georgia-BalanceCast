"""Phase 1B(b) tests on synthetic layouts (coordinates modelled on GSE forecast files; values invented)."""
import csv
import importlib.util
import json
import shutil
from decimal import Decimal
from pathlib import Path

import pytest

from balancecast.normalize.forecast import load_editions, observations, record_id
from balancecast.parsers.calendar import KA
from balancecast.parsers.gse_forecast import ParsedForecast, StructureError, parse_page
from balancecast.validation.forecast_checks import (check_anomalies, consistency_findings, explain_with_tokens,
                                                    verify_order)
from balancecast.validation.forecast_crosscheck import compare_page, text_values

ROOT = Path(__file__).resolve().parents[2]


def W(text, x0, top, size=6.0):
    return {"text": text, "x0": x0, "x1": x0 + 3.2 * len(text), "top": top, "bottom": top + size, "size": size}


def edges(xs, ys):
    return [{"orientation": "v", "x0": x, "top": ys[0]} for x in xs] + \
           [{"orientation": "h", "x0": xs[0], "top": y} for y in ys]


def annual_page(rows, year=2026, months=KA, total="სულ", title_year=None, extra=()):
    """Annual balance page: label band 30-250, 12 month bands of 40 pt from 250, total band 730-780."""
    xs = [30, 250] + [250 + 40 * (i + 1) for i in range(12)] + [780]
    ws = [W("ელექტროენერგიის", 300, 20), W("(სიმძლავრის)", 360, 20), W("საპროგნოზო", 410, 20), W("ბალანსი", 450, 20),
          W(str(title_year or year), 380, 30), W("წელი", 400, 30), W("ელექტროენერგიის", 31, 40), W("მიწოდება", 90, 40)]
    ys = [55, 70, 80]
    ws += [W(str(year), 420, 58), W("კალენდარული", 435, 58), W("წელი", 480, 58), W("დასახელება", 120, 62),
           W(total, 745, 62)] if total else [W("დასახელება", 120, 62)]
    for i, m in enumerate(months):
        ws.append(W(m, 255 + 40 * i, 72))
    top = 82
    def put(label, vals):
        nonlocal top
        ws.append(W(label, 32, top))
        for i, v in enumerate(vals):
            if v is not None:
                ws.append(W(v, (252 + 40 * i) if i < 12 else 735, top))
        ys.append(top + 8)
        top += 10
    for label, vals in rows["supply"]:
        put(label, vals)
    ws.append(W("ელექტროენერგიის", 31, top + 2)); ws.append(W("მოხმარება", 90, top + 2)); ys.append(top + 8); top += 10
    ws += [W(str(year), 420, top), W("კალენდარული", 435, top), W("წელი", 480, top), W("დასახელება", 120, top + 2),
           W("სულ", 745, top + 2)]
    for i, m in enumerate(KA):
        ws.append(W(m, 255 + 40 * i, top + 4))
    ys.append(top + 12); top += 14
    for label, vals in rows["consumption"]:
        put(label, vals)
    ws += list(extra)
    return ws, edges(xs, sorted(set([55] + ys)))


ROWS = {"supply": [("სულ გამომუშავება", ["1,0"] * 12 + ["12,0"]), ("თბოსადგურები", ["0,5"] * 11 + [None, "5,5"])],
        "consumption": [("სულ მოხმარება", ["2,0"] * 12 + ["24,0"])]}


def test_annual_page_parsed_with_sections_and_blank():
    ws, eg = annual_page(ROWS)
    out = ParsedForecast(2026)
    parse_page(ws, eg, 1, 2026, out)
    assert not out.errors and out.pages[0].page_kind == "balance" and out.pages[0].period == "year"
    by = {(c.section, c.label, c.column): c for c in out.cells}
    assert by[("supply", "სულ გამომუშავება", "01")].value == Decimal("1.0")
    assert by[("supply", "თბოსადგურები", "12")].status == "blank"
    assert by[("consumption", "სულ მოხმარება", "total")].raw == "24,0"
    assert {c.unit for c in out.cells} == {"მლნკვტსთ"}


def test_annual_header_missing_month_or_total_fails():
    ws, eg = annual_page(ROWS, months=KA[:11] + ["x"])
    with pytest.raises(StructureError):
        parse_page(ws, eg, 1, 2026, ParsedForecast(2026))
    ws, eg = annual_page(ROWS, total=None)
    with pytest.raises(StructureError):
        parse_page(ws, eg, 1, 2026, ParsedForecast(2026))


def test_page_year_must_be_stated():
    ws, eg = annual_page(ROWS, year=2025)
    with pytest.raises(StructureError):
        parse_page(ws, eg, 1, 2026, ParsedForecast(2026))


def test_stale_title_year_is_a_warning_when_header_states_the_year():
    ws, eg = annual_page(ROWS, title_year=2025)
    out = ParsedForecast(2026)
    parse_page(ws, eg, 1, 2026, out)
    assert [i.code for i in out.issues] == ["page_year_inconsistent"] and not out.errors


def test_number_outside_columns_is_an_error():
    ws, eg = annual_page(ROWS, extra=[W("5,00", 790, 82)])
    eg = [e for e in eg if not (e["orientation"] == "v" and e["x0"] == 780)] + [{"orientation": "v", "x0": 780, "top": 55},
                                                                               {"orientation": "v", "x0": 820, "top": 55}]
    out = ParsedForecast(2026)
    parse_page(ws, eg, 1, 2026, out)
    assert [i.code for i in out.errors] == ["outside_columns"]


def quarter_page(kinds=("თვე", "მინიმ.", "მაქსიმ."), months=("იანვარი", "თებერვალი", "მარტი"), sub="იანვარი - მარტი"):
    xs = [30, 250] + [250 + 40 * (i + 1) for i in range(9)]
    ws = [W("ელექტროენერგიის", 300, 20), W("(სიმძლავრის)", 360, 20), W("საპროგნოზო", 410, 20), W("ბალანსში", 450, 20),
          W("ელექტროსადგურების", 490, 20), W("მონაწილეობა", 550, 20)]
    ws += [W("2026", 380, 30), W("წლის", 400, 30)] + [W(t, 420 + 30 * i, 30) for i, t in enumerate(sub.split())]
    for g, m in enumerate(months):
        ws += [W("2026", 290 + 120 * g, 50), W("წ.", 305 + 120 * g, 50), W(m, 312 + 120 * g, 50)]
    ws.append(W("დასახელება", 100, 56))
    for i in range(9):
        ws.append(W(kinds[i % 3], 255 + 40 * i, 62))
    vals = ["10,0", "5", "20", "11,0", "6", "21", "12,0", "7", "22"]
    ws.append(W("ენგურჰესი", 32, 72))
    ws += [W(v, 255 + 40 * i, 72) for i, v in enumerate(vals)]
    return ws, edges(xs, [45, 55, 60, 70, 80])


def test_quarterly_page_columns_and_units():
    ws, eg = quarter_page()
    out = ParsedForecast(2026)
    parse_page(ws, eg, 6, 2026, out)
    assert out.pages[0].period == "q1" and out.pages[0].page_kind == "plants"
    got = {c.column: (c.raw, c.unit) for c in out.cells}
    assert got["01:energy"] == ("10,0", "მლნკვტსთ") and got["02:min"] == ("6", "მგვტ") and got["03:max"] == ("22", "მგვტ")


def test_quarterly_header_wrong_kind_order_or_months_fails():
    ws, eg = quarter_page(kinds=("მინიმ.", "თვე", "მაქსიმ."))
    with pytest.raises(StructureError):
        parse_page(ws, eg, 6, 2026, ParsedForecast(2026))
    ws, eg = quarter_page(months=("იანვარი", "მარტი", "თებერვალი"))
    with pytest.raises(StructureError):
        parse_page(ws, eg, 6, 2026, ParsedForecast(2026))


# ---------- cross-extractor (text side) ----------
def test_text_values_rules():
    lines = ["ელექტროენერგიის მიწოდება   30   31   30",        # above the first header: excluded
             "   დასახელება      იანვარი    თებერვალი",
             "საქართველოს რკინიგზა     15,0     14,2",            # "თვე" inside a word is not a header
             "25 შპს ორბი     2,8    3,0",
             "1      აფხაზეთი     1,5    2,5",                     # "#" column row number skipped
             "მომხმარებლებზე მიწოდება   1080,2gverdi 41144,9",    # footer printed over the row
             "                   19,085056 30,23266133"]
    assert text_values(lines, 4) == ["15,0", "14,2", "2,8", "3,0", "1,5", "2,5", "1080,2", "1144,9", "19,085056",
                                     "30,23266133"]


def test_compare_page_two_sided():
    lines = ["დასახელება იანვარი", "ა   1,0   2,0"]
    assert compare_page(["1,0", "2,0"], lines)["ok"]
    assert not compare_page(["1,0"], lines)["ok"]
    assert not compare_page(["1,0", "2,0", "3,0"], lines)["ok"]


def test_explain_with_tokens_exact():
    assert explain_with_tokens(["1", "2"], ["1", "2", "9"], ["9"])
    assert not explain_with_tokens(["1", "2"], ["1", "2", "9", "8"], ["9"])
    assert not explain_with_tokens(["1", "2"], ["1", "2"], ["9"])


class I:
    def __init__(self, code, msg, page, severity="error"):
        self.code, self.message, self.page, self.severity = code, msg, page, severity

    def as_dict(self):
        return self.__dict__


ANOM = [{"reference_year": 2026, "sha256": "s", "page": 10, "tokens": ["5,00"], "issue_codes": ["outside_columns"]}]


def test_anomaly_gate():
    x = {10: {"ok": False, "explained_by_anomaly": True}, 1: {"ok": True}}
    assert check_anomalies(2026, "s", [I("outside_columns", "5,00", 10)], x, ANOM)[0] == []
    assert check_anomalies(2026, "t", [I("outside_columns", "5,00", 10)], x, ANOM)[0]           # other sha
    assert check_anomalies(2026, "s", [I("outside_columns", "5,01", 10)], x, ANOM)[0]           # other token
    assert check_anomalies(2026, "s", [I("outside_columns", "5,00", 10), I("bad_cell", "x", 3)], x, ANOM)[0]
    assert check_anomalies(2026, "s", [], {1: {"ok": True}}, ANOM)[0]                           # not observed
    assert check_anomalies(2026, "s", [I("outside_columns", "5,00", 10)],
                           {10: {"ok": False, "explained_by_anomaly": False}}, ANOM)[0]


# ---------- editions ----------
def test_repo_edition_registry_and_rules(tmp_path):
    eds = load_editions(ROOT / "data" / "registry" / "gse_forecast_editions.csv")
    assert sorted(eds) == list(range(2019, 2027))
    assert {y for y, e in eds.items() if e["edition_class"] == "revised"} == set(range(2019, 2026))
    assert eds[2026]["edition_class"] == "original" and all(e["prospective_scoring_eligible"] == "false"
                                                             for e in eds.values())
    bad = tmp_path / "e.csv"
    with open(ROOT / "data" / "registry" / "gse_forecast_editions.csv", encoding="utf-8") as f:
        r = csv.DictReader(f)
        fields, rows = r.fieldnames, list(r)
    rows[0]["prospective_scoring_eligible"] = "true"
    with open(bad, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fields)
        w.writeheader()
        w.writerows(rows)
    with pytest.raises(ValueError):
        load_editions(bad)
    bad.write_text("\n".join(open(ROOT / "data" / "registry" / "gse_forecast_editions.csv", encoding="utf-8")
                             .read().splitlines()[:2]) + ",extra\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_editions(bad)


ED = {"order_action": "replace_annex", "order_no": "1-1/189", "order_date": "2025-05-22", "evidence_phrase": "ჩამოყალიბდეს ახალი თანდართული რედაქციით",
      "edition_class": "revised", "prospective_scoring_eligible": "false"}
TXT = "№ 1-1/189 ... „2025 წლის ელექტროენერგიის (სიმძლავრის) ბალანსი“ 2025 წლის 1 იანვრიდან ... ჩამოყალიბდეს ახალი თანდართული რედაქციით."


def test_verify_order():
    assert verify_order(2025, ED, TXT, "May 22, 2025, order № 1-1/189") == []
    assert verify_order(2025, ED | {"order_no": "1-1/18"}, TXT, "May 22, 2025, order № 1-1/18")
    assert verify_order(2025, ED, TXT.replace("ახალი", ""), "May 22, 2025, order № 1-1/189")
    assert verify_order(2024, ED, TXT, "May 22, 2025, order № 1-1/189")
    assert verify_order(2025, ED | {"order_date": "2025-05-23"}, TXT, "May 22, 2025, order № 1-1/189")


# ---------- normalization ----------
def test_observations_units_average_row_and_ids():
    ws, eg = quarter_page()
    p = ParsedForecast(2026)
    parse_page(ws, eg, 6, 2026, p)
    ws2, eg2 = annual_page({"supply": ROWS["supply"],
                            "consumption": [("საშუალო დღე-ღამური მოხმარება", ["47,8"] * 12 + [None])]})
    parse_page(ws2, eg2, 1, 2026, p)
    doc = {"file_id": 182, "url": "u", "sha256": "a" * 64, "source_version": 1, "retrieved_at": "t"}
    recs = observations(p, doc, ED | {"order_no": "1-1/1", "edition_class": "original"})
    by = {(r["page"], r["original_label"], r["column"]): r for r in recs}
    assert by[(6, "ენგურჰესი", "01:energy")]["value_mwh"] == Decimal("10000") and \
        by[(6, "ენგურჰესი", "01:energy")]["value_mw"] is None
    assert by[(6, "ენგურჰესი", "01:max")]["value_mw"] == Decimal("20") and by[(6, "ენგურჰესი", "01:max")]["value_mwh"] is None
    avg = by[(1, "საშუალო დღე-ღამური მოხმარება", "01")]
    assert avg["value_mwh"] is None and "unit_differs_from_column" in avg["quality_flags"]
    assert by[(1, "თბოსადგურები", "12")]["value_mwh"] is None and by[(1, "თბოსადგურები", "12")]["cell_status"] == "blank"
    assert len({r["record_id"] for r in recs}) == len(recs)
    assert record_id("1", "a", 1, 1, 1, "01") != record_id("1", "a", 1, 2, 1, "01")


def test_consistency_findings_flag_not_correct():
    ws, eg = annual_page({"supply": [("ა", ["1,0"] * 12 + ["13,0"])], "consumption": [("ბ", ["1,0"] * 12 + ["12,0"])]})
    p = ParsedForecast(2026)
    parse_page(ws, eg, 1, 2026, p)
    f = consistency_findings(p)
    assert [(x["check"], x["label"]) for x in f] == [("months_vs_total", "ა")]
    assert next(c for c in p.cells if c.label == "ა" and c.column == "total").raw == "13,0"   # unchanged


# ---------- builder gates (fake root; parser, text extraction and order check stubbed) ----------
def _builder():
    spec = importlib.util.spec_from_file_location("bgf", ROOT / "scripts" / "build_gse_forecast.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _root(tmp_path, years=(2025, 2026), ka_sha=None, extra=None):
    root = tmp_path / "root"
    (root / "data" / "manifests").mkdir(parents=True)
    (root / "data" / "registry").mkdir(parents=True)
    (root / "data" / "published" / "gse_actual_balance").mkdir(parents=True)
    shutil.copy(ROOT / "data" / "registry" / "gse_forecast_editions.csv", root / "data" / "registry")
    (root / "data" / "registry" / "gse_forecast_source_anomalies.json").write_text('{"anomalies": []}')
    (root / "data" / "manifests" / "expected_inventory.json").write_text(
        json.dumps({"gse_forecast_en": {"first": years[0], "last": years[-1]}}))
    eds = load_editions(root / "data" / "registry" / "gse_forecast_editions.csv")
    docs = {}
    def add(fid, kind, y, sha):
        for lang in ("en", "ka"):
            docs[f"gse:forecast_balance:{lang}:{fid}"] = {
                "current_meta": {"doc_kind": kind, "file_id": fid, "reference_year": y, "title": "t"},
                "current_url": "u", "versions": [{"sha256": (ka_sha if (lang == "ka" and ka_sha) else sha),
                                                  "first_seen": "2026-12-20"}]}
    for y in years:
        add(eds[y]["balance_file_id"], "forecast_annual", y, f"b{y}")
        add(eds[y]["order_file_id"], "ministerial_order", None, f"o{y}")
    for fid, y in (extra or []):
        add(fid, "forecast_annual", y, f"x{fid}")
    (root / "data" / "manifests" / "source_documents.json").write_text(json.dumps({"documents": docs}))
    (root / "data" / "published" / "gse_actual_balance" / "observations.csv").write_text(
        "reference_year,qualified_label,reference_month,period_type,value_mwh,quality_flags,record_id\n"
        "2025,Total Generation,1,month,900,,a1\n")
    return root


def _patch_builder(monkeypatch, m):
    def fake_parse(path, y):
        ws, eg = annual_page(ROWS, year=y)
        p = ParsedForecast(y)
        parse_page(ws, eg, 1, y, p)
        return p
    monkeypatch.setattr(m, "parse_pdf", fake_parse)
    monkeypatch.setattr(m, "order_text", lambda p: "")
    monkeypatch.setattr(m, "verify_order", lambda *a: [])
    monkeypatch.setattr(m, "page_lines", lambda path, pg: ["დასახელება", " ".join(["1,0"] * 12 + ["12,0"]),
                                                          " ".join(["0,5"] * 11 + ["5,5"]),
                                                          " ".join(["2,0"] * 12 + ["24,0"])])
    monkeypatch.setattr(m.RawStore, "cached_path", lambda self, sha, ext: Path(sha + ".pdf"))
    # the one-page synthetic edition is not a complete 4 x 5 edition; structure is tested separately below
    monkeypatch.setattr(m, "structure_problems", lambda p, sha, notes: ([], []))
    monkeypatch.setattr(m, "baseline_ref", lambda root, baseline: "abc123")
    monkeypatch.setattr(m, "snapshot_refs", lambda root, ref, folder, prev: {y: ref for y in prev})  # real Git: below


def _build(tmp_path, monkeypatch, root, bootstrap=True, accept=()):
    m = _builder()
    _patch_builder(monkeypatch, m)
    out = tmp_path / "out"
    return m.build(root, out, set(accept), None, out / "coverage.json", bootstrap), out


def test_builder_pass_then_baseline(tmp_path, monkeypatch):
    root = _root(tmp_path)
    rc, out = _build(tmp_path, monkeypatch, root)
    assert rc == 0 and sorted(p.name for p in out.glob("observations_*.csv")) == ["observations_2025.csv",
                                                                                 "observations_2026.csv"]
    comp = list(csv.DictReader(open(out / "forecast_vs_actual.csv", encoding="utf-8")))
    jan = next(r for r in comp if r["reference_year"] == "2025" and r["period"] == "1")
    assert jan["comparison_basis"] == "same_period" and Decimal(jan["forecast_minus_actual_mwh"]) == Decimal("100")
    assert {r["prospective_scoring_eligible"] for r in comp} == {"false"}
    assert not (tmp_path / "out.staging").exists()
    assert next(r for r in comp if r["reference_year"] == "2026")["comparison_basis"] == "no_actual"
    rc, _ = _build(tmp_path, monkeypatch, root, bootstrap=False)       # committed baseline reproduces
    assert rc == 0


def test_builder_requires_baseline(tmp_path, monkeypatch):
    rc, _ = _build(tmp_path, monkeypatch, _root(tmp_path), bootstrap=False)
    assert rc == 1


def test_builder_missing_year_fails(tmp_path, monkeypatch, capsys):
    root = _root(tmp_path, years=(2025, 2026))
    inv = root / "data" / "manifests" / "expected_inventory.json"
    inv.write_text(json.dumps({"gse_forecast_en": {"first": 2024, "last": 2026}}))
    assert _build(tmp_path, monkeypatch, root)[0] == 1
    assert "inventory:forecast_year_missing" in capsys.readouterr().out


def test_builder_duplicate_balance_fails(tmp_path, monkeypatch, capsys):
    assert _build(tmp_path, monkeypatch, _root(tmp_path, extra=[(999, 2026)]))[0] == 1
    assert "inventory:duplicate_balance_file" in capsys.readouterr().out


def test_builder_ka_file_differs_fails(tmp_path, monkeypatch, capsys):
    assert _build(tmp_path, monkeypatch, _root(tmp_path, ka_sha="other"))[0] == 1
    assert "inventory:ka_file_differs_or_missing" in capsys.readouterr().out


def test_builder_revision_needs_acceptance(tmp_path, monkeypatch, capsys):
    root = _root(tmp_path)
    assert _build(tmp_path, monkeypatch, root)[0] == 0
    man = root / "data" / "manifests" / "source_documents.json"
    d = json.loads(man.read_text())
    for lang in ("en", "ka"):
        d["documents"][f"gse:forecast_balance:{lang}:182"]["versions"].append({"sha256": "new", "first_seen": "x"})
    man.write_text(json.dumps(d))
    assert _build(tmp_path, monkeypatch, root, bootstrap=False)[0] == 1
    assert "coverage:file_changed" in capsys.readouterr().out
    assert _build(tmp_path, monkeypatch, root, bootstrap=False, accept=[2026])[0] == 0
    cov = json.loads((tmp_path / "out" / "coverage.json").read_text())["years"]["2026"]
    assert cov["sha256"] == "new" and cov["previous_revisions"][0]["sha256"] == "b2026"
    assert cov["previous_revisions"][0]["previous_data_git_ref"] == "abc123"
    assert _build(tmp_path, monkeypatch, root, bootstrap=False)[0] == 0          # history carried forward
    cov = json.loads((tmp_path / "out" / "coverage.json").read_text())["years"]["2026"]
    assert len(cov["previous_revisions"]) == 1


def test_builder_unexplained_crosscheck_fails(tmp_path, monkeypatch, capsys):
    root = _root(tmp_path)
    m = _builder()
    _patch_builder(monkeypatch, m)
    monkeypatch.setattr(m, "page_lines", lambda path, pg: ["დასახელება", "1,0"])
    assert m.build(root, tmp_path / "o", set(), None, tmp_path / "o" / "c.json", True) == 1
    assert "cross" in capsys.readouterr().out.lower()


def test_reading_order_keeps_raised_trailing_word_after_name():
    from balancecast.parsers.gse_forecast import _reading_order
    ws = [W("კასლეთიჰესი", 32, 100.0), W("2", 75, 98.9)]          # "2" printed ~1 pt higher
    assert [w["text"] for w in _reading_order(ws, 6.0)] == ["კასლეთიჰესი", "2"]


@pytest.mark.parametrize("glued", [False, True])
def test_consumer_printed_number_is_split_from_label(glued):
    ws, eg = annual_page(ROWS)
    ws[0:5] = [W("ელექტროენერგიის", 300, 20), W("(სიმძლავრის)", 360, 20), W("კომპანიების", 410, 20),
               W("და", 450, 20), W("პირდაპირი", 470, 20), W("მომხმარებლების", 520, 20)]
    for w in ws:
        if w["text"] == "სულ გამომუშავება":
            w["text"] = "10შპს" if glued else "10"
            if not glued:
                ws.append(W("შპს", 60, w["top"]))
            ws.append(W('"აითილები"', 90, w["top"]))
    if not glued:
        eg.append({"orientation": "v", "x0": 50, "top": 55})
    out = ParsedForecast(2026)
    parse_page(ws, eg, 4, 2026, out)
    c = next(c for c in out.cells if c.column == "01" and c.printed_no)
    assert (c.printed_no, c.label) == ("10", 'შპს "აითილები"') and out.pages[0].page_kind == "consumers"


def test_builder_failure_leaves_accepted_output_untouched(tmp_path, monkeypatch):
    root = _root(tmp_path)
    assert _build(tmp_path, monkeypatch, root)[0] == 0
    before = {f.name: f.read_bytes() for f in (tmp_path / "out").iterdir()}
    inv = root / "data" / "manifests" / "expected_inventory.json"
    inv.write_text(json.dumps({"gse_forecast_en": {"first": 2024, "last": 2026}}))
    assert _build(tmp_path, monkeypatch, root, bootstrap=False)[0] == 1
    assert {f.name: f.read_bytes() for f in (tmp_path / "out").iterdir()} == before


# ---------- QA round 1 regressions ----------
from balancecast.parsers.gse_forecast import FCell, ForecastPage, check_units, unit_markers  # noqa: E402
from balancecast.validation.forecast_checks import listing_date, quarter_vs_annual  # noqa: E402
from balancecast.validation.forecast_structure import compare_coverage, coverage_entry, structure_problems  # noqa: E402


def _cells(page, period, kind, rows, table=1, section="consumption"):
    """rows: [(label, {month: value or None})] -> energy cells of a full row on an annual or quarterly page."""
    out = []
    for r, (label, vals) in enumerate(rows, 1):
        if period == "year":
            cols = [(f"{m:02d}", m, "energy") for m in range(1, 13)] + [("total", None, "energy")]
        else:
            q = {"q1": (1, 2, 3), "q2": (4, 5, 6), "q3": (7, 8, 9), "q4": (10, 11, 12)}[period]
            cols = [(f"{m:02d}:{k}", m, k) for m in q for k in ("energy", "min", "max")]
        for col, m, meas in cols:
            v = vals.get(m) if meas == "energy" and m else None
            out.append(FCell(page, table, section, r, label, col, m, meas, "u", None if v is None else str(v),
                             None if v is None else Decimal(str(v)), "value" if v is not None else "blank"))
    return out


def _edition(pages):
    p = ParsedForecast(2021)
    for page, kind, period, rows in pages:
        p.pages.append(ForecastPage(page, "t", kind, period, 2021))
        p.cells += _cells(page, period, kind, rows)
    return p


def test_same_label_under_different_parents_is_not_cross_matched():
    """QA P1: 2021 p.1 rows 14 and 18 are both "საჯარო მიმწოდებელი" (Tbilisi company / EP Georgia)."""
    rows_a = [("თბილისის კომპანია", {7: 300}), ("საჯარო მიმწოდებელი", {7: 116.5}),
              ("ეპ ჯორჯია მიწოდება", {7: 400}), ("საჯარო მიმწოდებელი", {7: 135.5})]
    p = _edition([(1, "balance", "year", rows_a), (13, "balance", "q3", rows_a)])
    res = {k[2]: s for k, (s, a) in quarter_vs_annual(p).items() if k[3] == "07:energy"}
    assert res == {1: "equal", 2: "equal", 3: "equal", 4: "equal"}
    swapped = [rows_a[0], rows_a[3], rows_a[2], rows_a[1]]            # identical labels, parents preserved
    p = _edition([(1, "balance", "year", rows_a), (13, "balance", "q3", [rows_a[0], ("საჯარო მიმწოდებელი", {7: 135.5}),
                                                                          rows_a[2], ("საჯარო მიმწოდებელი", {7: 116.5})])])
    res = {k[2]: s for k, (s, a) in quarter_vs_annual(p).items() if k[3] == "07:energy"}
    assert res[2] == "differs" and res[4] == "differs"               # reported against the right parent row
    del swapped


def test_ambiguous_repeated_label_is_not_evaluable():
    rows_a = [("ა", {7: 1}), ("ბ", {7: 2}), ("ბ", {7: 3})]           # repeated label with the same anchor
    p = _edition([(1, "balance", "year", rows_a), (13, "balance", "q3", rows_a)])
    st = [s for k, (s, a) in quarter_vs_annual(p).items() if k[2] in (2, 3) and k[3] == "07:energy"]
    assert st == ["not_evaluable_ambiguous_row", "not_evaluable_ambiguous_row"]


def test_quarterly_flag_is_neutral_and_classified():
    p = _edition([(1, "balance", "year", [("ა", {7: 1})]), (13, "balance", "q3", [("ა", {7: 1}), ("ზ", {7: 5})])])
    doc = {"file_id": 1, "url": "u", "sha256": "s", "source_version": 1, "retrieved_at": "t"}
    recs = observations(p, doc, ED | {"order_no": "1-1/1"})
    q = [r for r in recs if r["page_period"] == "q3" and r["measure"] == "energy"]
    assert all("quarterly_energy_not_additive" in r["quality_flags"] for r in q)
    assert not any("duplicate_of_annual" in r["quality_flags"] for r in recs)


def _full_edition(drop=None, dup=None, cut=None):
    pages, n = [], 0
    for per in ("year", "q1", "q2", "q3", "q4"):
        for kind in ("balance", "plants", "small_hpp", "consumers"):
            n += 1
            if (kind, per) == drop:
                continue
            pages.append((n, kind, per, [("ა", {1: 1, 4: 1, 7: 1, 10: 1})]))
            if (kind, per) == dup:
                n += 1
                pages.append((n, kind, per, [("ა", {})]))
    p = _edition(pages)
    if cut:
        p.cells = [c for c in p.cells if not (c.page == 1 and c.column == cut)]
    return p


def test_structure_gate():
    assert structure_problems(_full_edition(), "s", [])[0] == []
    probs = structure_problems(_full_edition(drop=("plants", "q2")), "s", [])[0]
    assert [x["problem"] for x in probs] == ["structure:page_kind_period_count"]
    assert structure_problems(_full_edition(dup=("consumers", "q4")), "s", [])[0][0]["count"] == 2
    probs = structure_problems(_full_edition(cut="total"), "s", [])[0]
    assert probs[0]["problem"] == "structure:incomplete_row" and probs[0]["missing"] == ["total"]


class _I(I):
    pass


def test_page_notes_must_be_reviewed_and_observed():
    p = _full_edition()
    p.issues = [I("empty_page", "only a page-number footer", 5, "warning"),
                I("page_year_inconsistent", "title 2021, table headers [2022]", 20, "warning")]
    note = {"reference_year": 2021, "sha256": "s", "page": 5, "code": "empty_page", "text": "only a page-number footer"}
    probs, f = structure_problems(p, "s", [note])
    assert probs == [] and {x["check"] for x in f} == {"empty_page", "page_year_inconsistent"}
    assert structure_problems(p, "s", [])[0][0]["problem"] == "unreviewed_page_note"
    assert structure_problems(p, "other", [note])[0][0]["problem"] == "page_note_registry_sha_mismatch"
    p.issues = []
    assert structure_problems(p, "s", [note])[0][0]["problem"] == "page_note_not_observed"


def test_coverage_same_file_regression_and_history():
    ed = {"balance_file_id": 1, "order_file_id": 2, "order_no": "1-1/1", "order_date": "2026-01-08",
          "edition_class": "original"}
    full = coverage_entry(_full_edition(), ed, "s", "o")
    one = coverage_entry(_edition([(1, "balance", "year", [("ა", {1: 1})])]), ed, "s", "o")   # pages 20 -> 1
    new = {"2021": dict(one)}
    assert compare_coverage({"2021": full}, new, set(), "g", "d")[0]["problem"] == "coverage:same_file_output_changed"
    new = {"2021": dict(one)}
    assert compare_coverage({"2021": full}, new, {2021}, "g", "d") == []
    assert new["2021"]["previous_revisions"][0]["pages"] == full["pages"]
    assert compare_coverage({"2021": full}, {}, {2021}, "g", "d")[0]["problem"] == "coverage:year_missing"
    rep = coverage_entry(_edition([(1, "balance", "year", [("ბ", {1: 1}), ("ბ", {1: 1})])]), ed, "s", "o")
    assert [r[2] for r in rep["pages"]["1"]["rows"]] == ["ბ", "ბ"]                    # repeated labels counted


def test_edition_rules(tmp_path):
    from balancecast.normalize.forecast import ACTION_RULES
    src = ROOT / "data" / "registry" / "gse_forecast_editions.csv"
    with open(src, encoding="utf-8") as f:
        r = csv.DictReader(f)
        fields, rows = r.fieldnames, list(r)
    def check(year, **chg):
        rs = [dict(x) for x in rows]
        i = next(i for i, x in enumerate(rs) if x["reference_year"] == str(year))
        rs[i].update(chg)
        bad = tmp_path / "e.csv"
        with open(bad, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fields)
            w.writeheader()
            w.writerows(rs)
        return load_editions(bad)
    with pytest.raises(ValueError):
        check(2025, edition_class="original", prospective_scoring_eligible="true")   # replace phrase, class original
    with pytest.raises(ValueError):
        check(2025, order_action="other")
    with pytest.raises(ValueError):
        check(2026, prospective_scoring_eligible="true")                             # approved after 1 January
    assert check(2026, order_date="2025-12-20", prospective_scoring_eligible="true")[2026]
    assert ACTION_RULES["add_annex"][0] == "original"


def test_listing_date_and_full_date_check():
    assert listing_date("May 22, 2025, order № 1-1/189") == "2025-05-22"
    assert listing_date("8 January, 2020, order № 1-1/8") == "2020-01-08"
    assert listing_date("2023 წლის 18 აგვისტოს ბრძანება № 1-1/329") == "2023-08-18"
    ed = ED | {"order_action": "replace_annex"}
    assert verify_order(2025, ed, TXT, "May 22, 2025, order № 1-1/189") == []
    assert verify_order(2025, ed | {"order_date": "2025-04-22"}, TXT, "May 22, 2025, order № 1-1/189")
    assert verify_order(2025, ed | {"edition_class": "original"}, TXT, "May 22, 2025, order № 1-1/189")


def _chars(lines):
    out = []
    for top, text in lines:
        for i, ch in enumerate(text):
            out.append({"text": ch, "x0": 10 + 4 * i, "top": top, "size": 6.0})
    return out


def test_units_from_characters():
    hdr = [(10, "ენერგია"), (11.5, "(მლნ.კვტ.სთ)"), (10, " სიმძლავრე (მგვტ)")]
    assert unit_markers(_chars(hdr))[:2] == (1, 1)
    assert unit_markers(_chars([(10, "(ათას კვტ.სთ)")]))[2]                         # unknown unit is reported
    p = ParsedForecast(2026)
    p.pages.append(ForecastPage(1, "t", "balance", "year", 2026))
    check_units(p, 1, _chars([(10, "(მლნკვტსთ)")]))
    with pytest.raises(StructureError):
        check_units(p, 1, _chars([(10, "(გვტსთ)")]))                                # altered unit fails
    with pytest.raises(StructureError):
        check_units(p, 1, _chars([(10, "(მლნკვტსთ) (მგვტ)")]))                      # capacity unit on annual page


# ---------- QA round 2 regressions ----------
m = _builder()


def _digest(p, y=2021):
    import hashlib
    doc = {"file_id": 1, "url": "u", "sha256": "s", "source_version": 1, "retrieved_at": "t"}
    recs = observations(p, doc, ED | {"order_no": "1-1/1"})
    return hashlib.sha256(m.year_csv(recs, y).encode()).hexdigest()


def _cov(p):
    ed = {"balance_file_id": 1, "order_file_id": 2, "order_no": "1-1/1", "order_date": "2026-01-08",
          "edition_class": "original"}
    return coverage_entry(p, ed, "s", "o") | {"content_sha256": _digest(p)}


def test_same_file_changed_value_with_same_counts_fails():
    base = _full_edition()
    changed = _full_edition()
    c = next(c for c in changed.cells if c.status == "value")
    changed.cells[changed.cells.index(c)] = c._replace(raw="101", value=Decimal("101")) if hasattr(c, "_replace") \
        else __import__("dataclasses").replace(c, raw="101", value=Decimal("101"))
    a, b = _cov(base), _cov(changed)
    assert {k: v for k, v in a.items() if k != "content_sha256"} == {k: v for k, v in b.items() if k != "content_sha256"}
    probs = compare_coverage({"2021": a}, {"2021": b}, set(), "g", "d")
    assert probs[0]["problem"] == "coverage:same_file_output_changed" and probs[0]["fields"] == ["content_sha256"]


def test_same_file_value_reassigned_between_columns_fails():
    dc = __import__("dataclasses")
    base = _full_edition()
    moved = _full_edition()
    i = next(i for i, c in enumerate(moved.cells) if c.page == 1 and c.column == "01")
    j = next(j for j, c in enumerate(moved.cells) if c.page == 1 and c.column == "02")
    a, b = moved.cells[i], moved.cells[j]
    moved.cells[i] = dc.replace(a, raw=b.raw, value=b.value, status=b.status)
    moved.cells[j] = dc.replace(b, raw=a.raw, value=a.value, status=a.status)
    assert a.status != b.status or a.raw != b.raw
    probs = compare_coverage({"2021": _cov(base)}, {"2021": _cov(moved)}, set(), "g", "d")
    assert probs and probs[0]["problem"] == "coverage:same_file_output_changed"


def test_revision_refused_without_retrievable_baseline():
    a = _cov(_full_edition())
    b = dict(a, sha256="new")
    assert compare_coverage({"2021": a}, {"2021": b}, {2021}, None, "d")[0]["problem"] == \
        "coverage:revision_without_retrievable_baseline"
    b = dict(a, sha256="new")
    assert compare_coverage({"2021": a}, {"2021": b}, {2021}, "abc", "d") == []
    assert b["previous_revisions"][0]["content_sha256"] == a["content_sha256"]
    assert b["previous_revisions"][0]["previous_data_git_ref"] == "abc"


def test_baseline_ref_requires_committed_baseline(tmp_path):
    assert m.baseline_ref(tmp_path, tmp_path / "coverage.json") is None      # not a Git checkout


def test_page_without_cells_and_duplicate_cell_fail():
    dc = __import__("dataclasses")
    p = _full_edition()
    p.cells = [c for c in p.cells if c.page != 3]
    assert any(x["problem"] == "structure:page_without_cells" for x in structure_problems(p, "s", [])[0])
    p = _full_edition()
    p.cells.append(dc.replace(p.cells[0]))
    assert any(x["problem"] == "structure:duplicate_cell" for x in structure_problems(p, "s", [])[0])


# ---------- QA round 3: the superseded snapshot must be provably retrievable (real Git fixtures) ----------
def _git_repo(tmp_path, csv_bytes):
    import hashlib, subprocess
    root = tmp_path / "repo"
    folder = root / "data" / "published" / "gse_forecast_balance"
    folder.mkdir(parents=True)
    good = b"record_id,value\nr1,1\n"
    cov = {"years": {"2021": {"sha256": "s", "content_sha256": hashlib.sha256(good).hexdigest()}}}
    (folder / "coverage.json").write_text(json.dumps(cov))
    if csv_bytes is not None:
        (folder / "observations_2021.csv").write_bytes(csv_bytes)
    g = ["git", "-C", str(root)]
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(g + ["add", "-A"], check=True)
    subprocess.run(g + ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "b"], check=True)
    return root, folder, cov["years"], good


@pytest.mark.parametrize("case", ["missing_csv", "mismatched_csv", "matching_csv"])
def test_revision_needs_committed_matching_snapshot(tmp_path, case):
    content = {"missing_csv": None, "mismatched_csv": b"record_id,value\nr1,2\n",
               "matching_csv": b"record_id,value\nr1,1\n"}[case]
    root, folder, prev, good = _git_repo(tmp_path, content)
    ref = m.baseline_ref(root, folder / "coverage.json")
    assert ref and len(ref) == 40                                   # coverage alone is committed in all three
    refs = m.snapshot_refs(root, ref, folder, prev)
    new = {"2021": dict(prev["2021"], sha256="new")}
    probs = compare_coverage(prev, new, {2021}, refs, "d")
    if case == "matching_csv":
        assert probs == [] and new["2021"]["previous_revisions"][0]["previous_data_git_ref"] == ref
    else:
        assert refs["2021"] is None
        assert probs == [{"year": 2021, "problem": "coverage:revision_without_retrievable_baseline"}]
