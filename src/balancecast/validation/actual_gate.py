"""Fail-closed gates for the GSE actual-balance build (QA 1B(a) P1-A, P1-C).

* `check_editions`: exactly one active English edition per year, every year of the
  verified inventory present (later years allowed), a Georgian edition for every year
  except reviewed known absences.
* `check_months`: every year except the latest must cover 12 months.
* `check_ka_crosscheck`: the poppler re-read of the Georgian edition must pass, or
  match a reviewed exception exactly (`data/registry/ka_crosscheck_exceptions.json`).
"""
from __future__ import annotations

from decimal import Decimal

from ..parsers.numbers import parse_number

KNOWN_NO_KA_EDITION = {2000: "KA file byte-identical to EN (verified 2026-12-20)"}


def check_editions(en_years: dict[int, list[str]], ka_years: dict[int, list[str]], identical: dict[int, bool],
                   first: int, last: int) -> list[dict]:
    out = []
    for y in range(first, last + 1):
        if y not in en_years:
            out.append({"year": y, "problem": "inventory:en_year_missing"})
    years = sorted(en_years)
    if years and years != list(range(years[0], years[-1] + 1)):
        out.append({"problem": "inventory:en_years_not_contiguous", "years": years})
    for y, keys in sorted(en_years.items()):
        if y < first:
            out.append({"year": y, "problem": "inventory:en_year_before_baseline", "keys": keys})
        if len(keys) != 1:
            out.append({"year": y, "problem": "inventory:duplicate_en_edition", "keys": keys})
        kas = ka_years.get(y, [])
        if len(kas) > 1:
            out.append({"year": y, "problem": "inventory:duplicate_ka_edition", "keys": kas})
        no_ka = not kas or identical.get(y, False)
        if no_ka and y not in KNOWN_NO_KA_EDITION:
            out.append({"year": y, "problem": "inventory:ka_edition_missing"})
        if not no_ka and y in KNOWN_NO_KA_EDITION:
            out.append({"year": y, "problem": "inventory:known_absent_ka_edition_appeared"})
    return out


def check_months(months_by_year: dict[int, list[str]]) -> list[dict]:
    out = []
    if not months_by_year:
        return [{"problem": "inventory:no_years"}]
    latest = max(months_by_year)
    full = [f"{m:02d}" for m in range(1, 13)]
    for y, ms in sorted(months_by_year.items()):
        if y != latest and ms != full:
            out.append({"year": y, "problem": "coverage:past_year_incomplete", "months": ms})
        if not ms or ms != full[:len(ms)]:
            out.append({"year": y, "problem": "coverage:months_not_from_january", "months": ms})
    return out


def _eq(a: str, b: str) -> bool:
    return parse_number(a) == parse_number(b)


def check_ka_crosscheck(year: int, ka_sha: str, ka_parsed, xka: dict, exceptions: list[dict]) -> tuple[list[dict], str]:
    """Return (problems, status) with status ok | reviewed_exception | failed."""
    if xka["ok"]:
        return [], "ok"
    exc = [e for e in exceptions if e["ka_sha256"] == ka_sha]
    fail = [{"year": year, "problem": "cross_extractor_ka", "detail": {k: xka[k] for k in
             ("mismatched", "not_found", "unconsumed_source_rows")}}]
    if len(exc) != 1 or exc[0]["year"] != year:
        return fail, "failed"
    e = exc[0]
    cells = {(c.row_no, c.column): c for c in ka_parsed.cells}
    by_row: dict[int, list[dict]] = {}
    for c in e["cells"]:
        by_row.setdefault(c["row_no"], []).append(c)
    reasons = []
    if xka["not_found"]:
        reasons.append("not_found rows present")
    for c in e["cells"]:
        pc = cells.get((c["row_no"], c["column"]))
        if pc is None or pc.status != "value" or pc.raw != c["token"] or pc.qualified != c["qualified_label"]:
            reasons.append(f"cell {c['row_no']}/{c['column']} does not hold {c['token']!r}")
    mism = {m["row_no"]: m for m in xka["mismatched"]}
    if set(mism) != set(by_row):
        reasons.append(f"mismatched rows {sorted(mism)} != reviewed {sorted(by_row)}")
    expected_leftover = []
    for rn in sorted(by_row):
        toks = [c["token"] for c in sorted(by_row[rn], key=lambda c: c["column"])]
        expected_leftover.append(toks)
        m = mism.get(rn)
        if m is None:
            continue
        mine, theirs = m["pdfplumber"], m["pdftotext"]
        if len(mine) != len(toks) + len(theirs) or not all(_eq(a, b) for a, b in zip(mine, toks + theirs)):
            reasons.append(f"row {rn}: parser sequence is not offset tokens + poppler row")
    left = [u["values"] for u in xka["unconsumed_source_rows"]]
    if any(u["label"] for u in xka["unconsumed_source_rows"]):
        reasons.append("labelled unconsumed source row")
    if len(left) != len(expected_leftover) or not all(
            len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b)) for a, b in zip(left, expected_leftover)):
        reasons.append(f"unconsumed numeric lines {left} != reviewed offset tokens {expected_leftover}")
    if reasons:
        fail[0]["exception_rejected"] = reasons
        return fail, "failed"
    return [], "reviewed_exception"
