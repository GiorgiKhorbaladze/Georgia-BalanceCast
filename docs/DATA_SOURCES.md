# Data sources

Status as verified on **2026-12-20** by automated retrieval from this repository's audit script
(`scripts/phase1a_audit.py`). Document hashes are recorded in `data/manifests/source_documents.json`.

## 1. GSE - JSC Georgian State Electrosystem (primary source)

`www.gse.com.ge` redirects to `gse.com.ge`, a single-page application. All content is served by the
public JSON API `https://admin.gse.com.ge/api/{ka|en}/menu` and `/api/{lang}/menu/{slug}`. Discovery uses
stable numeric menu ids (embedded in slugs), not hardcoded file URLs. File URLs are opaque ULIDs
(e.g. `.../content_files/01KN70H1N74XSYEQ9FHXE7B59F.pdf`) and differ between KA and EN editions; the
GSE `file_id` is shared between both editions and is used as the document identifier.

| Menu id | Page (EN title) | Content | Verified coverage | Format |
|---|---|---|---|---|
| 125 | Actual Balance | One annual file per year, monthly columns + annual total | **1995-2026** (2026 = January-November) | Text PDF exported from Excel, 1 page |
| 66 | Annual Balance (forecast) | Ministerially approved forecast balance + the ministerial order | **2019-2026** | Text PDF from Excel, 20-21 pages; orders: 1-2 page PDFs |
| 126 | Key Figures 2010-2026 | Dispatched/transmitted/transit/export/import, annual | 2010-2026 (2026 to November) | HTML table in page body |
| 67 | Grid Losses | Grid injection/withdrawal/losses, annual | 2010-2026 (2026 to November) | HTML table in page body |
| 124 | Seasonal Adequacy Assessment | Seasonal adequacy report | current season only | PDF (not yet parsed) |
| 224 | Data from the Power System | Installed capacity by type, interconnectors | snapshot, undated | HTML text |

`candidate.gse.com.ge`: TLS certificate chain does not validate from this environment
(`unable to get local issuer certificate`). It was **not** accessed; TLS verification was not disabled.
Status: unresolved (see DECISIONS D-006).

Older `www.gse.com.ge/communication/...` links (publications, annual reports, TYNDP, generation adequacy)
appear in the Publications page body; they were not audited in Phase 1A.

### 1.1 GSE actual balances (page 125) - observed structure
* Unit printed as `(Mln.kWh)` = GWh in all 32 files.
* Decimal separator: dot in 1995-2014, 2016-2019; comma in 2015 and 2020-2026; space thousands separator in later years.
* Row set grows from 41 (1995) to 67 (2026) rows: plant-level thermal, wind, solar and hydro generation,
  hydro groups (Regulated / Seasonal / of which Deregulated), net import/export by neighbouring country with
  import and export sub-rows, transit by route (from 2017), losses and self-consumption, transmission
  losses (from 2012), net and total consumption.
* **Blank vs zero:** 1995-2015 files print explicit `0`; from 2016 most zero values are printed as **blank cells**.
  Blanks are stored as blank, never as zero.
* KA and EN editions are different files (different hashes) with the same layout; KA editions mix Unicode
  Georgian with legacy AcadNusx-encoded text (e.g. `saqarTvelos eleqtroenergiis balansi`).
* **No consumer-category breakdown** (distribution companies, direct consumers, Abkhazia) in actual balances.
  This is only available in the forecast balances and in ESCO balances.
* The current year file is replaced as months are added (2026 file is titled `2026_11_*.pdf`).
  Revision history of earlier versions is not published; it can only be captured going forward by hashing.

### 1.2 GSE forecast balances (page 66)
* Title: "ელექტროენერგიის (სიმძლავრის) საპროგნოზო ბალანსი" - monthly, ~20 pages: supply/consumption summary,
  plant-level generation including small HPPs, consumption by supplier/distribution company, Abkhazia,
  direct consumers, exports, transmission cost, and capacity (power) balance sections (not yet audited page by page).
* KA and EN entries point to **byte-identical** files (Georgian only).
* Each forecast is paired with a ministerial order of the Minister of Economy and Sustainable Development:

| Balance year | Order shown by GSE | Nature of order (from order text) |
|---|---|---|
| 2019 | 2020-01-08 № 1-1/8 | **Amendment** - new edition of the 2019 balance approved by order 1-1/547 (2018-12-05) |
| 2020 | 2020-09-30 № 1-1-407 | to be read (Phase 1B) |
| 2021 | 2021-12-08 № 1-1/530 | to be read (Phase 1B) |
| 2022 | 2022-09-22 № 1-1/405 | to be read (Phase 1B) |
| 2023 | 2023-08-18 № 1-1/329 | **Amendment** - new edition of the 2023 balance (Article 13 of order 1-1/601) |
| 2024 | 2024-06-05 № 1-1/204 | to be read (Phase 1B) |
| 2025 | 2025-05-22 № 1-1/189 | **Amendment** - new edition of the 2025 balance (Article 15 of order 1-1/601) |
| 2026 | 2026-01-08 № 1-1/1 | **Original approval** - adds Article 16 approving the 2026 balance |

**Consequence:** GSE publishes one forecast file per year; for at least 2019, 2023 and 2025 this is most likely
the *revised* edition, not the original approved forecast. Original approvals (order 1-1/601 of 2019-12-23
and its amendments; order 1-1/547 of 2018-12-05) are published in the Legislative Herald of Georgia
(matsne.gov.ge), which has not been accessed (host not allowed in this environment). See DECISIONS D-005.
Forecast balances before 2019 were not found on GSE.

## 2. ESCO - Electricity System Commercial Operator (supplementary / validation)

* Index `https://esco.ge/energy-balance/by-year-1`, one page per year (2006-2011 grouped), each linking
  `files/data/Balance/energobalans_{YEAR}_geo.pdf`.
* Verified files: **2006-2026** (Georgian only). The 2018 page has no link but the file exists at the
  predictable URL (found by a direct URL probe during discovery; the discovery code only follows links, so 2018 is NOT in the manifest yet - Phase 1B fix).
* Precision: 3 decimals (GWh); more granular than GSE: individual small HPPs, imports to Abkhazia,
  distribution losses, universal-service / public-service suppliers, free suppliers, direct consumers,
  station self-consumption of idle plants, transit in/out, "Georgia consumption".
* 2006-2018 files use legacy AcadNusx-encoded text; 2019+ use Unicode.
* Also published: "operative balance" (`b9.pdf`, `b11.pdf` - plant-level kWh, current month), not audited further.

## 3. Verified GSE vs ESCO differences (Phase 1A sample)

| Item | GSE | ESCO | Finding |
|---|---|---|---|
| Annual total generation 2020-2026 | e.g. 2025: 13837.7 | 13837.7 | equal at GSE precision |
| Annual total generation 2019 | 11864.7 | 11856.8 | **7.9 GWh difference** - unexplained, flagged |
| Hydro grouping, Jan 2025 | "Including Seasonal PPs" = 359.15 incl. "Deregulated" 61.06 | seasonal 298.092 + small 61.061 | classification boundary differs: GSE seasonal **includes** small/deregulated HPPs |
| Precision | 2 decimals monthly (later years) | 3 decimals | rounding differences expected |
| Consumption detail | net/total consumption only | consumer categories | ESCO is the only actual-data source for categories found so far |

ESCO figures are never substituted for GSE figures; they are kept as a separate source.

## 4. Redistribution terms
No explicit licence or terms of reuse were found on the audited GSE or ESCO pages (not exhaustively
searched). Until clarified, raw documents are **not** committed; only URLs, hashes and validation evidence
are. See DECISIONS D-004.
