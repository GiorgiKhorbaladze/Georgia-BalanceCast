# Live audit runs (correction round, 2026-12-20)

Command: `python scripts/phase1a_audit.py` (exit code 0 = PASS, non-zero on any failure, parser error, discrepancy, not-evaluable check or cross-extractor mismatch).

| Run | Start (UTC) | Precondition | Documents | Download events | Cache events | Failures | Checks | Problems | Result |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-12-20 09:54:22 | committed manifest present, `data/raw/` deleted (fresh-clone situation) | GSE 100, ESCO 21 (incl. 2018 unlinked) | 120 unchanged, 1 new (ESCO 2018) | 102 written, 19 present (byte-identical KA/EN forecast files share one cache file) | 0 | 2521 ok, 284 ok_blank_convention | 0 | PASS, exit 0 |
| 2 | 2026-12-20 09:57:07 | warm cache from run 1 | same | 121 unchanged | 121 present | 0 | identical to run 1 | 0 | PASS, exit 0 |

`gse_actual_files`, `summary`, `documents_discovered` and `cross_source_gse_vs_esco` sections of the evidence JSON are identical between the two runs; only run timestamps and manifest `last_seen` times differ.

Known non-idempotent element: the manifest's `last_seen` timestamps change on every run. For Phase 1C the committed manifest must only be rewritten when content/URLs change (otherwise every scheduled run would create a commit).
