# QA report

Independent QA is performed by ChatGPT. The implementer does not self-approve.

| Round | Reviewed HEAD | Result | Link |
|---|---|---|---|
| 1 | eb54614e2992ca264d2d782fa98279ade473f92d | CHANGES REQUIRED (3 x P1, P2 items) | PR #2 comment 7884496252 |
| 2 | 124148f03c70903c57ad2c565d555291d55520ed | CHANGES REQUIRED (3 x P1 fail-closed, P2 tidy-up) | PR #2 comment 7884743051 |
| 3 | (correction round 2, see PR #2) | pending | |

## Round 1 resolution (implementer's account; to be verified by QA)
| Finding | Resolution |
|---|---|
| P1 cache restore / provenance | `RawStore.ensure_file` re-creates missing/corrupt cache files atomically for unchanged documents; versions keep url+meta, URL history kept, `url_changed` separate from revisions. Tests: fresh cache with committed manifest, corruption repair, URL change |
| P1 incomplete extraction | strict header (12 unique months + 1 total), mandatory known unit and title year, inventory year match, `failed` cell status, error-severity issues for outside-column/duplicate/non-numeric tokens, 0.40-spacing gap zone. Tests for each case |
| P1 false passes | per-period findings with operands/tolerance/status; year-specific required rows; `ok_blank_convention` status; not_evaluable on missing rows/failed cells; YTD coverage and out-of-coverage values; audit exits non-zero on any problem. Negative tests for all QA repros |
| P2 evidence | per-file SHA, per-check counts, findings JSONL, cross-extractor (1560/1560), scripted GSE/ESCO comparison with hashes, visual spot-check table |
| P2 sources | revision-history statement corrected (legacy snapshots exist); ESCO 2018 in manifest with unlinked provenance; HTML evidence distinguished; orders read and editions labelled |
| P2 D-004/D-005 | superseded by owner decisions in #1 and applied |
| P2 architecture | DST treatment (D-013), record id with document identity + page/section/coordinates, no label-only IDs |

## Round 2 resolution (implementer's account; to be verified by QA)
| Finding | Resolution |
|---|---|
| P1 required-month coverage | `core_presence`: Total Generation and Net Consumption must be printed in every expected period, including the total. `rule_coverage`: expected vs evaluated periods for the core rules, with a shortfall = not_evaluable. Regression: the QA repro (1995, June blank on all rows) now fails; YTD unpublished months are not flagged |
| P1 inventory gate | `validation/inventory.py` checks against the verified baseline `data/manifests/expected_inventory.json`, plus a validated-coverage check. Regression: empty discovery (mocked successful responses) exits non-zero through `main()`; a single missing year, duplicate, unknown year and current-year requirement are tested |
| P1 one-sided extractor | two-sided accounting: unconsumed numeric source rows, including unlabelled ones, fail the audit. Explicit exclusions: lines before the header and lines without numbers. Regression: the QA repro ("Entire missing station") and an unlabelled numeric line. All 32 real files: 1560 source numeric rows, 0 unconsumed |
| P2 manifest legacy | `RawStore.migrate_legacy`: single-version legacy entries are backfilled from record-level fields (`backfilled_from_record_level`); multi-version entries become `legacy_unknown`; record fields are kept under `legacy_record`. Idempotent and tested |
| P2 PR description | refreshed |

## Phase 1B(a) (dedicated PR, see PR body for HEAD)
Implementer's account, to be verified by QA: `pytest` (offline), `scripts/phase1a_audit.py` (live) and
`scripts/build_gse_actual.py` (offline, fail-closed) results are in `docs/evidence/AUDIT_RUNS.md`,
`docs/evidence/phase1b_a_build.json` and `docs/evidence/SPOT_CHECK_1B_A.md`.

| Round | Reviewed HEAD | Result | Link |
|---|---|---|---|
| 1B(a)-1 | d72849e49d61afd5bade13aa4078e061db5ca200 | CHANGES REQUIRED (P1-A fresh-build completeness, P1-B row-identity/KA revision coverage, P1-C unbounded KA exception) | PR #4 comment 7885617562 |

Round 1 resolution (implementer's account; to be verified by QA): `validation/actual_gate.py` (inventory, unique
edition per year, months, SHA-bound KA exception), `validation/coverage.py` (row identity, KA hash/availability,
revision history), builder always compares with the committed baseline; regressions in `tests/unit/test_actual_gate.py`
including runs of the real builder on fresh output paths.

## Phase 1B(b) (dedicated PR, see PR body for HEAD)
Implementer's account, to be verified by QA. `pytest` (offline), `scripts/phase1a_audit.py` (live) and
`scripts/build_gse_forecast.py` (offline, fail-closed) results are in `docs/evidence/AUDIT_RUNS.md`,
`docs/evidence/phase1b_b_build.json` and `docs/evidence/SPOT_CHECK_1B_B.md`. Decisions D-019 to D-023. The owner
needs to decide on the ex-ante status of the 2026 edition (D-021).
