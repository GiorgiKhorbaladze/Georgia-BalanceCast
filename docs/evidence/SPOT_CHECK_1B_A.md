# Source-cell spot check - Phase 1B(a) (GSE actual balances, EN + KA)

Two kinds of evidence, kept separate:

* **Scripted, every cell** (`scripts/build_gse_actual.py`, results in `phase1b_a_build.json` and
  `data/published/gse_actual_balance/ka_en_pairing_findings.csv`):
  * the English edition is re-read with poppler `pdftotext` (two-sided row accounting, all 32 years `ok`);
  * the Georgian edition is a separately typeset PDF; it is parsed with the same grid parser and compared with
    the English edition **cell by cell** (same row number and column). Result: 0 value mismatches beyond half a
    unit of the coarser published precision, 0 value-vs-blank, 0 failed cells; 944 precision differences
    (e.g. EN `74.447` vs KA `74.4`) and 57 cells where one edition prints `0` and the other leaves the cell empty
    (kept as printed in each edition and flagged `ka_pairing:zero_vs_blank`). 2000 has no Georgian edition (the
    KA file is byte-identical to the EN file).
  * Two layouts agreeing cell by cell is evidence of column placement that the Phase 1A row-level
    cross-extractor could not give. It is not independent of the shared grid logic.
* **Manual visual check** (by the implementer, not independent QA): header strip and row strip rendered at 200 dpi
  from the cached files (`scripts/render_cell_evidence.py OUTDIR YEAR:ROW:COLUMN ...`; images are not committed
  because they are crops of the source PDFs).

| Year | Row (no.) | Column | EN SHA-256 (12) | EN extracted | KA SHA-256 (12) | KA extracted | Case | Visual check |
|---|---|---|---|---|---|---|---|---|
| 1995 | Armenia > Import (36) | 01 | `db7db7ea2ecb` | value `0.0` | `9dbf6a961789` | blank | zero vs blank, legacy-font header | confirmed both |
| 2012 | Net Import/Export (29) | 02 | `67be783d634e` | value `74.447` | `506eff64ece4` | value `74.4` | precision difference | confirmed both |
| 2016 | Russia > Import (36) | 01 | `4c52738f3c8e` | value `89.7262` | `e831e589ce38` | value `89.726` | KA value printed low in the cell | confirmed both |
| 2016 | Russia > Export (37) | 01 | `4c52738f3c8e` | value `0.0142` | `e831e589ce38` | value `0.014` | KA value printed low in the cell | confirmed both |
| 2016 | Turkey > Export (46) | 02 | `4c52738f3c8e` | value `0` | `e831e589ce38` | blank | zero vs blank | confirmed both |
| 2025 | Solar Power Plants (10) | 01 | `d44a73f196a7` | blank | `133cfbaf052e` | blank | blank in both | confirmed both |
| 2026 | Total Generation (1) | 12 | `d1456dac6386` | blank | `ba4dac52f125` | blank | month not yet covered (file to November) | confirmed both |

KA cross-extractor: every KA year must pass, except one reviewed exception (D-018,
`data/registry/ka_crosscheck_exceptions.json`): KA 2016, SHA-256 `e831e589ce38e43b2fbbd03e2854761156424fb782acaefedbd844ad440d3963`.
Poppler prints six values that sit low in their cells on separate unlabelled lines: rows 36 (Russia > Import:
`89.726`, `111.400`), 37 (Russia > Export: `0.014`), 39 (Azerbaijan > Import: `3.399`, `9.708`) and 40
(Azerbaijan > Export: `0.004`), all in columns 01-02. The exception holds only if each listed cell holds exactly
that token, each row's parser sequence equals its offset tokens followed by the poppler row, and the unlabelled
poppler lines equal those tokens with nothing left over. A changed SHA or any other difference fails the build.
Rows 36 and 37, column 01, were checked visually above by the implementer.
**Owner visual confirmation** (Project Owner, PR #4 comment 7885655964, 2026-12-20): all six cells inspected in the
official 2016 source balance and confirmed correct, including country, direction and month (KA / EN GWh: Russia
import Jan 89.726 / 89.7262, Feb 111.400 / 111.4003; Russia export Jan 0.014 / 0.0142; Azerbaijan import Jan
3.399 / 3.3993, Feb 9.708 / 9.7078; Azerbaijan export Jan 0.004 / 0.0037). This is the owner's confirmation, not an
independent QA download or visual check. Precision differences are ordinary rounding; source values are unchanged.
