"""Read-only access to the accepted GSE actual balance dataset for the dashboard.

Rules (Issue #3, D-008, D-011, D-015, D-016):
* values come only from `value_mwh` of accepted records; GWh = MWh / 1000 for display;
* blank or unpublished cells stay missing (NaN), never zero; nothing is interpolated;
* unresolved labels (no indicator id) are never assigned to an indicator;
* annual totals (`year`), year-to-date totals (`year_to_date`) and monthly values are kept apart;
  a partial year is never compared with a full year;
* parent totals are never added to their own components.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
DATASET = ROOT / "data" / "published" / "gse_actual_balance"

# Mutually exclusive generation components shown in the mix (mapped indicators only).
MIX = ["gen.thermal.total", "gen.hydro.total", "gen.wind.total", "gen.solar.total"]
COUNTRIES = ["ru", "az", "am", "tr"]


def load_observations(path: Path | None = None) -> pd.DataFrame:
    p = path or DATASET / "observations.csv"
    d = pd.read_csv(p, dtype=str, keep_default_na=False)
    d["reference_year"] = d["reference_year"].astype(int)
    d["reference_month"] = pd.to_numeric(d["reference_month"].replace("", None), errors="coerce").astype("Int64")
    d["value_mwh"] = pd.to_numeric(d["value_mwh"].replace("", None), errors="coerce")
    for c in ("indicator_id", "entity_id"):
        d[c] = d[c].replace("", None)
    return d


def load_coverage(path: Path | None = None) -> dict:
    return json.loads((path or DATASET / "coverage.json").read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Snapshot:
    latest_year: int
    latest_month: int
    first_year: int
    retrieved_at: str
    parser_version: str
    records: int


def snapshot(d: pd.DataFrame) -> Snapshot:
    g = d[(d.indicator_id == "gen.total") & (d.period_type == "month") & d.value_mwh.notna()]
    last = g.sort_values(["reference_year", "reference_month"]).iloc[-1]
    return Snapshot(int(last.reference_year), int(last.reference_month), int(d.reference_year.min()),
                    max(d.retrieved_at)[:10], sorted(set(d.parser_version))[-1], len(d))


def monthly(d: pd.DataFrame, indicator: str) -> pd.DataFrame:
    """Monthly values of one indicator: columns year, month, mwh (NaN = blank/unpublished)."""
    m = d[(d.indicator_id == indicator) & (d.period_type == "month") & d.entity_id.isna()]
    if m.duplicated(["reference_year", "reference_month"]).any():
        raise ValueError(f"{indicator}: more than one monthly record per period")
    return (m.rename(columns={"reference_year": "year", "reference_month": "month", "value_mwh": "mwh"})
            [["year", "month", "mwh", "record_id"]].sort_values(["year", "month"]).reset_index(drop=True))


def annual(d: pd.DataFrame, indicator: str) -> pd.DataFrame:
    """Published annual (or year-to-date) totals: columns year, mwh, period_type."""
    a = d[(d.indicator_id == indicator) & d.period_type.isin(["year", "year_to_date"]) & d.entity_id.isna()]
    if a.duplicated(["reference_year"]).any():
        raise ValueError(f"{indicator}: more than one annual record per year")
    return (a.rename(columns={"reference_year": "year", "value_mwh": "mwh"})
            [["year", "mwh", "period_type", "record_id"]].sort_values("year").reset_index(drop=True))


def full_years(d: pd.DataFrame, indicator: str) -> pd.DataFrame:
    """Annual totals of complete years only (year-to-date editions excluded)."""
    a = annual(d, indicator)
    return a[a.period_type == "year"].reset_index(drop=True)


def same_period_sum(d: pd.DataFrame, indicator: str, year: int, months: int) -> float | None:
    """Sum of published monthly values Jan..months of a year; None if any month is missing."""
    m = monthly(d, indicator)
    m = m[(m.year == year) & (m.month <= months)]
    if len(m) != months or m.mwh.isna().any():
        return None
    return float(m.mwh.sum())


def mix(d: pd.DataFrame) -> pd.DataFrame:
    """Annual generation by mapped component plus the residual of the published total.

    residual = gen.total - sum(mapped components shown); it contains generation the label registry does not
    map separately (e.g. the 2016-2025 wind row, unresolved in D-015). Missing components are not zero:
    a component that is not published for a year is simply absent from that year."""
    tot = annual(d, "gen.total").set_index("year")
    out = pd.DataFrame(index=tot.index)
    out["gen.total"] = tot.mwh
    out["period_type"] = tot.period_type
    for k in MIX:
        a = annual(d, k).set_index("year").mwh
        out[k] = a.reindex(out.index)
    out["gen.residual"] = out["gen.total"] - out[MIX].sum(axis=1, min_count=1)
    return out.reset_index()


def top_plants(d: pd.DataFrame, year: int, n: int = 15) -> pd.DataFrame:
    """Largest individual plants by published annual (or year-to-date) generation."""
    a = d[(d.indicator_id == "gen.unit") & (d.reference_year == year)
          & d.period_type.isin(["year", "year_to_date"]) & d.value_mwh.notna()]
    return (a[["entity_id", "original_label", "original_label_ka", "value_mwh", "period_type", "record_id"]]
            .sort_values("value_mwh", ascending=False).head(n).reset_index(drop=True))


def exchange(d: pd.DataFrame) -> pd.DataFrame:
    """Annual import/export by country (published magnitudes; NaN stays NaN) and the published net total."""
    rows = []
    for c in COUNTRIES:
        for flow in ("import", "export"):
            a = annual(d, f"exch.{c}.{flow}")
            rows.append(a.assign(country=c, flow=flow))
    x = pd.concat(rows, ignore_index=True)
    return x


def monthly_matrix(d: pd.DataFrame, indicator: str) -> pd.DataFrame:
    """year x month table of monthly values (NaN = blank/unpublished), for heatmaps."""
    m = monthly(d, indicator)
    return m.pivot(index="year", columns="month", values="mwh").reindex(columns=range(1, 13))
