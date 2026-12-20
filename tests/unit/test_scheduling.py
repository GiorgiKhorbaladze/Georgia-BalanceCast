from datetime import date, datetime, timezone

from balancecast.scheduling import expected_period, status_for, tbilisi_today


def test_brief_examples():
    assert expected_period(date(2026, 12, 20)) == (2026, 11)
    assert expected_period(date(2027, 1, 20)) == (2026, 12)
    assert expected_period(date(2027, 2, 20)) == (2027, 1)


def test_before_day_20_expects_two_months_back():
    assert expected_period(date(2027, 1, 19)) == (2026, 11)
    assert expected_period(date(2027, 2, 1)) == (2026, 12)


def test_delayed_publication_then_recovery():
    s = status_for(date(2027, 1, 20), (2026, 11))
    assert s["status"] == "awaiting_publication" and s["expected_period"] == "2026-12"
    # a missed run on the 20th is caught up by any later run
    assert status_for(date(2027, 1, 23), (2026, 12))["status"] == "up_to_date"
    assert status_for(date(2027, 1, 20), None)["status"] == "awaiting_publication"


def test_tbilisi_timezone_boundary():
    # 2026-12-19 21:30 UTC is already 2026-12-20 01:30 in Tbilisi (UTC+4)
    assert tbilisi_today(datetime(2026, 12, 19, 21, 30, tzinfo=timezone.utc)) == date(2026, 12, 20)
