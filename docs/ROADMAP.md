# Roadmap

| Phase | Scope | Status |
|---|---|---|
| 1A | Source discovery, coverage matrix, format inventory, representative extraction, proposed schema/architecture, docs | merged (PR #2) |
| 1B(a) | GSE actual balances 1995 - latest month: EN+KA parsing and pairing, normalized MWh dataset, label registry, coverage monotonicity | merged (PR #4) |
| 1B(b) | GSE forecast balances 2019+ with edition evidence: all 8 editions parsed cell by cell, edition registry from the paired orders, separate dataset, descriptive forecast-vs-actual | **submitted for QA** |
| 1B(c) | ESCO 2006+ (incl. legacy font), GSE HTML key figures and grid losses, cross-source reconciliation, historical DQ report | not started |
| 1C | Scheduled updates (day 20 Asia/Tbilisi + daily rechecks), revision detection, publish gate, monitoring, recovery | not started (scheduling logic only) |
| 2 (v0.1) | Read-only Streamlit MVP on the accepted actual data, KA/EN, TASK-002 design (Issue #3, owner-authorized ahead of 1B(b)-1C) | merged (PR #6); cloud deployment by the owner, not verified from here |
| 2 | Full Streamlit app: forecast vs actual, ESCO, exports, automatic refresh | after 1B(b), 1B(c), 1C |
