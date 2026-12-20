# Georgia BalanceCast

Historical analysis of Georgia's actual and officially forecast electricity balances.
Independent, bilingual (Georgian/English) informational project. **Not an official GSE service.**

**Status: Phase 1A (data source discovery and audit).** No dashboard or published dataset yet.

* Sources and verified coverage: [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md), [docs/HISTORICAL_COVERAGE.md](docs/HISTORICAL_COVERAGE.md)
* Validation evidence: [docs/evidence/phase1a_validation.json](docs/evidence/phase1a_validation.json)
* Architecture and decisions: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/DECISIONS.md](docs/DECISIONS.md)

```
pip install -e ".[dev]"
pytest
python scripts/phase1a_audit.py   # live, polite download of public documents
```

Source data: JSC Georgian State Electrosystem (GSE) and ESCO, publicly released; republished with attribution, source URLs and versions (owner decision D-004). Original PDFs are not redistributed. Software licence: not yet selected.
