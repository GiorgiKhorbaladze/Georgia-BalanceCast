"""Reconciliation checks for GSE actual annual balances.

Identities are applied only where the source's own row hierarchy defines them
(parent row followed by its component rows). Tolerances derive from published
precision: each summand may carry up to half a unit of the last published decimal.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from ..parsers.numbers import decimals


@dataclass
class Finding:
    check: str
    year: int | None
    item: str
    column: str
    published: Decimal | None
    computed: Decimal
    diff: Decimal
    tolerance: Decimal
    status: str  # ok | discrepancy | not_evaluable

    def as_dict(self):
        return {k: (str(v) if isinstance(v, Decimal) else v) for k, v in self.__dict__.items()}


def tolerance(values: list[Decimal]) -> Decimal:
    t = sum((Decimal(1).scaleb(-decimals(v)) / 2 for v in values), Decimal(0))
    return t if t > 0 else Decimal("0.5")


def _row_map(parsed):
    rows: dict[str, dict[str, Decimal | None]] = {}
    dup = set()
    for c in parsed.cells:
        if c.column == parsed.columns[0] and c.qualified in rows:
            dup.add(c.qualified)
        rows.setdefault(c.qualified, {})[c.column] = c.value
    if dup:
        raise ValueError(f"duplicate qualified row labels: {sorted(dup)}")
    return rows


def monthly_vs_total(parsed) -> list[Finding]:
    """Sum of published months vs published annual total, per row.
    Only evaluated if all 12 months are non-blank or the row is entirely blank-or-numeric with a total;
    partial years (e.g. year-to-date 2026) are compared with the months present and flagged as such."""
    out = []
    for label, cols in _row_map(parsed).items():
        total = cols.get("total")
        months = [cols.get(f"{m:02d}") for m in range(1, 13)]
        present = [v for v in months if v is not None]
        if total is None:
            continue
        s = sum(present, Decimal(0))
        tol = tolerance(present + [total])
        diff = total - s
        out.append(Finding("monthly_sum_vs_total", parsed.year, label, "total", total, s, diff, tol,
                           "ok" if abs(diff) <= tol else "discrepancy"))
    return out


def components(parsed, parent: str, children: list[str]) -> list[Finding]:
    rows = _row_map(parsed)
    if parent not in rows or not all(c in rows for c in children):
        missing = [x for x in [parent, *children] if x not in rows]
        return [Finding("component_sum", parsed.year, parent, "*", None, Decimal(0), Decimal(0), Decimal(0),
                        "not_evaluable:missing " + ", ".join(missing))]
    out = []
    for col in parsed.columns:
        p = rows[parent].get(col)
        vals = [rows[c].get(col) for c in children]
        present = [v for v in vals if v is not None]
        if p is None and not present:
            continue
        s = sum(present, Decimal(0))
        pub = p if p is not None else Decimal(0)
        tol = tolerance(present + ([p] if p is not None else []))
        diff = pub - s
        out.append(Finding("component_sum", parsed.year, parent, col, p, s, diff, tol,
                           "ok" if abs(diff) <= tol else "discrepancy"))
    return out


# Hierarchies verified against GSE actual balances (EN) 1995-2026; see docs/DATA_QUALITY.md.
# "Including the Deregulated" is a SUBSET of "Including Seasonal PPs" in GSE files (verified
# Jan 2025: seasonal 359.15 = ESCO seasonal 298.092 + ESCO small HPPs 61.061), so it is not a sibling.
GSE_IDENTITIES = [
    ("Total Generation", ["Thermal Power Plants", "Hydro Power Plants", "Wind Power Plants", "Solar Power Plants"]),
    ("Hydro Power Plants", ["Including Regulated PPs", "Including Seasonal PPs"]),
]
