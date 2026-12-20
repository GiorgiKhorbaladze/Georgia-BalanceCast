"""Validation of parsed GSE forecast editions (Phase 1B(b)).

Extraction checks (block the build): parser errors, the per-page poppler comparison,
order-text verification of the edition registry, reviewed source anomalies matched exactly.
Source-consistency findings (published, never "corrected"): monthly values vs the row total
on annual pages, and quarterly-page energy vs the annual page for the same row and month.
"""
from __future__ import annotations

import re
from collections import defaultdict
from decimal import Decimal

from ..parsers.numbers import decimals, parse_number


def _half_unit(*vals: Decimal) -> Decimal:
    return sum(Decimal(1).scaleb(-decimals(v)) / 2 for v in vals) + Decimal("1e-9")


def consistency_findings(p) -> list[dict]:
    pages = {pg.page: pg for pg in p.pages}
    out = []
    rows = defaultdict(dict)
    for c in p.cells:
        rows[(c.page, c.table_no, c.row_no)][c.column] = c
    for (page, t, r), cols in rows.items():
        if pages[page].period != "year" or "total" not in cols:
            continue
        tot = cols["total"]
        ms = [cols[f"{m:02d}"] for m in range(1, 13) if f"{m:02d}" in cols]
        vals = [c.value for c in ms if c.value is not None]
        if tot.value is None or not vals:
            continue
        diff = sum(vals) - tot.value
        if abs(diff) > _half_unit(*vals, tot.value):
            out.append({"check": "months_vs_total", "status": "differs", "page": page, "table_no": t, "row_no": r, "column": "total",
                        "label": tot.label, "months_sum": str(sum(vals)), "total": tot.raw, "diff": str(diff)})
    annual = {}
    for c in p.cells:
        pg = pages[c.page]
        if pg.period == "year" and c.column != "total":
            annual[(pg.page_kind, c.section, c.label, c.month)] = c
    for c in p.cells:
        pg = pages[c.page]
        if pg.period == "year" or c.measure != "energy":
            continue
        a = annual.get((pg.page_kind, c.section, c.label, c.month))
        base = {"check": "quarter_vs_annual", "page": c.page, "table_no": c.table_no, "row_no": c.row_no,
                "column": c.column, "label": c.label}
        if a is None:
            out.append(base | {"status": "no_annual_row_with_same_label"})
        elif (a.value is None) != (c.value is None):
            out.append(base | {"status": "value_vs_blank", "annual": a.raw, "quarter": c.raw})
        elif a.value is not None and abs(a.value - c.value) > Decimal(1).scaleb(
                -min(decimals(a.value), decimals(c.value))) / 2 + Decimal("1e-9"):
            out.append(base | {"status": "differs", "annual": a.raw, "quarter": c.raw})
    return out


def _despace(s: str) -> str:
    return re.sub(r"\s+", "", s)


def verify_order(year: int, edition: dict, order_text: str, listing_title: str) -> list[str]:
    """The registry row must be backed by the order text and GSE's listing title."""
    t = _despace(order_text)
    spaced = re.sub(r"\s+", " ", order_text)
    probs = []
    no = edition["order_no"]
    digits = no.split("/")[-1]
    if not re.search(rf"1-1\s*[/\-]\s*{digits}(?!\d)", spaced):
        probs.append(f"order number {no} not in order text")
    if not re.search(rf"1-1[/\-]?{digits}(?!\d)", _despace(listing_title)):
        probs.append(f"order number {no} not in GSE listing title {listing_title!r}")
    if _despace(edition["evidence_phrase"]) not in t:
        probs.append(f"evidence phrase {edition['evidence_phrase']!r} not in order text")
    if not re.search(rf"{year}წლის1იანვ", t):
        probs.append(f"order text does not name the {year} balance period")
    y, m, d = edition["order_date"].split("-")
    if y not in _despace(listing_title) or str(int(d)) not in re.findall(r"\d+", listing_title):
        probs.append(f"order date {edition['order_date']} not consistent with listing title {listing_title!r}")
    return probs


def check_anomalies(year: int, sha: str, issues: list, xpages: dict, anomalies: list[dict]) -> tuple[list[dict], dict]:
    """Match parser out-of-table issues and poppler extra tokens to the reviewed anomaly registry.

    Returns (problems, accepted_by_page)."""
    problems, accepted = [], {}
    mine = [a for a in anomalies if a["sha256"] == sha]
    for a in anomalies:
        if a["reference_year"] == year and a["sha256"] != sha:
            problems.append({"year": year, "problem": "anomaly_registry_sha_mismatch", "page": a["page"]})
    err_pages = defaultdict(list)
    for i in issues:
        if i.severity == "error":
            err_pages[i.page].append(i)
    for page, errs in err_pages.items():
        a = next((x for x in mine if x["page"] == page), None)
        toks = [t for e in errs for t in e.message.split()]
        if a is None or any(e.code not in a["issue_codes"] for e in errs) or toks != a["tokens"]:
            problems.append({"year": year, "problem": "parser_errors", "page": page,
                             "issues": [e.as_dict() for e in errs]})
        else:
            accepted[page] = a
    for page, x in xpages.items():
        if x["ok"]:
            continue
        a = accepted.get(page)
        if a is None or not x.get("explained_by_anomaly"):
            problems.append({"year": year, "problem": "cross_extractor", "page": page, "detail": x})
    for a in mine:
        if a["page"] not in accepted:
            problems.append({"year": year, "problem": "anomaly_not_observed", "page": a["page"]})
    return problems, accepted


def explain_with_tokens(parser_values: list[str], text_values: list[str], tokens: list[str]) -> bool:
    """True if removing exactly `tokens` (in order, each once) from the text sequence yields the parser sequence."""
    rest, it = list(text_values), 0
    out = []
    for v in rest:
        if it < len(tokens) and parse_number(v) == parse_number(tokens[it]):
            it += 1
            continue
        out.append(v)
    return it == len(tokens) and [parse_number(v) for v in out] == [parse_number(v) for v in parser_values]
