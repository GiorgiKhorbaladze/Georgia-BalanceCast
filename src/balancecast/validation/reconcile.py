"""Reconciliation checks for GSE actual annual balances.

Principles (QA PR #2):
* Checks are evaluated per period (month column or annual/YTD total) and return
  published / computed / difference / tolerance / status for each.
* Which rows an identity requires is EXPLICIT and year-specific (see RULES),
  derived from the observed row inventory of all GSE files 1995-2026. A required
  row that is missing makes the check `not_evaluable` (never a silent pass).
* A blank cell inside a published month is treated as 0 only under the
  documented GSE convention that zero values may be printed blank (systematic
  from 2016, sporadic earlier). Results that rely on it get status
  `ok_blank_convention`, so they can be counted and reviewed separately.
* Failed extraction cells make the check `not_evaluable`.
* Months outside the expected coverage (e.g. December in a January-November
  year-to-date file) are excluded and listed; a value printed there is an error.

Statuses: ok | ok_blank_convention | discrepancy | not_evaluable
Tolerance: sum over all operands of half a unit of each operand's last published decimal.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from ..parsers.numbers import decimals

PASS = {"ok", "ok_blank_convention"}


@dataclass
class Finding:
    check: str
    year: int
    item: str
    column: str
    period_type: str          # month | year | year_to_date
    published: Decimal | None
    computed: Decimal | None
    diff: Decimal | None
    tolerance: Decimal | None
    status: str
    operands: dict = field(default_factory=dict)
    note: str = ""

    def as_dict(self):
        d = {}
        for k, v in self.__dict__.items():
            if isinstance(v, Decimal):
                v = str(v)
            elif isinstance(v, dict):
                v = {kk: (str(vv) if isinstance(vv, Decimal) else vv) for kk, vv in v.items()}
            d[k] = v
        return d


def tolerance(values: list[Decimal]) -> Decimal:
    return sum((Decimal(1).scaleb(-decimals(v)) / 2 for v in values), Decimal(0))


@dataclass(frozen=True)
class Rule:
    name: str
    parent: str
    plus: tuple[tuple[str, int], ...]           # (row, first year required)
    minus: tuple[tuple[str, int], ...] = ()
    first_year: int = 1995

    def required(self, year: int):
        return ([r for r, y in self.plus if year >= y], [r for r, y in self.minus if year >= y])


# Row inventory evidence (docs/DATA_QUALITY.md): Wind rows 2016+, Solar 2025+, Total Losses and
# Self-consumption 2000+, Transmission Losses 2012+. "Including the Deregulated" is a SUBSET of
# "Including Seasonal PPs" (verified Jan 2025 against ESCO), not a sibling.
RULES = [
    Rule("generation_by_technology", "Total Generation",
         (("Thermal Power Plants", 1995), ("Hydro Power Plants", 1995), ("Wind Power Plants", 2016),
          ("Solar Power Plants", 2025))),
    Rule("hydro_groups", "Hydro Power Plants",
         (("Including Regulated PPs", 1995), ("Including Seasonal PPs", 1995))),
    Rule("national_identity", "Net Consumption",
         (("Total Generation", 1995), ("Net Import/Export", 1995)),
         (("Total Losses and Self-consumption", 2000), ("Transmission Losses", 2012))),
]


class _Grid:
    def __init__(self, parsed, expected: list[str]):
        self.year = parsed.year
        self.expected = expected
        self.rows: dict[str, dict] = {}
        for c in parsed.cells:
            self.rows.setdefault(c.qualified, {})[c.column] = c
        self.period_type_total = "year" if len(expected) == 12 else "year_to_date"

    def periods(self):
        return list(self.expected) + ["total"]

    def ptype(self, col):
        return "month" if col != "total" else self.period_type_total


def _operand(cell):
    """Return (value_for_arithmetic, flag) where flag in {'value','blank','failed','missing'}."""
    if cell is None:
        return None, "missing"
    if cell.status == "failed":
        return None, "failed"
    if cell.status == "blank":
        return Decimal(0), "blank"
    return cell.value, "value"


def coverage_errors(parsed, expected: list[str]) -> list[Finding]:
    """Values printed in months outside the expected coverage."""
    out = []
    for c in parsed.cells:
        if c.column != "total" and c.column not in expected and c.status != "blank":
            out.append(Finding("coverage", parsed.year, c.qualified, c.column, "month", c.value, None, None, None,
                               "discrepancy", note="value printed in a month outside expected coverage"))
    return out


def monthly_vs_total(parsed, expected: list[str]) -> list[Finding]:
    g = _Grid(parsed, expected)
    out = []
    for label, cols in g.rows.items():
        tot, tflag = _operand(cols.get("total"))
        ops = {m: _operand(cols.get(m)) for m in expected}
        flags = {f for _, f in ops.values()} | {tflag}
        if "failed" in flags or "missing" in flags:
            out.append(Finding("monthly_sum_vs_total", g.year, label, "total", g.period_type_total, None, None, None,
                               None, "not_evaluable", note=f"operand flags {sorted(flags)}"))
            continue
        if flags == {"blank"}:
            continue  # row entirely blank: nothing published
        s = sum((v for v, _ in ops.values()), Decimal(0))
        present = [v for v, f in ops.values() if f == "value"] + ([tot] if tflag == "value" else [])
        tol = tolerance(present)
        diff = tot - s
        st = "discrepancy" if abs(diff) > tol else ("ok_blank_convention" if "blank" in flags else "ok")
        out.append(Finding("monthly_sum_vs_total", g.year, label, "total", g.period_type_total,
                           cols["total"].value, s, diff, tol, st,
                           {m: f for m, (_, f) in ops.items() if f != "value"}))
    return out


def apply_rule(parsed, rule: Rule, expected: list[str]) -> list[Finding]:
    g = _Grid(parsed, expected)
    plus, minus = rule.required(g.year)
    needed = [rule.parent, *plus, *minus]
    missing = [r for r in needed if r not in g.rows]
    # rows that exist although not yet required must not be ignored silently
    optional_present = [r for r, y in (*rule.plus, *rule.minus) if g.year < y and r in g.rows]
    out = []
    if missing:
        return [Finding(rule.name, g.year, rule.parent, "*", "all", None, None, None, None, "not_evaluable",
                        note=f"required rows missing: {missing}")]
    if optional_present:
        plus = plus + [r for r in optional_present if r in dict(rule.plus)]
        minus = minus + [r for r in optional_present if r in dict(rule.minus)]
    for col in g.periods():
        pv, pf = _operand(g.rows[rule.parent].get(col))
        ops = {r: _operand(g.rows[r].get(col)) for r in [*plus, *minus]}
        flags = {f for _, f in ops.values()} | {pf}
        operands = {r: (str(v) if f == "value" else f) for r, (v, f) in ops.items()}
        operands[rule.parent] = str(pv) if pf == "value" else pf
        if "failed" in flags or "missing" in flags:
            out.append(Finding(rule.name, g.year, rule.parent, col, g.ptype(col), None, None, None, None,
                               "not_evaluable", operands, "failed or missing operand cell"))
            continue
        if flags == {"blank"}:
            continue
        comp = sum((ops[r][0] for r in plus), Decimal(0)) - sum((ops[r][0] for r in minus), Decimal(0))
        tol = tolerance([v for v, f in [*ops.values(), (pv, pf)] if f == "value"])
        diff = pv - comp
        st = "discrepancy" if abs(diff) > tol else ("ok_blank_convention" if "blank" in flags else "ok")
        out.append(Finding(rule.name, g.year, rule.parent, col, g.ptype(col), pv if pf == "value" else None,
                           comp, diff, tol, st, operands))
    return out


# National totals that must be printed (non-blank) in every expected published period, incl. the
# annual/YTD column. A blank here is a data gap, not a zero (QA round 2, P1-1).
CORE_ROWS = ("Total Generation", "Net Consumption")
# Rules that must produce one finding per expected period (expected months + total column).
COVERAGE_RULES = ("generation_by_technology", "national_identity")


def core_presence(parsed, expected: list[str]) -> list[Finding]:
    g = _Grid(parsed, expected)
    out = []
    for row in CORE_ROWS:
        cols = g.rows.get(row)
        for col in g.periods():
            v, f = _operand(cols.get(col) if cols else None)
            if f == "value":
                out.append(Finding("core_presence", g.year, row, col, g.ptype(col), v, None, None, None, "ok"))
            else:
                out.append(Finding("core_presence", g.year, row, col, g.ptype(col), None, None, None, None,
                                   "not_evaluable", note=f"core national total is {f} in an expected published period"))
    return out


def rule_coverage(findings: list[Finding], expected: list[str]) -> dict:
    """Expected vs evaluated periods per coverage rule; a shortfall is itself a failure."""
    n_exp = len(expected) + 1
    res = {}
    for name in COVERAGE_RULES:
        periods = {f.column for f in findings if f.check == name and f.column != "*"}
        res[name] = {"expected_periods": n_exp, "evaluated_periods": len(periods),
                     "status": "ok" if len(periods) == n_exp else "incomplete"}
    return res


def validate(parsed, expected: list[str]) -> list[Finding]:
    out = coverage_errors(parsed, expected) + core_presence(parsed, expected) + monthly_vs_total(parsed, expected)
    for rule in RULES:
        out += apply_rule(parsed, rule, expected)
    for name, cov in rule_coverage(out, expected).items():
        if cov["status"] != "ok":
            out.append(Finding("rule_coverage", parsed.year, name, "*", "all", None, None, None, None, "not_evaluable",
                               cov, "fewer evaluated periods than expected"))
    return out


# Backwards-compatible helper used by tests: components without year rules
def components(parsed, parent: str, children: list[str], expected: list[str] | None = None) -> list[Finding]:
    rule = Rule("component_sum", parent, tuple((c, 0) for c in children))
    return apply_rule(parsed, rule, expected or [f"{m:02d}" for m in range(1, 13)])
