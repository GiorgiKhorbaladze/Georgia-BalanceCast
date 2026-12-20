"""Expected-publication logic for monthly actual balances (Asia/Tbilisi).

Rule from the project brief: on day 20 of month M the pipeline looks for the
actual balance of month M-1. If not yet published, the period is
"awaiting_publication" and is re-checked on subsequent runs. This module is pure
logic (no I/O) so that it can be unit-tested; GitHub Actions scheduling is
best-effort and the workflow only decides WHEN to call it.
"""
from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

TBILISI = ZoneInfo("Asia/Tbilisi")
CHECK_DAY = 20


def previous_month(year: int, month: int) -> tuple[int, int]:
    return (year - 1, 12) if month == 1 else (year, month - 1)


def expected_period(today: date) -> tuple[int, int]:
    """Latest month whose actual balance is expected to be available on `today`.

    Before day 20 the expectation is two months back; from day 20 one month back.
    Missed runs are harmless: the function depends only on the date.
    """
    y, m = previous_month(today.year, today.month)
    if today.day < CHECK_DAY:
        y, m = previous_month(y, m)
    return y, m


def tbilisi_today(now: datetime | None = None) -> date:
    now = now or datetime.now(tz=TBILISI)
    return now.astimezone(TBILISI).date()


def status_for(today: date, latest_available: tuple[int, int] | None) -> dict:
    exp = expected_period(today)
    if latest_available is not None and latest_available >= exp:
        st = "up_to_date"
    else:
        st = "awaiting_publication"
    return {"checked_on": today.isoformat(), "expected_period": f"{exp[0]:04d}-{exp[1]:02d}",
            "latest_available": None if latest_available is None else f"{latest_available[0]:04d}-{latest_available[1]:02d}",
            "status": st}
