# Decisions log

| ID | Date | Decision | Status |
|---|---|---|---|
| D-001 | 2026-12-20 | GSE is the primary source; ESCO is a separate supplementary/validation source, never substituted | adopted |
| D-002 | 2026-12-20 | Use GSE JSON API (admin.gse.com.ge) with stable menu ids for discovery instead of scraping the SPA or hardcoding file URLs | adopted |
| D-003 | 2026-12-20 | Raw documents cached outside Git; manifest (URL, SHA-256, versions) committed; published datasets as Parquet | proposed - QA review |
| D-004 | 2026-12-20 | Do not commit raw GSE/ESCO documents or extracted full datasets until redistribution terms are confirmed; no licence selected | **escalated to Project Owner** |
| D-005 | 2026-12-20 | Original approved forecasts must be obtained from the Legislative Herald (matsne.gov.ge) to separate original vs revised editions; requires allowing that host | **escalated - proposal** |
| D-006 | 2026-12-20 | candidate.gse.com.ge not used: TLS chain fails validation; verification will not be disabled | open |
| D-007 | 2026-12-20 | Parse English editions of GSE actual balances for values (ASCII labels); Georgian labels from KA editions with legacy-font decoding, paired by row order + verification | proposed |
| D-008 | 2026-12-20 | Blank cells are stored as blank (`cell_status=blank`), never converted to zero | adopted |
| D-009 | 2026-12-20 | Canonical unit MWh; GSE `Mln.kWh` treated as GWh | adopted |
