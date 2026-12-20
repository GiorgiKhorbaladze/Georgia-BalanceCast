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


ED = {"order_no": "1-1/189", "order_date": "2025-05-22", "evidence_phrase": "ჩამოყალიბდეს ახალი თანდართული რედაქციით",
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
    assert "coverage:sha256_changed" in capsys.readouterr().out
    assert _build(tmp_path, monkeypatch, root, bootstrap=False, accept=[2026])[0] == 0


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
