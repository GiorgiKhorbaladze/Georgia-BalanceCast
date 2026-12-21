"""ESCO balance parser (offline, synthetic inputs; the real files are checked by the builder and audit)."""
from collections import Counter

from balancecast.parsers.esco_balance import NUM, UNIT_ANY, _bands, _decode, _join_thousands
from balancecast.validation.esco_crosscheck import tokens


def test_legacy_font_decoding_only_for_legacy_fonts():
    assert _decode({"text": "sul gamomuSaveba", "fontname": "ABCDEE+AcadNusx"}) == "სულ გამომუშავება"
    assert _decode({"text": "saqarTvelos", "fontname": "XYZ+BolnisiMtavruli"}) == "საქართველოს"
    assert _decode({"text": "961.5", "fontname": "ArialMT"}) == "961.5"


def test_thousands_joined_only_when_adjacent():
    assert _join_thousands([(10, 14, "1"), (15, 40, "154.883")]) == [(10, 40, "1 154.883")]
    assert _join_thousands([(10, 14, "1"), (30, 55, "154.883")]) == [(10, 14, "1"), (30, 55, "154.883")]
    assert _join_thousands([(10, 30, "12.5"), (31, 50, "154.883")]) == [(10, 30, "12.5"), (31, 50, "154.883")]


def test_numbers_and_units():
    assert NUM.match("1,047.539") and NUM.match("0.000") and not NUM.match("1931-2007")
    assert UNIT_ANY.findall("(მლნკვტსთ)") == ["(მლნკვტსთ)"]
    assert UNIT_ANY.findall("(ათასკვტსთ)") == ["(ათასკვტსთ)"]          # any other unit is visible to the gate


def test_column_bands_from_rules_or_midpoints():
    heads = [{"x0": 100, "x1": 120}, {"x0": 150, "x1": 170}, {"x0": 200, "x1": 220}]
    assert _bands(heads, [95, 135, 185, 235], 90) == [(95, 135), (135, 185), (185, 235)]
    assert _bands(heads, [], 90) == [(90, 135.0), (135.0, 185.0), (185.0, 235.0)]   # 2006: no vertical rules


def test_shared_tokenizer():
    assert tokens(["- xrami-1   1 154.883   1,047.539"]) == Counter({"1": 2, "154.883": 1, "1,047.539": 1})
