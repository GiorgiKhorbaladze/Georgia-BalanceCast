# Live audit runs

Command: `python scripts/phase1a_audit.py`. Exit code 0 = PASS. Any of the following gives a non-zero exit: download/parse failure, parser error, discrepancy, not-evaluable check, inventory or validated-coverage gap, incomplete rule coverage, or a cross-extractor mismatch (either side).

## Phase 1B(b) (GSE forecast balances)
| Run | Start (UTC) | Precondition | Download events | Cache events | Inventory (GSE actual EN / forecast EN / ESCO) | Checks | Problems | Result |
|---|---|---|---|---|---|---|---|---|
| 9 | 2026-12-20 12:45:55 | `data/raw/` moved away (empty cache) | 121 unchanged | 102 written, 19 present | 32 / 8 / 21, all ok, no new years | 3351 ok, 284 ok_blank_convention; cross-extractor 1560 / 1560 / 1560 / 0 | 0 | PASS, exit 0 |
| 10 | 2026-12-20 12:49:01 | warm cache | 121 unchanged | 121 present | same | identical | 0 | PASS, exit 0 |
| 11 | 2026-12-20 14:57:37 | QA round 1 corrections; `data/raw/` moved away | 121 unchanged | 102 written, 19 present | 32 / 8 / 21, all ok | 3351 ok, 284 ok_blank_convention | 0 | PASS, exit 0 |
| 12 | 2026-12-20 15:00:18 | warm cache | 121 unchanged | 121 present | same | identical | 0 | PASS, exit 0 |

After run 10, on the freshly downloaded files: `scripts/build_gse_actual.py` PASS against the committed baseline
(20,280 records; `data/published/gse_actual_balance/` byte-identical to main). `scripts/build_gse_forecast.py`
PASS against the committed forecast baseline (76,385 records, 8 editions; outputs identical to the run before the
audit). The manifest and `phase1a_validation.json` changed only in timestamps (`last_seen`, run times), so they
were not committed.

After run 12 (QA round 1 code): `build_gse_actual.py` PASS, `data/published/gse_actual_balance/` unchanged;
`build_gse_forecast.py` PASS against the round-1 baseline (76,385 records), output byte-identical to the build
before the audit and deterministic. Timestamp-only changes again not committed.

## Phase 1B(a) (parser gse-actual-pdf/0.2.0, current code)
| Run | Start (UTC) | Precondition | Download events | Cache events | Inventory | Checks | Cross-extractor EN | Problems | Result |
|---|---|---|---|---|---|---|---|---|---|
| 5 | 2026-12-20 10:58:18 | committed manifest, `data/raw/` deleted | 121 unchanged | 102 written, 19 present | 32 / 8 / 21, all ok | 3351 ok, 284 ok_blank_convention | 1560 / 1560 / 1560 / 0 | 0 | PASS, exit 0 |
| 6 | 2026-12-20 11:02:03 | warm cache | 121 unchanged | 121 present | same | identical | identical | 0 | PASS, exit 0 |

| 7 | 2026-12-20 11:16:41 | QA round 1 corrections; `data/raw/` deleted | 121 unchanged | 102 written, 19 present | 32 / 8 / 21, all ok | 3351 ok, 284 ok_blank_convention | 1560 / 1560 / 1560 / 0 | 0 | PASS, exit 0 |
| 8 | 2026-12-20 11:19:20 | warm cache | 121 unchanged | 121 present | same | identical | identical | 0 | PASS, exit 0 |

After run 8: `scripts/build_gse_actual.py` PASS against the committed baseline; `observations.csv` and
`ka_en_pairing_findings.csv` byte-identical to HEAD d72849e; `coverage.json` gains `row_labels` only; KA
cross-extractor: 30 years ok, 2016 `reviewed_exception`, 2000 not applicable.

After run 6: `scripts/build_gse_actual.py` PASS (20,280 records; with the committed `coverage.json` as baseline,
no coverage regression).

## Correction round 2 (Phase 1A code, kept for history)
| Run | Start (UTC) | Precondition | Download events | Cache events | Inventory (GSE actual EN / forecast EN / ESCO) | Checks | Cross-extractor (parser rows / matched / source numeric rows / unconsumed) | Problems | Result |
|---|---|---|---|---|---|---|---|---|---|
| 3 | 2026-12-20 10:10:26 | committed manifest, `data/raw/` deleted | 121 unchanged | 102 written, 19 present | 32 / 8 / 21, all ok, no new years | 3351 ok, 284 ok_blank_convention | 1560 / 1560 / 1560 / 0 | 0 | PASS, exit 0 |
| 4 | 2026-12-20 10:13:06 | warm cache | 121 unchanged | 121 present | same | identical | identical | 0 | PASS, exit 0 |

Validated coverage is 32/32 years (1995-2026). Rule coverage is complete for every file: generation_by_technology and national_identity each have one finding per expected period (12 months + annual, or 11 months + YTD in 2026). The `gse_actual_files`, `summary`, `inventory`, `validated_coverage`, `cross_source_gse_vs_esco` and `documents_discovered` sections are identical between runs 3 and 4.

There are 830 more checks than in rounds 1-2 because of the new core_presence findings (2 rows x expected periods x 32 files).

After run 4, the manifest was loaded and saved once more to apply the corrected legacy migration: one round-1 version was tagged `provenance: observed`. No observation data changed. Version provenance is now 120 `backfilled_from_record_level` and 1 `observed`.

## Correction round 1 (superseded code, kept for history)
| Run | Start (UTC) | Precondition | Result |
|---|---|---|---|
| 1 | 2026-12-20 09:54:22 | committed manifest, empty cache | PASS, exit 0 (2521 ok, 284 ok_blank_convention) |
| 2 | 2026-12-20 09:57:07 | warm cache | PASS, identical |

## Known non-idempotent element
The manifest's `last_seen` timestamps change on every run. In Phase 1C, the committed manifest must only be rewritten when content or URLs change (tracked in #1).
