from decimal import Decimal

from balancecast.validation.crosscheck import row_tokens


def test_row_tokens_layout_line():
    lab, nums = row_tokens("Total Generation                    910,16           994,86         1 102,67        12663,8")
    assert lab == "Total Generation" and nums == ["910,16", "994,86", "1 102,67", "12663,8"]


def test_row_tokens_label_with_digit_and_negative():
    lab, nums = row_tokens("Khelvachauri HPP 1      28,65     -36,15")
    assert lab == "Khelvachauri HPP 1" and nums == ["28,65", "-36,15"]


def test_row_tokens_text_after_numbers_is_rejected():
    assert row_tokens("Something    1,0    gverdi 1") == ("", [])


def _parsed(rows):
    from balancecast.parsers.gse_actual import Cell, ParsedBalance
    from balancecast.parsers.numbers import parse_number
    p = ParsedBalance("t", 2026, "Mln.kWh", ["01", "02", "total"])
    for i, (label, vals) in enumerate(rows, 1):
        for c, raw in zip(["01", "02", "total"], vals):
            p.cells.append(Cell(i, label, label, c, raw, parse_number(raw), "value" if raw else "blank"))
    return p


HDR = "            January   February   December"


def test_blank_row_does_not_consume_next_same_label_row():
    from balancecast.validation.crosscheck import compare
    p = _parsed([("- Export", [None, None, None]), ("- Export", ["1,5", "2,5", "4,0"])])
    lines = [HDR, "- Export", "- Export        1,5        2,5        4,0"]
    r = compare(p, lines)
    assert r["ok"] and r["blank_rows"] == 1 and r["matched"] == 1


def test_numbers_for_a_blank_parsed_row_are_unconsumed():
    from balancecast.validation.crosscheck import compare
    p = _parsed([("- Export", [None, None, None])])
    r = compare(p, [HDR, "- Export        1,5        2,5        4,0"])
    assert not r["ok"] and r["unconsumed_source_rows"]


def test_georgian_legacy_month_header_recognised():
    from balancecast.validation.crosscheck import source_rows
    rows, _ = source_rows(["saxeli   ianvari  Tebervali ... dekemberi   sul", "ენგურჰესი    1,0    2,0"])
    assert rows == [("ენგურჰესი", ["1,0", "2,0"])]
