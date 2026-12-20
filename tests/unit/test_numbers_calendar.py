from decimal import Decimal

import pytest

from balancecast.parsers.calendar import average_mw, days_in_month, hours_in_period, month_number
from balancecast.parsers.georgian import decode_acadnusx
from balancecast.parsers.numbers import decimals, parse_number


@pytest.mark.parametrize("tok,exp", [
    ("7073.00", "7073.00"), ("1 102,67", "1102.67"), ("1 363.608", "1363.608"),
    ("-23,99", "-23.99"), ("0,0007", "0.0007"), ("13837,7", "13837.7"), ("0", "0"),
    ("1,234.5", "1234.5"), ("1.234,5", "1234.5"), ("\u221245.1", "-45.1"),
])
def test_parse_number(tok, exp):
    assert parse_number(tok) == Decimal(exp)


@pytest.mark.parametrize("tok", [None, "", "  ", "-"])
def test_blank_is_none_not_zero(tok):
    assert parse_number(tok) is None


@pytest.mark.parametrize("tok", ["abc", "1,2,3", "1.2.3", "12a"])
def test_invalid_numbers_raise(tok):
    with pytest.raises(ValueError):
        parse_number(tok)


def test_decimals_preserved():
    assert decimals(parse_number("1 363.608")) == 3
    assert decimals(parse_number("7073.0")) == 1


@pytest.mark.parametrize("name,n", [("January", 1), ("Feb", 2), ("იანვარი", 1), ("Tebervali", 2),
                                    ("seqtemberi", 9), ("დეკემბერი", 12), ("Total", None)])
def test_month_names(name, n):
    assert month_number(name) == n


def test_leap_years():
    assert days_in_month(2024, 2) == 29
    assert days_in_month(2025, 2) == 28
    assert days_in_month(1900, 2) == 28
    assert days_in_month(2000, 2) == 29
    assert hours_in_period(2024) == 8784
    assert hours_in_period(2025, 1) == 744


def test_average_mw_uses_true_period_length():
    # 744 MWh in a 31-day month = 1 MW average; February 2024 has 696 h
    assert average_mw(744, 2025, 1) == 1.0
    assert average_mw(696, 2024, 2) == 1.0


def test_acadnusx_decoding():
    assert decode_acadnusx("saqarTvelos") == "საქართველოს"
    assert decode_acadnusx("ianvari") == "იანვარი"
