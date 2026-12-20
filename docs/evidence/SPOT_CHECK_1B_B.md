# Spot check - Phase 1B(b) GSE forecast balances

Implementer's evidence, to be verified by QA. The rendered crops are local only (scratchpad) and are **not**
committed (D-004: no republication of source PDFs or page images). Anyone can reproduce them from the cached raw
files with the coordinates in `observations_{year}.csv` (`page`, `source_x`, `source_top`).

Two kinds of evidence are kept apart:

* **Scripted (every cell, every page):** the parser output and the independent poppler `pdftotext -layout`
  extraction must give the same value sequence on every page (`docs/evidence/phase1b_b_build.json`,
  `cross_extractor`). 160 parsed pages (8 × 20; the 21st physical page of 2020 is blank apart from its footer and
  is reported as `empty_page`). 158 agree exactly; the other 2 are the reviewed source anomalies below.
  76,161 printed values are compared.
* **Manual (viewed by the implementer):** the 26 cells and the 2 anomalies below. For each one, a page crop was
  rendered from the cached official PDF at 288 dpi with a red box at the record's coordinates. The printed
  value and its position in the row were read by eye.

## Sample design
The sample has fixed seed 20261220 and is stratified by edition year × measure (energy / min / max), with one
cell per stratum, plus 2 blank cells (2020, 2024). The draw contains no cell from the supply table of a balance
page (balance pages appear only through the two blank average-row cells). Because those rows feed
`forecast_vs_actual.csv`, three of them were added as a targeted check (second table below). The row label
was checked against the print. The column was checked by the position of the value in the row: 13 columns on
annual pages (12 months + total); 3 groups of energy/min/max on quarterly pages, in month order.

| # | Year | Page (period) | Printed # and label | Column | Raw token | Unit | Published value (MWh or MW) | What the crop shows | Result |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 2019 | 11 (q2) |  ინწობაჰესი | 04:energy | `1.15` | მლნკვტსთ | 1150.00 | 1.15 = 1st value of the Q2 row (April energy) | match |
| 2 | 2019 | 7 (q1) |  სიონჰესი | 01:min | `0.2` | მგვტ | 0.2 | 0.2 = 2nd value (January min) | match |
| 3 | 2019 | 15 (q3) |  იგოეთიჰესი | 08:max | `0.0` | მგვტ | 0.0 | 0.0 = 6th of 9 (August max) | match |
| 4 | 2020 | 2 (year) |  ხრამჰესი 1 | total | `154,6` | მლნკვტსთ | 154600.0 | 154,6 = 13th column, bold (total) | match |
| 5 | 2020 | 11 (q2) |  ოლდ ენერჯიჰესი | 06:min | `12` | მგვტ | 12 | 12 = 8th of 9 (June min) | match |
| 6 | 2020 | 12 (q2) |  ავანიჰესი | 04:max | `2,3` | მგვტ | 2.3 | 2,3 = 3rd of 9 (April max) | match |
| 7 | 2020 | 14 (q3) |  საშუალო დღე-ღამური მოხმარება | 09:max | `` | მგვტ | (blank) | blank; this row prints only the energy column of each month | match |
| 8 | 2021 | 4 (year) | 36 "ჩინეთის გზებისა და ხიდების კორპორაც." საქართველოს ფილიალი | 03 | `0.00` | მლნკვტსთ | 0.00 | 0.00 = 3rd monthly column (March); "36" printed in its own # cell | match |
| 9 | 2021 | 11 (q2) |  მარნეულჰესი | 04:min | `0.2` | მგვტ | 0.2 | 0.2 = 2nd of 9 (April min) | match |
| 10 | 2021 | 20 (q4) | 29 სს ,,აერო-სტრუქტურების ტექნოლოგიები“ (ციკლონი) | 11:max | `1` | მგვტ | 1 | 1 = 6th of 9 (November max); "29" printed in its own # cell | match |
| 11 | 2022 | 7 (q1) |  ბახვიჰესი–3 | 01:energy | `1,68` | მლნკვტსთ | 1680.00 | 1,68 = 1st of 9 (January energy) | match |
| 12 | 2022 | 6 (q1) |  თბილსრესი | 01:min | `0` | მგვტ | 0 | 0 = 2nd of 9 (January min) | match |
| 13 | 2022 | 10 (q2) |  გარდაბნის თბოსადგური | 06:max | `0,0` | მგვტ | 0.0 | 0,0 = 9th of 9 (June max) | match |
| 14 | 2023 | 16 (q3) | 57 შპს ,,საინ ფიზ" | 07:energy | `0,00` | მლნკვტსთ | 0.00 | 0,00 = 1st of 9 (July energy) | match |
| 15 | 2023 | 6 (q1) |  შაორჰესი | 01:min | `2` | მგვტ | 2 | 2 = 2nd of 9 (January min) | match |
| 16 | 2023 | 14 (q3) |  თბილსრესი | 07:max | `122` | მგვტ | 122 | 122 = 3rd of 9 (July max) | match |
| 17 | 2024 | 4 (year) | 4 შპს "ბი ეფ დი სი" | 02 | `0,0` | მლნკვტსთ | 0.0 | 0,0 = 2nd monthly column (February) | match |
| 18 | 2024 | 10 (q2) |  ძევრულაჰესი | 04:min | `0` | მგვტ | 0 | 0 = 2nd of 9 (April min) | match |
| 19 | 2024 | 17 (q4) |  თელასი | 12:max | `33` | მგვტ | 33 | 33 = 9th of 9 (December max) | match |
| 20 | 2024 | 9 (q2) |  საშუალო დღე-ღამური მოხმარება | 06:max | `` | მგვტ | (blank) | blank; this row prints only the energy column of each month | match |
| 21 | 2025 | 4 (year) | 7 შპს "ჯეოსთილი" | 07 | `7,0` | მლნკვტსთ | 7000.0 | 7,0 = 7th monthly column (July) | match |
| 22 | 2025 | 11 (q2) |  ლოპოტაჰესი | 06:min | `1` | მგვტ | 1 | 1 = 8th of 9 (June min) | match |
| 23 | 2025 | 9 (q2) |  თელასი | 04:max | `22` | მგვტ | 22 | 22 = 3rd of 9 (April max) | match |
| 24 | 2026 | 11 (q2) |  მაშავერაჰესი | 05:energy | `0,4` | მლნკვტსთ | 400.0 | 0,4 = 4th of 9 (May energy) | match |
| 25 | 2026 | 7 (q1) |  ლოპოტაჰესი | 03:min | `0,8` | მგვტ | 0.8 | 0,8 = 8th of 9 (March min) | match |
| 26 | 2026 | 11 (q2) |  შილდაჰესი | 04:max | `3` | მგვტ | 3 | 3 = 3rd of 9 (April max) | match |

Targeted check: the annual balance page (page 1), row "სულ გამომუშავება", column "სულ". Here the crop also shows the
"YYYY კალენდარული წელი" heading and the "სულ" column header.

| Year | Raw token | value_mwh | What the crop shows | Result |
|---|---|---|---|---|
| 2019 | `11887.5` | 11887500.0 | 11887.5 under "სულ"; months 1011.0 … 1034.4 | match |
| 2023 | `14151,9` | 14151900.0 | 14151,9 under "სულ"; months 1110,7 … 1004,0 | match |
| 2026 | `14521,6` | 14521600.0 | 14521,6 under "სულ"; months 908,1 … 1072,6 | match |

Result: 26 of 26 sampled cells and 3 of 3 targeted cells match. Energy is published as MWh (printed მლნკვტსთ × 1000). Capacity is published as printed in MW.
Blank cells stay blank.

## Defects found by this spot check and fixed before submission
* **Row numbers glued to labels.** Crops 8 and 10 showed the printed "#" of consumer rows in a separate cell, but
  the draft output had "36 \"ჩინეთის…\"" and "29სს ,,აერო…" as the label. On the 2021 consumer pages the
  number has no ruling line and was glued to the name ("10შპს …"). Fix: on consumer pages a leading 1-3 digit
  token is stored verbatim as `printed_row_no`, and the label is the rest. Values and record ids are unchanged.
* **Word order in labels.** The 2019 p.7 print reads "კასლეთიჰესი 2" and "შილდაჰესი 1", but the draft had
  "2 კასლეთიჰესი" and "1 შილდაჰესი". The trailing digit is printed about 1 pt higher and fell into another rounded
  line bucket. Fix: words are grouped into lines by a tolerance (0.4 × font size), then read left to right.
  On non-consumer pages only these two labels changed (all 8 editions checked).

Effect: quarterly energy cells with no same-label annual row fell from 645 to 165 (cell comparisons, not rows). Parser version
`gse-forecast-pdf/0.2.0`; tests in `tests/unit/test_gse_forecast.py`.

## Reviewed source anomalies (`data/registry/gse_forecast_source_anomalies.json`)
Both were viewed on a crop of the official file. They are recorded, not corrected, and are not part of the dataset.

| Year | File SHA-256 | Page | Tokens | What the crop shows | Parser / cross-extractor |
|---|---|---|---|---|---|
| 2026 | 45583ff3…e6fe6d | 10 | `5,00` | Printed to the right of the table's closing rule, level with the ენგურჰესი row (June max 762), in no column | `outside_columns` error; pdftotext has 1 extra token; explained exactly |
| 2022 | 77cea2be…a5be901 | 18 | `10,07306667` `19,085056` `30,23266133` | Printed below the closing rule of the table (under the "მცირე ჰესები" total row), in a different typeface, with no label | `unlabelled_numbers` error; pdftotext has 3 extra tokens; explained exactly |

The build accepts a page with parser errors only if the errors match a registry entry for that file SHA, page,
issue codes and tokens, and the cross-extractor difference consists of exactly those tokens. A registry entry
that is not observed, a different SHA or any other token fails the build.

## Not verified by eye
* The other 76,359 cells are covered only by the scripted two-extractor agreement and the structural gates.
* The meaning of the source inconsistencies in `source_consistency_findings.csv` (for example, 2026 p.2
  ჭიორაჰესი: months sum 44.05 vs printed total 26,9) is not interpreted. They are published as found.
