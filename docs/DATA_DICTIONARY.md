# Data dictionary (proposed normalized model - Phase 1B)

Status: **implemented for `gse_actual_balance` (Phase 1B(a))**, as CSV (`data/published/gse_actual_balance/observations.csv`), and for `gse_forecast_balance` (Phase 1B(b), submitted for QA; schema in its own section below); other datasets remain a proposal. Publication of validated data is permitted (D-004).
Actual-balance specifics: one record per cell of the English edition; `original_label_ka` and `original_value_text_ka` carry the paired Georgian edition; `forecast_*` fields and `technology`/`country` are not emitted (indicator ids encode them, e.g. `exch.ru.import`); `quality_flags` is `;`-separated.

Storage (implemented): one long ("tidy") CSV table per dataset (`gse_actual_balance` so far). Proposal: Parquet
partitioned by source and reference year, deferred to Phase 1C (D-016).
Datasets are kept separate: `actual_balance`, `forecast_balance`, `key_figures`, `grid_losses`, `esco_balance`.

## `observations` (one row per published cell)
| Field | Type | Notes |
|---|---|---|
| record_id | string | deterministic hash of (source_id, source_document_id incl. language edition, source_document_sha256, page, section_id, original_row_no, column). Including the document identity prevents collisions when byte-identical files are published under several identities (e.g. GSE KA/EN forecast files) |
| source_id | enum | `gse`, `esco` |
| source_document_id | string | GSE `file_id` + lang, or ESCO year/url |
| source_url | string | |
| source_document_sha256 | string | |
| publication_date | date, nullable | **unknown** for GSE unless observed by monitoring; never inferred |
| retrieved_at | timestamp UTC | |
| dataset | enum | actual / official_forecast |
| forecast_revision_id | string, nullable | e.g. `2025:order-1-1/189` |
| forecast_approval_date | date, nullable | from the ministerial order |
| reference_year / reference_month | int / int nullable | month null for annual column |
| period_type | enum | month / year / year_to_date |
| page / section_id | int / string | page number and table/section id for multi-page forecasts |
| original_row_no | int | row order in source |
| source_x / source_top | float | PDF coordinates of the token (traceability) |
| original_label | string | exactly as printed (decoded if legacy font, flag kept) |
| qualified_label | string | parent-qualified label for sub-rows |
| indicator_id | string, nullable | mapped stable id (`gen.hydro.total`, `exch.ru.import`, ...) |
| entity_id | string, nullable | plant / company / country id from registry |
| technology | enum, nullable | thermal / hydro_regulated / hydro_seasonal / hydro_small / wind / solar / ... |
| country | ISO 3166-1 alpha-2, nullable | |
| original_value_text | string, nullable | raw token(s) |
| original_unit | string | e.g. `Mln.kWh` |
| value_mwh | decimal, nullable | canonical unit; **null for blank cells** |
| cell_status | enum | `value`, `blank`, `failed` (parser); `explicit_zero` is derivable from value = 0 |
| published_decimals | int | for tolerance |
| quality_flags | list[string] | e.g. `legacy_font_decoded`, `ocr`, `discrepancy:monthly_vs_total` |
| parser_version | string | |
| source_version | int | nth observed hash of this document |

## Registries (versioned CSV, reviewed manually)
Implemented for GSE actuals: `data/registry/gse_actual_label_map.csv` (qualified English label + year range ->
status `mapped`/`unresolved`, indicator id, entity id, note) and `data/registry/gse_actual_label_observed.csv`
(every observed EN label / KA label / year combination, generated from the paired editions). Bilingual indicator
and entity tables are proposed for later phases.
Distinct entities are never merged by name similarity alone. Identifiers are assigned through the reviewed alias registry, never by label text alone.

## Units
Canonical MWh. `Mln.kWh` = GWh = 1000 MWh. MW is a capacity unit and is never mixed with energy;
average MW = MWh / nominal calendar hours of a fully covered period (`parsers/calendar.py`). DST: Georgia observed DST in some years before 2005; nominal hours are used, which affects average MW for those months by at most 1 h (about 0.14 %). See D-013.

## `gse_forecast_balance` observations (Phase 1B(b), `observations_{year}.csv`)
One row per table cell of the edition file. The forecast and actual datasets are separate tables. Their only link is
`forecast_vs_actual.csv`.

| Field | Notes |
|---|---|
| `record_id` | hash of source document, file SHA-256, page, table, row and column; stable while the file is unchanged |
| `source_id`, `dataset`, `source_document_id`, `source_url`, `source_document_sha256`, `source_version`, `retrieved_at` | provenance (GSE file id, URL, hash, manifest version, first retrieval) |
| `publication_date` | empty: not exposed by GSE |
| `reference_year` | edition year |
| `forecast_edition_id` | `{year}:order-{order_no}` |
| `edition_class` | `original` / `revised` / `unknown`, inferred from the paired order (D-020) |
| `approval_order_no`, `approval_date` | from the order text, checked by the build |
| `prospective_scoring_eligible` | `false` for all editions (D-021); `true` only allowed for an original edition approved before the reference year |
| `page`, `page_kind`, `page_period` | physical page; `balance` / `plants` / `small_hpp` / `consumers`; `year` or `q1`-`q4` |
| `table_no`, `section_id` | table on the page; `supply` / `consumption` on balance pages, empty elsewhere |
| `original_row_no` | row order within the page (assigned by the parser) |
| `printed_row_no` | the printed "#" on consumer pages, verbatim; empty elsewhere |
| `original_label` | printed Georgian label, verbatim (words in reading order) |
| `column`, `reference_month`, `period_type`, `measure` | `01`-`12` / `total` (annual) or `MM:energy` / `MM:min` / `MM:max` (quarterly); month; `month` / `year`; `energy` / `min` / `max` |
| `source_x`, `source_top` | PDF coordinates of the printed token (pt), empty for blanks |
| `original_value_text`, `original_unit` | printed token and unit (`მლნკვტსთ` or `მგვტ`) |
| `value_mwh` | energy only: printed GWh × 1000 |
| `value_mw` | min/max capacity as printed |
| `cell_status` | `value` / `blank` (a blank is not zero) |
| `published_decimals` | decimals of the printed token |
| `quality_flags` | `;`-separated: `unit_differs_from_column` (average-daily rows, no canonical value), `quarterly_energy_not_additive` (every quarterly energy cell: not to be added to annual values), `quarter_vs_annual:{equal|both_blank|differs|value_vs_blank|no_annual_row_with_same_label|not_evaluable_ambiguous_row}`, `source_check:{check}:{status}` |
| `parser_version` | `gse-forecast-pdf/0.2.0` |

## `gse_forecast_balance/source_consistency_findings.csv`
One row per internal inconsistency of an official file, recorded and never corrected. Columns: `reference_year`,
`check` (`months_vs_total`, `quarter_vs_annual`, `page_year_inconsistent`, `empty_page`, `label_without_values`),
`status` (`differs`, `value_vs_blank`, `no_annual_row_with_same_label`, `not_evaluable_ambiguous_row`,
`reviewed_excluded`), `page`, `table_no`, `row_no`, `column`, `label`, `months_sum`, `total`, `diff`, `annual`,
`quarter`, and `annual_page` / `annual_row_no` (the matched annual row of a quarter-vs-annual comparison; blank if none).
Page-level findings have blank row fields.
