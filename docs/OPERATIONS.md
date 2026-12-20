# Operations

## Phase 1A
* `pip install -e ".[dev]"`, `pytest` - unit tests (offline, synthetic fixtures only).
* `python scripts/phase1a_audit.py` - live audit against public GSE/ESCO sites. Downloads ~28 MB to
  `data/raw/` (git-ignored), updates `data/manifests/source_documents.json` and `docs/evidence/phase1a_validation.json`.
  Requests are rate-limited to 1/s with retries.
* Network: the build environment must allow `gse.com.ge`, `admin.gse.com.ge`, `esco.ge`.
* Requires poppler-utils (`pdftotext`) for the cross-extractor check.
* Exit code 0 = PASS; non-zero = any failure (see DATA_QUALITY.md). Run log: `docs/evidence/AUDIT_RUNS.md`.

## Phase 1B(a) - GSE actual balance dataset
* Run `python scripts/phase1a_audit.py` first (ingests and validates the raw documents).
* `python scripts/build_gse_actual.py` - offline: parses EN and KA editions, pairs them, normalizes to MWh and
  writes `data/published/gse_actual_balance/` plus `docs/evidence/phase1b_a_build.json`. Writes nothing and
  exits 1 on any parser error, failed validation, EN/KA disagreement, label missing from the registry,
  record-id collision or coverage regression against the committed `coverage.json`. A changed source file for a
  year that was already complete is a revision and needs `--accept-revision YEAR` after review.
* `python scripts/render_cell_evidence.py OUTDIR YEAR:ROW:COLUMN ...` - renders EN/KA crops for manual review
  (local only, never committed).

## Planned (Phase 1C)
GitHub Actions `update.yml`: cron daily (UTC) with logic in `scheduling.py` deciding whether the expected
period (from the 20th, Asia/Tbilisi) is still awaited; manual dispatch; `concurrency` group; publish only after
validation; status file with last successful/attempted run and latest month; failure = failed workflow run.
Not implemented yet.
