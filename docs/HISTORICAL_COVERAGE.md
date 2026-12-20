# Historical coverage matrix

Verified 2026-12-20. "M" = monthly values published; "A" = annual only; "-" = not found.
Values in this repository are not yet loaded into a dataset (Phase 1B); this table records availability
and extraction feasibility proven in Phase 1A.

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
| various | plant renaming / new plants (e.g. Tbilteci, Rustavi TPP early; Gpower, Gardabani TP-2, wind and solar later) - alias registry in Phase 1B |
