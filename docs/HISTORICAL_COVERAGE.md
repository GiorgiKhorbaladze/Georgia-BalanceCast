# Historical coverage matrix

Verified 2026-12-20. "M" = monthly values published; "A" = annual only; "-" = not found.
GSE actual balances are published as a dataset from Phase 1B(a) (`data/published/gse_actual_balance/`) and GSE
forecast balances 2019-2026 from Phase 1B(b) (`data/published/gse_forecast_balance/`, submitted for QA); the other
sources in this table are not yet loaded (1B(c)). The table records availability and extraction feasibility.

| Year | GSE actual (p.125) | GSE forecast (p.66) | Forecast order | GSE key figures (p.126) | GSE grid losses (p.67) | ESCO balance |
|---|---|---|---|---|---|---|
| 1995-2005 | M, parsed & reconciled | - | - | - | - | - |
| 2006-2009 | M, parsed & reconciled | - | - | - | - | M (legacy font, not parsed) |
| 2010-2011 | M, parsed & reconciled | - | - | A | A | M (legacy font, not parsed) |
| 2012-2018 | M, parsed & reconciled (+transmission losses row) | - | - | A | A | M (legacy font, not parsed; 2018 unlinked, in manifest) |
| 2019 | M, parsed & reconciled | M, 1 edition (revised per order) | amendment 2020-01-08 | A | A | M (Unicode, sampled) |
| 2020-2022 | M, parsed & reconciled | M, 1 edition (revised per order) | amendments 2020-09-30, 2021-12-08, 2022-09-22 | A | A | M (Unicode, sampled) |
| 2023 | M, parsed & reconciled | M, 1 edition (revised per order) | amendment 2023-08-18 | A | A | M |
| 2024 | M, parsed & reconciled | M, 1 edition (revised per order) | amendment 2024-06-05 | A | A | M |
| 2025 | M, parsed & reconciled | M, 1 edition (revised per order) | amendment 2025-05-22 | A | A | M |
| 2026 | M **Jan-Nov**, parsed & reconciled | M, 1 edition (original per order) | approval 2026-01-08 | A (to Nov) | A (to Nov) | M (to Nov per file; verify) |

**Latest available actual month (GSE): November 2026** (file `2026_11_Eng.pdf`, retrieved 2026-12-20).

## Known gaps
* No GSE actual balances before 1995 were found.
* No forecast balances before 2019 found on GSE; original (pre-amendment) forecast editions are not available for 2019-2025 (Matsne excluded by owner decision D-005).
* GSE HTML tables (key figures, losses) are recorded as available, but not yet hashed/parsed.
* Actual balances do not contain consumer categories; GSE monthly categories are unavailable for any year.
* Exchange by individual interconnection line is not published in balances (only by country).
* Distribution losses are not in GSE actual balances (present in ESCO).
* Publication dates of GSE files are not exposed by the API; they are unknown unless captured by monitoring.

## Methodology / structure changes detected in GSE actual balances
| From | Change |
|---|---|
| 2000 | "Total Losses and Self-consumption" row added; for 1995-1999 the source identity is Net Consumption = Total Generation + Net Import/Export |
| 2012 | "Transmission Losses" row added |
| 2016 | wind generation rows added |
| 2025 | solar generation rows added |
| 2016 | zero values printed as blank cells |
| 2017 | transit rows added (by route); transit is outside "Net Import/Export" |
| 2015, 2020+ | decimal comma instead of dot |
| various | plant renaming / new plants (e.g. Tbilteci, Rustavi TPP early; Gpower, Gardabani TP-2, wind and solar later); see `data/registry/gse_actual_label_observed.csv` |

## Georgian/English label differences (1B(a), from the paired editions)
The English label of a row can stay the same while the Georgian label changes. These are recorded, not interpreted:
* "Wind Power Plants" 2016-2025: Georgian label names one plant (ქართლის ქარის ელ.სადგური); 2026: სულ ქარის სადგურები. 2016-2025 is `unresolved` in the registry.
* "Net Consumption" 1995-1999: საქართველოს მოხმარება (the same Georgian label is used for "Total Consumption" 2008-2017); 2001-2011 მარგი მოხმარება; 2012+ მომხმარებლებზე მიწოდება. 1995-1999 is `unresolved`.
* "Gardabani Energy Blocks #IX-X" / "Gardabani Energy Block #IX": Georgian labels name the operator (თბილსრესი (300), ეი ი ეს ენერგეტიკა (300), მტკვარი ენერგეტიკა/ენერჯი). The two English rows are kept as separate entities.
* "Gpower": აირტურბინა 2006-2010, ჯიფაუერი 2011+.
* 2022: two rows labelled "From Armenia to Turkey" (second stored as `[2]`, `unresolved`).
* "Gardabani TP (Testing)" 2015 is not linked to "Gardabani TP" 2016+.

## Inconsistencies inside the GSE forecast files (1B(b); recorded, not corrected)
* Title year differs from the year the page states elsewhere (`page_year_inconsistent`): 2022 p.20, 2023 p.16,
  2025 p.13 (consumption table header), 2026 p.14.
* Numbers printed outside any table: 2026 p.10 (`5,00`), 2022 p.18 (three numbers); see D-022.
* 2020: page 5 is blank apart from its footer.
* Month sums vs printed totals differ in 4 rows (e.g. 2026 p.2 ჭიორაჰესი: 44.05 vs 26,9); quarterly vs annual
  energy differs in 16 cells (e.g. 2023 June: the Tbilisi company and EP Georgia rows are swapped on the quarterly
  page) and is blank on one side in 5; see `source_consistency_findings.csv`.

## Legacy snapshots
Older intra-year GSE files (e.g. `2025_Eng_NOV.pdf`, `2019_Eng_21.10.19.pdf`) now return the site's HTML fallback page and are not retrievable; see `docs/evidence/LEGACY_SNAPSHOTS.md`.
