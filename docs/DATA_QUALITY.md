# Data quality

## Implemented in Phase 1A (`src/balancecast/validation/`)
Checks run **per period**: each month in the expected coverage, plus the annual column, which is labelled
`year` or `year_to_date`. Each finding records published, computed, difference, tolerance, status and operands
(`docs/evidence/phase1a_findings.jsonl`).

| Check | Definition |
|---|---|
| coverage | a value printed in a month outside the expected coverage is a discrepancy. Coverage comes from the file name (`2026_11_*` = Jan-Nov), otherwise 12 months |
| monthly_sum_vs_total | sum of expected months vs the annual/YTD total, per row |
| generation_by_technology | Total Generation = Thermal + Hydro + Wind (2016+) + Solar (2025+) |
| hydro_groups | Hydro = Including Regulated PPs + Including Seasonal PPs ("Including the Deregulated" is a subset of Seasonal) |
| national_identity | Net Consumption = Total Generation + Net Import/Export - Total Losses and Self-consumption (2000+) - Transmission Losses (2012+); transit excluded |
| cross_extractor | ordered non-blank values of every row identical between pdfplumber and poppler pdftotext |
| cross_source | GSE vs ESCO annual total generation, 2019+ (ESCO Unicode files) |

Required rows are year-specific (`RULES` in `reconcile.py`), based on the observed row inventory of all 32 files.
A row present before its required year is still included, never ignored.

### Statuses
* `ok` - within tolerance using only printed values.
* `ok_blank_convention` - within tolerance, but at least one operand is a blank cell, counted as 0 under the GSE
  zero-printed-as-blank convention. This includes the case of a blank parent with explicit zero children. These results are
  counted separately so they can be reviewed.
* `discrepancy` - difference above tolerance. The value is preserved and flagged, never adjusted.
* `not_evaluable` - required row missing, or an operand cell failed extraction.

The audit exits non-zero, and is reported as FAIL, on any discrepancy, not_evaluable check, parser error,
cross-extractor mismatch, or download/parse failure. Cross-source differences are reported, but they do not fail
the GSE validation, because they compare different sources.

### Parser issues
Severity `error` (fails the audit): outside_columns, multiple_values_in_cell, non_numeric_token,
unparseable_number, unlabelled_numbers. Structure errors (missing/duplicated month, no total column, unknown unit,
missing year, year not matching the inventory, second header) reject the whole document. Severity `warning`:
repeated_label (2022: "From Armenia to Turkey" appears twice, stored as `[2]`).

## Tolerance
Sum, over all operands, of half a unit of each operand's last published decimal. For example, 12 months with 2
decimals plus a total with 1 decimal gives 0.11 GWh. Blank operands contribute nothing.

## Results on real documents (32 GSE actual files, 1995 - Nov 2026), two runs, identical
2805 checks: 2521 ok, 284 ok_blank_convention, 0 discrepancy, 0 not_evaluable. 0 parser errors, 1 warning.
1560/1560 rows identical across the two PDF engines. Visual spot check: `docs/evidence/SPOT_CHECK.md`.
Cross-source: 2020-2026 agree; 2019 differs by 7.9 GWh (flagged).

## Not yet implemented (Phase 1B/1C)
Duplicate checks on normalized records, unit registry, negative-value semantics per indicator, forecast version
consistency, cross-source reconciliation at scale, unmapped-category detection, last-validated-dataset protection.
