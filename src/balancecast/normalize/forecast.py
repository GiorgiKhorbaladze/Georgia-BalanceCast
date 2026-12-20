"""Normalization of GSE official forecast balances (Phase 1B(b)).

One record per parsed cell of one edition. Energy cells (მლნკვტსთ = GWh) get `value_mwh`
= printed value x 1000; capacity cells (მგვტ = MW) get `value_mw` as printed. A row whose
label states an average (e.g. "საშუალო დღე-ღამური მოხმარება", average daily consumption)
is not a monthly energy total: it keeps its printed value but no canonical value
(flag `unit_differs_from_column`). Blank stays blank. Edition metadata comes from the
reviewed edition registry; nothing is inferred beyond it.
"""
from __future__ import annotations

import csv
import re
import hashlib
from decimal import Decimal

from balancecast.parsers.gse_forecast import ParsedForecast
from balancecast.parsers.numbers import decimals

GWH_TO_MWH = Decimal(1000)
AVERAGE_MARKERS = ("საშუალო",)


# The only order actions seen so far, each bound to its edition class and the phrase of the order text
# that evidences it. Anything else needs a reviewed extension of this table.
ACTION_RULES = {
    "replace_annex": ("revised", "ჩამოყალიბდეს ახალი თანდართული რედაქციით"),
    "add_annex": ("original", "დაემატოს დანართი"),
}


def load_editions(path) -> dict[int, dict]:
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out = {}
    for r in rows:
        if None in r or None in r.values():
            raise ValueError(f"malformed edition row (column count): {r}")
        y = int(r["reference_year"])
        if y in out:
            raise ValueError(f"duplicate edition row for {y}")
        if r["edition_class"] not in {"original", "revised", "unknown"}:
            raise ValueError(f"bad edition_class {r['edition_class']!r}")
        if r["prospective_scoring_eligible"] not in {"true", "false"}:
            raise ValueError("prospective_scoring_eligible must be true/false")
        rule = ACTION_RULES.get(r["order_action"])
        if rule is None:
            raise ValueError(f"{y}: unknown order_action {r['order_action']!r}")
        if (r["edition_class"], r["evidence_phrase"]) != rule:
            raise ValueError(f"{y}: order_action {r['order_action']} requires class {rule[0]!r} and phrase {rule[1]!r}")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["order_date"]):
            raise ValueError(f"{y}: order_date must be YYYY-MM-DD")
        if r["prospective_scoring_eligible"] == "true" and not (
                r["edition_class"] == "original" and r["order_date"] < f"{y}-01-01"):
            # necessary, not sufficient: an as-issued, time-stamped edition is also required (D-021)
            raise ValueError(f"{y}: only an original edition approved before the period start can be eligible")
        r["balance_file_id"], r["order_file_id"] = int(r["balance_file_id"]), int(r["order_file_id"])
        out[y] = r
    return out


def record_id(doc_id: str, sha256: str, page: int, table_no: int, row_no: int, column: str) -> str:
    key = "|".join(["gse", "forecast", doc_id, sha256, str(page), str(table_no), str(row_no), column])
    return hashlib.sha256(key.encode()).hexdigest()[:32]


def observations(p: ParsedForecast, doc: dict, edition: dict, findings_by_cell: dict | None = None) -> list[dict]:
    """doc: file_id, url, sha256, source_version, retrieved_at, ka_identical (bool)."""
    findings_by_cell = findings_by_cell or {}
    pages = {pg.page: pg for pg in p.pages}
    doc_id = f"{doc['file_id']}"
    out = []
    for c in p.cells:
        pg = pages[c.page]
        flags = list(findings_by_cell.get((c.page, c.table_no, c.row_no, c.column), []))
        avg = any(m in c.label for m in AVERAGE_MARKERS)
        value_mwh = value_mw = None
        if c.value is not None and not avg:
            if c.measure == "energy":
                value_mwh = c.value * GWH_TO_MWH
            else:
                value_mw = c.value
        if avg:
            flags.append("unit_differs_from_column")
        if pg.period != "year" and c.measure == "energy":
            # quarterly pages restate monthly energy of the annual page: never add the two representations.
            # Whether this cell equals its annual counterpart is a separate flag (quarter_vs_annual:*)
            flags.append("quarterly_energy_not_additive")
        out.append({
            "record_id": record_id(doc_id, doc["sha256"], c.page, c.table_no, c.row_no, c.column),
            "source_id": "gse",
            "dataset": "forecast_balance",
            "source_document_id": doc_id,
            "source_url": doc["url"],
            "source_document_sha256": doc["sha256"],
            "source_version": doc["source_version"],
            "retrieved_at": doc["retrieved_at"],
            "publication_date": None,
            "reference_year": p.year,
            "forecast_edition_id": f"{p.year}:order-{edition['order_no']}",
            "edition_class": edition["edition_class"],
            "approval_order_no": edition["order_no"],
            "approval_date": edition["order_date"],
            "prospective_scoring_eligible": edition["prospective_scoring_eligible"],
            "page": c.page,
            "page_kind": pg.page_kind,
            "page_period": pg.period,
            "table_no": c.table_no,
            "section_id": c.section or None,
            "original_row_no": c.row_no,
            "printed_row_no": c.printed_no,
            "original_label": c.label,
            "column": c.column,
            "reference_month": c.month,
            "period_type": "year" if c.column == "total" else "month",
            "measure": c.measure,
            "source_x": c.x,
            "source_top": c.top,
            "original_value_text": c.raw,
            "original_unit": c.unit,
            "value_mwh": value_mwh,
            "value_mw": value_mw,
            "cell_status": c.status,
            "published_decimals": decimals(c.value) if c.value is not None else None,
            "quality_flags": ";".join(flags),
            "parser_version": p.parser_version,
        })
    ids = [r["record_id"] for r in out]
    if len(ids) != len(set(ids)):
        raise ValueError("record_id collision")
    return out
