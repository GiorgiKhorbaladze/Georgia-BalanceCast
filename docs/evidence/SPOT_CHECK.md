# Representative source-cell spot check (Phase 1A)

Two kinds of evidence are kept separate:

* **Scripted** (reproducible): `scripts/phase1a_audit.py` re-reads every row of all 32 GSE actual files with an independent PDF engine (poppler `pdftotext`) and compares the ordered non-blank values with the coordinate parser: every parser row matched and every numeric source row consumed (two-sided accounting; counts in `phase1a_validation.json`). Matching ordered non-blank sequences is **not** proof of correct month placement (`docs/evidence/phase1a_validation.json`, `cross_extractor`).
* **Manual visual check** (below, by the implementer - not independent QA): the cell's page region was rendered at 200 dpi from the exact file (SHA-256 below) and the printed value read by eye against the column header. Coordinates are PDF points on page 1 (x = left edge of token, top = distance from page top).

| Year | GSE file_id | SHA-256 (first 12) | Row | Column | Extracted status | Raw token | Value (GWh) | x | top | Visual check |
|---|---|---|---|---|---|---|---|---|---|---|
| 1996 | 216 | `3d3d06239254` | Total Generation | 01 | value | 586.100 | 586.100 | 243.9 | 55.6 | confirmed |
| 1996 | 216 | `3d3d06239254` | Total Generation | total | value | 7225.7 | 7225.7 | 710.7 | 55.6 | confirmed |
| 1996 | 216 | `3d3d06239254` | Ortacha HPP | 05 | value | 6 | 6 | 408.2 | 310.2 | confirmed |
| 1996 | 216 | `3d3d06239254` | Net Import/Export Turkey | 05 | value | -23.400 | -23.400 | 399.6 | 504.1 | confirmed |
| 2010 | 230 | `cd5d6c5d89ce` | Enguri HPP | 07 | value | 565.0 | 565.0 | 480.9 | 142.9 | confirmed |
| 2010 | 230 | `cd5d6c5d89ce` | Net Import/Export Russia > Export | total | value | 1117.1 | 1117.1 | 746.7 | 416.9 | confirmed |
| 2010 | 230 | `cd5d6c5d89ce` | Net Consumption | 12 | value | 820.687 | 820.687 | 691.8 | 552.9 | not viewed (scripted only) |
| 2025 | 245 | `d44a73f196a7` | Khelvachauri HPP 1 | 01 | value | 28,65 | 28.65 | 286.7 | 300.2 | confirmed |
| 2025 | 245 | `d44a73f196a7` | Solar Power Plants | 01 | blank |  |  |  | 109.7 | confirmed |
| 2025 | 245 | `d44a73f196a7` | Net Import/Export Turkey | total | value | -360,9 | -360.9 | 644.1 | 465.8 | confirmed |
| 2025 | 245 | `d44a73f196a7` | From Russia to Turkey | total | value | 231,1 | 231.1 | 645.5 | 507.3 | confirmed |
| 2026 | 365 | `d1456dac6386` | Thermal Power Plants | 05 | blank |  |  |  | 42.0 | confirmed |
| 2026 | 365 | `d1456dac6386` | Net Import/Export Turkey | 05 | value | -36,15 | -36.15 | 406.2 | 477.7 | confirmed |
| 2026 | 365 | `d1456dac6386` | Total Generation | 11 | value | 1 246,32 | 1246.32 | 571.0 | 34.1 | confirmed |
| 2026 | 365 | `d1456dac6386` | Total Generation | 12 | blank |  |  |  | 34.1 | confirmed |
| 2026 | 365 | `d1456dac6386` | Total Generation | total | value | 12663,8 | 12663.8 | 629.9 | 34.1 | confirmed |

Layouts covered: 1996 (dot decimals, explicit zeros, year as total header, centred integers), 2010 (3-decimal months, sub-rows), 2025 (comma decimals, blank-as-zero, transit rows, label ending in a digit), 2026 (year-to-date: December blank, total = Jan-Nov).

What this does not prove: a column misassignment that both PDF engines share and that preserves every identity. The combination of strict header validation, the 0.40-spacing column acceptance band, identities per month, and the two-engine row comparison makes this unlikely but not impossible.
