# GSE actual electricity balance of Georgia, 1995 - latest published month

Source: JSC Georgian State Electrosystem (GSE), "Electricity balance of Georgia" (actual), public files listed at
https://www.gse.com.ge (API menu id 125). Extracted and converted to MWh by Georgia BalanceCast, an independent
project; **not an official GSE publication**. Original PDFs are not redistributed (D-004). Each record carries the
source URL, SHA-256 and source version. Built by `scripts/build_gse_actual.py`.

* `observations.csv` - one row per cell of the English edition (schema: `docs/DATA_DICTIONARY.md`). Unit of
  `value_mwh`: MWh = printed `Mln.kWh` (GWh) x 1000. Blank cells have an empty `value_mwh` and `cell_status=blank`;
  they are not zero. The `total` column of a year-to-date edition is `period_type=year_to_date`.
* `ka_en_pairing_findings.csv` - every difference between the English and Georgian editions.
* `coverage.json` - per-year source hashes, months, rows and cell counts; the baseline for the coverage gate.

Indicator/entity ids come from the proposed registry `data/registry/gse_actual_label_map.csv` (pending owner
review); rows whose meaning is uncertain are published with no indicator id and the flag `mapping:unresolved`.
Publication dates are unknown (not exposed by GSE) and left empty.
