"""Normalization of GSE actual annual balances (Phase 1B(a)).

* `pair_editions` aligns the English and Georgian editions of one year by printed
  row order and verifies that every cell agrees within the published precision.
  Differences are reported, never reconciled: the English edition is the primary
  record, the Georgian edition supplies the Georgian label and an independent
  second reading of every value.
* `observations` turns a parsed English edition into long records in MWh while
  keeping the original token, unit and cell status. Blank stays blank (value null).
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from decimal import Decimal

from balancecast.parsers.gse_actual import ParsedBalance
from balancecast.parsers.georgian import has_unicode_georgian
from balancecast.parsers.numbers import decimals

GWH_TO_MWH = Decimal(1000)
UNIT_GWH = {"mln.kwh", "mlnkvtst", "mln.kvtst", "მლნკვტსთ", "მლნ.კვტ.სთ"}


@dataclass
class Pairing:
    year: int
    status: str                       # paired | no_georgian_edition | structure_mismatch
    ka_label: dict[int, str] = field(default_factory=dict)        # row_no -> Georgian label
    ka_cell: dict[tuple[int, str], object] = field(default_factory=dict)
    findings: list[dict] = field(default_factory=list)

    def counts(self) -> dict:
        out: dict[str, int] = {}
        for f in self.findings:
            out[f["code"]] = out.get(f["code"], 0) + 1
        return out


def _tol(a: Decimal, b: Decimal) -> Decimal:
    """Half a unit of the coarser published precision (plus rounding slack)."""
    d = min(decimals(a), decimals(b))
    return Decimal(1).scaleb(-d) / 2 + Decimal("1e-9")


def pair_editions(en: ParsedBalance, ka: ParsedBalance | None, ka_is_byte_identical: bool = False) -> Pairing:
    p = Pairing(en.year, "paired")
    if ka is None or ka_is_byte_identical:
        p.status = "no_georgian_edition"
        p.findings.append({"code": "no_georgian_edition", "severity": "info",
                           "detail": "Georgian file is byte-identical to English" if ka_is_byte_identical
                           else "no Georgian file"})
        return p
    en_rows = {c.row_no: c for c in en.cells}
    ka_rows = {c.row_no: c for c in ka.cells}
    if ka.year != en.year or set(en_rows) != set(ka_rows) or en.columns != ka.columns:
        p.status = "structure_mismatch"
        p.findings.append({"code": "structure_mismatch", "severity": "error",
                           "detail": f"rows en={len(en_rows)} ka={len(ka_rows)}, years {en.year}/{ka.year}"})
        return p
    for r, c in ka_rows.items():
        p.ka_label[r] = c.label
        if not has_unicode_georgian(c.label):
            p.findings.append({"code": "ka_label_not_georgian", "severity": "warning", "row_no": r,
                               "label": c.label})
    kac = {(c.row_no, c.column): c for c in ka.cells}
    p.ka_cell = kac
    for c in en.cells:
        k = kac[(c.row_no, c.column)]
        base = {"row_no": c.row_no, "column": c.column, "label": c.qualified,
                "en_raw": c.raw, "ka_raw": k.raw}
        if c.status == "failed" or k.status == "failed":
            p.findings.append({"code": "failed_cell", "severity": "error", **base})
        elif c.status != k.status:
            # one edition prints an explicit zero where the other leaves the cell empty
            other = c.value if c.status == "value" else k.value
            code = "zero_vs_blank" if other == 0 else "value_vs_blank"
            p.findings.append({"code": code, "severity": "info" if code == "zero_vs_blank" else "error", **base})
        elif c.status == "value":
            diff = abs(c.value - k.value)
            if diff > _tol(c.value, k.value):
                p.findings.append({"code": "value_mismatch", "severity": "error", "diff": str(diff), **base})
            elif diff:
                p.findings.append({"code": "precision_difference", "severity": "info", "diff": str(diff), **base})
    return p


def load_label_map(path) -> list[dict]:
    import csv
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["year_from"], r["year_to"] = int(r["year_from"]), int(r["year_to"])
        if r["status"] not in {"mapped", "unresolved"}:
            raise ValueError(f"bad status {r['status']!r}")
        if r["status"] == "mapped" and not r["indicator_id"]:
            raise ValueError(f"mapped row without indicator: {r['qualified_label']}")
    seen: dict[str, list] = {}
    for r in rows:
        for o in seen.get(r["qualified_label"], []):
            if r["year_from"] <= o["year_to"] and o["year_from"] <= r["year_to"]:
                raise ValueError(f"overlapping mapping for {r['qualified_label']!r}")
        seen.setdefault(r["qualified_label"], []).append(r)
    return rows


def lookup(label_map: list[dict], label: str, year: int) -> dict | None:
    for r in label_map:
        if r["qualified_label"] == label and r["year_from"] <= year <= r["year_to"]:
            return r
    return None


def record_id(source_document_id: str, sha256: str, page: int, section: str, row_no: int, column: str) -> str:
    key = "|".join(["gse", source_document_id, sha256, str(page), section, str(row_no), column])
    return hashlib.sha256(key.encode()).hexdigest()[:32]


def observations(en: ParsedBalance, doc: dict, pairing: Pairing, label_map: list[dict],
                 covered_months: list[str]) -> list[dict]:
    """doc: file_id, url, sha256, source_version, retrieved_at, file_name."""
    if en.unit.lower().replace(" ", "").strip("()") not in UNIT_GWH:
        raise ValueError(f"unknown unit {en.unit!r}")
    doc_id = f"{doc['file_id']}:en"
    rows = []
    by_cell: dict[tuple, list] = {}
    for f in pairing.findings:
        if "row_no" in f and "column" in f:
            by_cell.setdefault((f["row_no"], f["column"]), []).append(f)
    for c in en.cells:
        flags = []
        reg = lookup(label_map, c.qualified, en.year)
        if reg is None:
            flags.append("unmapped_label")
        elif reg["status"] != "mapped":
            flags.append(f"mapping:{reg['status']}")
        if c.column != "total" and c.column not in covered_months:
            flags.append("month_not_covered_by_edition")
        if c.column == "total" and len(covered_months) < 12:
            flags.append("year_to_date_total")
        kc = pairing.ka_cell.get((c.row_no, c.column))
        flags += [f"ka_pairing:{f['code']}" for f in by_cell.get((c.row_no, c.column), [])]
        if pairing.status == "no_georgian_edition":
            flags.append("no_georgian_edition")
        value_mwh = c.value * GWH_TO_MWH if c.value is not None else None
        rows.append({
            "record_id": record_id(doc_id, doc["sha256"], en.page, "main", c.row_no, c.column),
            "source_id": "gse",
            "dataset": "actual_balance",
            "source_document_id": doc_id,
            "source_url": doc["url"],
            "source_document_sha256": doc["sha256"],
            "source_version": doc["source_version"],
            "retrieved_at": doc["retrieved_at"],
            "publication_date": None,
            "reference_year": en.year,
            "reference_month": None if c.column == "total" else int(c.column),
            "period_type": "month" if c.column != "total" else ("year" if len(covered_months) == 12 else "year_to_date"),
            "page": en.page,
            "section_id": "main",
            "original_row_no": c.row_no,
            "source_x": c.x,
            "source_top": c.top,
            "original_label": c.label,
            "qualified_label": c.qualified,
            "original_label_ka": pairing.ka_label.get(c.row_no),
            "indicator_id": reg["indicator_id"] if reg and reg["status"] == "mapped" else None,
            "entity_id": reg["entity_id"] if reg and reg["status"] == "mapped" else None,
            "original_value_text": c.raw,
            "original_value_text_ka": kc.raw if kc is not None else None,
            "original_unit": en.unit,
            "value_mwh": value_mwh,
            "cell_status": c.status,
            "published_decimals": decimals(c.value) if c.value is not None else None,
            "quality_flags": ";".join(flags),
            "parser_version": en.parser_version,
        })
    ids = [r["record_id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("record_id collision")
    return rows
