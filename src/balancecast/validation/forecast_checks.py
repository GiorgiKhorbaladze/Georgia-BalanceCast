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


def _row_identities(rows: list[tuple]) -> dict:
    """rows: ordered [(row_key, label)] of one page section. Unique labels identify themselves;
    a repeated label is qualified by its anchor, the nearest preceding row whose label is unique
    (e.g. "საჯარო მიმწოდებელი" under the Tbilisi company vs under EP Georgia)."""
    from collections import Counter
    n = Counter(l for _, l in rows)
    out, anchor = {}, None
    for k, l in rows:
        out[k] = (l, None) if n[l] == 1 else (l, anchor)
        if n[l] == 1:
            anchor = l
    return out, n


def quarter_vs_annual(p) -> dict:
    """Classify every quarterly-page energy cell against the annual page of the same kind.

    Returns {(page, table, row, column): (status, annual_cell)} with status one of
    equal | both_blank | differs | value_vs_blank | no_annual_row_with_same_label |
    not_evaluable_ambiguous_row. Ambiguous rows are never matched by position or by the last row."""
    pages = {pg.page: pg for pg in p.pages}
    sect = defaultdict(list)          # (page, section) -> ordered unique row keys with label
    seen = set()
    for c in p.cells:
        rk = (c.page, c.table_no, c.row_no)
        if rk not in seen:
            seen.add(rk)
            sect[(c.page, c.section)].append((rk, c.label))
    ident, counts = {}, {}
    for (page, sec), rows in sect.items():
        ids, n = _row_identities(rows)
        ident.update(ids)
        counts[(page, sec)] = n
    annual_rows = defaultdict(list)   # (kind, section, identity) -> [row key]
    annual_by_label = defaultdict(list)
    for (page, sec), rows in sect.items():
        if pages[page].period != "year":
            continue
        for rk, l in rows:
            annual_rows[(pages[page].page_kind, sec, ident[rk])].append(rk)
            annual_by_label[(pages[page].page_kind, sec, l)].append(rk)
    cell = {(c.page, c.table_no, c.row_no, c.column): c for c in p.cells}
    out = {}
    for c in p.cells:
        pg = pages[c.page]
        if pg.period == "year" or c.measure != "energy":
            continue
        rk = (c.page, c.table_no, c.row_no)
        kind_key = (pg.page_kind, c.section)
        by_label = annual_by_label.get(kind_key + (c.label,), [])
        if not by_label:
            status, a = "no_annual_row_with_same_label", None
        else:
            q_dup = counts[(c.page, c.section)][c.label] > 1
            cands = annual_rows.get(kind_key + (ident[rk],), []) if q_dup else by_label
            if len(cands) != 1 or (q_dup and len(by_label) == 1) or (not q_dup and len(by_label) > 1):
                status, a = "not_evaluable_ambiguous_row", None
            else:
                a = cell.get(cands[0] + (f"{c.month:02d}",))
                if a is None:
                    status = "not_evaluable_ambiguous_row"
                elif a.value is None and c.value is None:
                    status = "both_blank"
                elif (a.value is None) != (c.value is None):
                    status = "value_vs_blank"
                elif abs(a.value - c.value) > Decimal(1).scaleb(
                        -min(decimals(a.value), decimals(c.value))) / 2 + Decimal("1e-9"):
                    status = "differs"
                else:
                    status = "equal"
        out[(c.page, c.table_no, c.row_no, c.column)] = (status, a)
    return out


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
    for key, (status, a) in quarter_vs_annual(p).items():
        if status in ("equal", "both_blank"):
            continue
        page, t, r, col = key
        c = next(x for x in p.cells if (x.page, x.table_no, x.row_no, x.column) == key)
        out.append({"check": "quarter_vs_annual", "status": status, "page": page, "table_no": t, "row_no": r,
                    "column": col, "label": c.label, "annual": a.raw if a else None, "quarter": c.raw,
                    "annual_page": a.page if a else None, "annual_row_no": a.row_no if a else None})
    return out


def _despace(s: str) -> str:
    return re.sub(r"\s+", "", s)


_EN_MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                           "september", "october", "november", "december"], 1)}
_KA_MONTHS = {m: i for i, m in enumerate(["იანვ", "თებერვ", "მარტ", "აპრილ", "მაის", "ივნის", "ივლის", "აგვისტ",
                                           "სექტემბ", "ოქტომბ", "ნოემბ", "დეკემბ"], 1)}


def listing_date(title: str) -> str | None:
    """Full date of a GSE order listing title: "May 22, 2025, ...", "8 January, 2020, ..." or
    "2025 წლის 22 მაისის ბრძანება ..."."""
    t = title.lower()
    m = re.search(r"([a-z]+)\s+(\d{1,2}),?\s+(\d{4})", t) or re.search(r"(\d{1,2})\s+([a-z]+),?\s+(\d{4})", t)
    if m:
        a, b, y = m.groups()
        name, day = (a, b) if a.isalpha() else (b, a)
        if name in _EN_MONTHS:
            return f"{y}-{_EN_MONTHS[name]:02d}-{int(day):02d}"
    m = re.search(r"(\d{4})\s*წლის\s+(\d{1,2})\s+(\S+)", title)
    if m:
        mon = next((i for k, i in _KA_MONTHS.items() if m.group(3).startswith(k)), None)
        if mon:
            return f"{m.group(1)}-{mon:02d}-{int(m.group(2)):02d}"
    return None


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
    if listing_date(listing_title) != edition["order_date"]:
        probs.append(f"order date {edition['order_date']} not equal to the date of listing title {listing_title!r}")
    from ..normalize.forecast import ACTION_RULES
    rule = ACTION_RULES.get(edition.get("order_action"))
    if rule is None or rule != (edition["edition_class"], edition["evidence_phrase"]):
        probs.append(f"order_action {edition.get('order_action')!r} inconsistent with class/phrase")
    other = [ph for a, (cl, ph) in ACTION_RULES.items() if a != edition.get("order_action")]
    if any(_despace(ph) in t for ph in other):
        probs.append("order text also contains the phrase of another order action")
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
