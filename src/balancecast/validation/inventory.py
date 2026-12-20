"""Inventory completeness gate (QA round 2, P1-2).

The audit must fail if discovery returns nothing, or if any year of the verified
baseline is missing, duplicated or has an unknown reference year. Baseline:
`data/manifests/expected_inventory.json` (verified 2026-12-20).

Extension policy: years after the baseline's last year are accepted and reported as
`new_years`; they never fail the gate. The year of the latest expected actual period
(`scheduling.expected_period`) must be present once that year is reached; future months
are never required.
"""
from __future__ import annotations

from collections import Counter
from datetime import date

from ..scheduling import expected_period


def check_series(name: str, years: list[int | None], first: int, last: int, today: date | None = None,
                 require_current: bool = False) -> dict:
    cnt = Counter(years)
    unknown = cnt.pop(None, 0)
    expected = set(range(first, last + 1))
    if require_current and today is not None:
        expected.add(expected_period(today)[0])
    missing = sorted(expected - set(cnt))
    dups = sorted(y for y, n in cnt.items() if n > 1)
    new = sorted(y for y in cnt if y > last)
    before = sorted(y for y in cnt if y < first)
    problems = []
    if not years:
        problems.append("empty discovery")
    if missing:
        problems.append(f"missing years {missing}")
    if dups:
        problems.append(f"duplicate years {dups}")
    if unknown:
        problems.append(f"{unknown} documents with unknown reference year")
    if before:
        problems.append(f"years before verified baseline {before} (baseline needs review)")
    return {"series": name, "expected_first": first, "expected_last": last, "found": len(years),
            "years_found": sorted(cnt), "missing": missing, "duplicates": dups, "unknown_year_docs": unknown,
            "new_years": new, "status": "ok" if not problems else "fail", "problems": problems}


def check_inventory(gse_docs, esco_years: list[int], baseline: dict, today: date) -> list[dict]:
    """gse_docs: SourceDocument-like objects with page_key, lang, doc_kind, reference_year."""
    out = []
    b = baseline["gse_actual_en"]
    years = [d.reference_year for d in gse_docs if d.page_key == "actual_balance" and d.lang == "en"]
    out.append(check_series("gse_actual_en", years, b["first"], b["last"], today, require_current=True))
    b = baseline["gse_forecast_en"]
    years = [d.reference_year for d in gse_docs
             if d.page_key == "forecast_balance" and d.lang == "en" and d.doc_kind == "forecast_annual"]
    out.append(check_series("gse_forecast_en", years, b["first"], b["last"]))
    b = baseline["esco_balance"]
    out.append(check_series("esco_balance", list(esco_years), b["first"], b["last"]))
    return out


def check_validated(validated_years: list[int], baseline: dict, today: date) -> dict:
    b = baseline["gse_actual_en"]
    return check_series("gse_actual_validated", validated_years, b["first"], b["last"], today, require_current=True)
