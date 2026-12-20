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
  record-id collision or coverage regression against the committed `coverage.json`. It also fails when a year of the verified
  inventory is missing, a year has two active editions, a past year is incomplete, a Georgian edition is missing
  (other than the known 2000 absence) or the KA cross-extractor fails outside the reviewed exception (D-018).
  The baseline is always the committed `coverage.json` (`--baseline` to override), also when `--out` points to a
  fresh path; `--bootstrap` exists only for a first build with no baseline. A changed EN or KA file, or changed row
  labels, of a completed year is a revision and needs `--accept-revision YEAR` after review; the previous entry is
  kept under `previous_revisions` and the previous dataset stays retrievable from Git history.
* `python scripts/render_cell_evidence.py OUTDIR YEAR:ROW:COLUMN ...` - renders EN/KA crops for manual review
  (local only, never committed).

## Phase 1B(b) - GSE forecast balance dataset
* Run `python scripts/phase1a_audit.py` first (discovers and caches the forecast files and orders).
* `python scripts/build_gse_forecast.py` - offline and fail-closed. It parses every edition 2019-2026, checks the
  paired orders against `data/registry/gse_forecast_editions.csv`, runs the cross-extractor on every page and
  writes `data/published/gse_forecast_balance/` plus `docs/evidence/phase1b_b_build.json`. It writes nothing and
  exits 1 in any of these cases: an inventory gap; a duplicate file; differing KA/EN files; an order text that does
  not support the registry row; a structure error; an unexplained parser error or extractor difference; a stale
  anomaly entry; a record-id collision; a coverage regression against the committed `coverage.json`.
  `--accept-revision YEAR` accepts a reviewed revision; `--bootstrap` is only for a first build with no baseline.
  It reads `data/published/gse_actual_balance/observations.csv` read-only for `forecast_vs_actual.csv`.

## Planned (Phase 1C)
GitHub Actions `update.yml`: cron daily (UTC) with logic in `scheduling.py` deciding whether the expected
period (from the 20th, Asia/Tbilisi) is still awaited; manual dispatch; `concurrency` group; publish only after
validation; status file with last successful/attempted run and latest month; failure = failed workflow run.
Not implemented yet.
