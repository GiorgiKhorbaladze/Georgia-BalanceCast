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
