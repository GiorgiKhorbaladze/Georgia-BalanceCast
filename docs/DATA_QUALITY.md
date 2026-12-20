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
| core_presence | Total Generation and Net Consumption must be printed in every expected month and in the annual/YTD column; blank or missing = `not_evaluable` (a gap is never a zero). Unpublished YTD months are not required |
| rule_coverage | generation_by_technology and national_identity must have a finding for every expected period (months + total); a shortfall = `not_evaluable` |
| inventory | discovered GSE EN actual (1995-2026), GSE forecast (2019-2026) and ESCO (2006-2026) years vs the verified baseline `data/manifests/expected_inventory.json`: empty discovery, missing, duplicate or unknown-year documents fail; later years are accepted as `new_years`; the year of the latest expected period is required once reached |
| validated_coverage | every baseline GSE actual year must also have been parsed and validated |
| cross_extractor | two-sided: every parser row must be found in the poppler `pdftotext` text with identical ordered non-blank values, AND every numeric text row after the month header must be consumed by a parser row (unlabelled numeric lines included). Excluded: lines before the header, lines without numbers. This does **not** prove the month column of a value |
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

## Results on real documents (32 GSE actual files, 1995 - Nov 2026)
See `docs/evidence/AUDIT_RUNS.md` for the current run counts. Visual spot check: `docs/evidence/SPOT_CHECK.md`.
Cross-source: 2020-2026 agree; 2019 differs by 7.9 GWh (flagged).

## Implemented in Phase 1B(a) (`normalize/actual.py`, `validation/coverage.py`, `scripts/build_gse_actual.py`)
* EN/KA cell-by-cell pairing: `value_mismatch`, `value_vs_blank`, `failed_cell`, `structure_mismatch` block the
  build; `zero_vs_blank` and `precision_difference` are kept as flags (`ka_pairing:*`).
* Unit whitelist (Mln.kWh variants only; MW or unknown units fail); `value_mwh` = printed value x 1000, sign as
  printed (exports are printed as positive magnitudes; net rows: positive = net import).
* Blank stays blank (`value_mwh` empty, `cell_status=blank`).
* Every label must be in the registry for its year; `unresolved` mappings are published with no indicator id and
  the flag `mapping:unresolved` (221 records).
* Deterministic `record_id` (source, document id + edition, SHA-256, page, section, row, column); collisions fail.
* Inventory and coverage gates (D-017): verified 1995+ inventory, one active EN edition per year, 12 months for all
  but the latest year, monotonicity by row identity and EN/KA hash against the committed baseline.
* KA cross-extractor must pass except the single reviewed, SHA-bound 2016 exception (D-018).
* Results: 32 years, 20,280 records (18,678 value, 1,602 blank), 0 blocking findings; see
  `docs/evidence/phase1b_a_build.json` and `docs/evidence/SPOT_CHECK_1B_A.md`.

## Implemented in Phase 1B(b) (`parsers/gse_forecast.py`, `validation/forecast_*.py`, `scripts/build_gse_forecast.py`)
* Structural parser gates (D-019); cell statuses `value` / `blank` / `failed` (any failed cell fails the build).
* Independent cross-extractor on every page: poppler `pdftotext -layout` must give the same value sequence as the
  parser. Pages that differ are accepted only via the SHA-bound anomaly registry, with exact token accounting (D-022).
* Edition evidence from the order text (D-020); KA and EN entries must be byte-identical.
* Source consistency checks (reported, never corrected): month sum vs printed total on annual pages (tolerance:
  half a unit of the printed precision); quarterly vs annual energy for the same page kind, section, label and
  month, matched by parent-qualified row identity (ambiguous repeated labels are not evaluated).
* Gates: 2019-2026 inventory, one balance file per year, record-id uniqueness, coverage baseline (D-023).
* Results (8 editions, 160 parsed pages): 76,385 cells (76,161 value, 224 blank, 0 failed); 158 pages identical
  across extractors, 2 explained by reviewed anomalies; findings: months_vs_total 4, quarter_vs_annual differs 4,
  value_vs_blank 5, 165 quarterly energy cells with no same-label annual row (mostly renamed rows between pages),
  18,558 equal, 0 ambiguous; 4 page_year_inconsistent pages; 2 reviewed page notes. See
  `docs/evidence/phase1b_b_build.json` and `docs/evidence/SPOT_CHECK_1B_B.md`.

## Not yet implemented (Phase 1B(c), 1C)
ESCO parsing, cross-source reconciliation at scale, historical DQ report,
scheduled publish gate.
