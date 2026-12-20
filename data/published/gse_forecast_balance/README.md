# GSE forecast electricity (capacity) balances of Georgia, 2019 - 2026

Source: JSC Georgian State Electrosystem (GSE), forecast electricity (capacity) balances, public files listed at
https://www.gse.com.ge (API menu id 66), each next to a paired order of the Minister of Economy and Sustainable
Development. Extracted by Georgia BalanceCast, an independent project; **not an official GSE publication**.
Original PDFs are not redistributed (D-004). Every record carries the source URL, SHA-256 and source version.
Built by `scripts/build_gse_forecast.py`. This dataset is kept separate from the accepted actual dataset
(`../gse_actual_balance/`), which this build reads but never changes.

## Editions
GSE publishes one forecast file per year (Georgian only; the KA and EN entries are the same file). The edition
class comes from the text of the paired order (`data/registry/gse_forecast_editions.csv`, D-020):

| Year | Order | Order action | edition_class | prospective_scoring_eligible |
|---|---|---|---|---|
| 2019 | 1-1/8 of 2020-01-08 | annex replaced ("ჩამოყალიბდეს ახალი თანდართული რედაქციით"); approved after the year ended | revised | false |
| 2020 | 1-1/407 of 2020-09-30 | annex replaced | revised | false |
| 2021 | 1-1/530 of 2021-12-08 | annex replaced | revised | false |
| 2022 | 1-1/405 of 2022-09-22 | annex replaced | revised | false |
| 2023 | 1-1/329 of 2023-08-18 | annex replaced | revised | false |
| 2024 | 1-1/204 of 2024-06-05 | annex replaced | revised | false |
| 2025 | 1-1/189 of 2025-05-22 | annex replaced | revised | false |
| 2026 | 1-1/1 of 2026-01-08 | annex added ("დაემატოს დანართი"): first approval | original | false (approved after 1 January; ex-ante status needs an owner decision) |

The class is inferred from the paired order. GSE does not state that the posted file is the order's annex.
The original editions of 2019-2025 are not available from GSE (Matsne excluded, D-005).

## Files
* `observations_{year}.csv` - one row per table cell of the edition (all 20 pages: balance, plant
  participation, small HPPs, companies and direct consumers; the year and each quarter). Schema:
  `docs/DATA_DICTIONARY.md`.
  Energy cells: printed მლნკვტსთ (GWh) → `value_mwh` = value × 1000. Capacity cells (quarterly min/max): printed
  მგვტ → `value_mw` as printed. Blank cells have `cell_status=blank` and empty values; they are not zero.
  The row "საშუალო დღე-ღამური მოხმარება" (average daily) is kept as printed with no canonical value
  (`unit_differs_from_column`). Quarterly energy cells repeat the annual page and are flagged
  `duplicate_of_annual_page_energy`; do not add them to the annual values.
* `source_consistency_findings.csv` - inconsistencies found inside the official files (month sum vs printed
  total; quarterly vs annual page). Published as found; no value is corrected.
* `forecast_vs_actual.csv` - descriptive like-for-like comparison of three supply rows of the annual balance
  page (total generation, thermal, hydro) with the accepted GSE actual dataset, by month and year, in MWh.
  `forecast_minus_actual_mwh` is filled only where `comparison_basis=same_period`. It is **not** a forecast
  accuracy score: no edition is eligible for prospective scoring (D-005, D-021).
* `coverage.json` - per-year file and order hashes, edition, cell counts and printed row labels; the baseline for
  the coverage gate.

Publication dates are not exposed by GSE and are left empty. No licence is stated or inferred.
