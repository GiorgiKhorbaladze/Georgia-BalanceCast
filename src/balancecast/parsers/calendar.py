"""Month names (Georgian Unicode, Georgian legacy-font transliteration, English) and period helpers."""
from __future__ import annotations

import calendar

EN = ["january", "february", "march", "april", "may", "june", "july", "august",
      "september", "october", "november", "december"]
KA = ["იანვარი", "თებერვალი", "მარტი", "აპრილი", "მაისი", "ივნისი", "ივლისი",
      "აგვისტო", "სექტემბერი", "ოქტომბერი", "ნოემბერი", "დეკემბერი"]
# AcadNusx-style legacy encoding as it appears in extracted GSE text (e.g. "ianvari", "Tebervali")
KA_LEGACY = ["ianvari", "tebervali", "marti", "aprili", "maisi", "ivnisi", "ivlisi",
             "agvisto", "seqtemberi", "oqtomberi", "noemberi", "dekemberi"]

_LOOKUP = {}
for _i, (_e, _k, _l) in enumerate(zip(EN, KA, KA_LEGACY), start=1):
    _LOOKUP[_e] = _i
    _LOOKUP[_e[:3]] = _i
    _LOOKUP[_k] = _i
    _LOOKUP[_l] = _i


def month_number(name: str) -> int | None:
    key = name.strip().strip(".").lower()
    return _LOOKUP.get(key)


def days_in_month(year: int, month: int) -> int:
    return calendar.monthrange(year, month)[1]


def hours_in_period(year: int, month: int | None = None) -> int:
    """Nominal hours (no DST adjustment; Georgia has not observed DST since 2005)."""
    if month is None:
        return (366 if calendar.isleap(year) else 365) * 24
    return days_in_month(year, month) * 24


def average_mw(mwh: float, year: int, month: int | None = None) -> float:
    """Average power over a fully covered calendar period. Only valid when the value
    covers the entire month/year (not year-to-date or partial periods)."""
    return mwh / hours_in_period(year, month)
