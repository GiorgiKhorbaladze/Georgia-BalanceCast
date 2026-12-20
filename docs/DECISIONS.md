# Decisions log

| ID | Date | Decision | Status |
|---|---|---|---|
| D-001 | 2026-12-20 | GSE is the primary source; ESCO is a separate supplementary/validation source, never substituted | adopted |
| D-002 | 2026-12-20 | Use GSE JSON API (admin.gse.com.ge) with stable menu ids for discovery instead of scraping the SPA or hardcoding file URLs | adopted |
| D-003 | 2026-12-20 | Raw documents cached outside Git and never republished; manifest (URL, SHA-256, versions, URLs) committed; validated datasets as Parquet | adopted (owner decision 2026-12-20, #1) |
| D-004 | 2026-12-20 | **Resolved by Project Owner (#1):** publication of publicly released GSE and ESCO data is permitted. Validated extracted and derived data may be published in the repository, site and exports with attribution, source URLs, version and reporting periods. Original PDFs are not republished; no internal data; no software licence is inferred from this decision | resolved |
| D-005 | 2026-12-20 | **Closed by Project Owner (#1):** Matsne is excluded entirely (no host access, no dependency). Sources are GSE and ESCO only. Forecast editions are classified from the orders GSE attaches as original / revised / unknown; where no verified original exists the limitation is shown and labelled comparisons to the available edition are allowed; retrospective revisions are excluded from prospective accuracy scores | closed |
| D-006 | 2026-12-20 | candidate.gse.com.ge not used: TLS chain fails validation; verification will not be disabled | open |
| D-007 | 2026-12-20 | Parse English editions of GSE actual balances for values (ASCII labels); Georgian labels from KA editions with legacy-font decoding, paired by row order + verification | proposed |
| D-008 | 2026-12-20 | Blank cells are stored as blank (`cell_status=blank`), never converted to zero | adopted |
| D-009 | 2026-12-20 | Canonical unit MWh; GSE `Mln.kWh` treated as GWh | adopted |
| D-010 | 2026-12-20 | Parser rejects documents whose header lacks any month, duplicates a month, lacks exactly one total column, or lacks a known unit / title year / inventory-consistent year; ambiguous tokens become `failed` cells with error-severity issues | adopted (QA P1) |
| D-011 | 2026-12-20 | GSE prints zero as blank (systematic from 2016, sporadic earlier). In identities a blank inside a published month counts as 0, but such results carry status `ok_blank_convention`, never plain `ok` | adopted (QA P1) |
| D-012 | 2026-12-20 | Reconciliation rules declare required rows per year (Wind 2016+, Solar 2025+, Total Losses and Self-consumption 2000+, Transmission Losses 2012+); a missing required row = `not_evaluable` = audit failure | adopted (QA P1) |
| D-013 | 2026-12-20 | Average MW uses nominal calendar hours (no DST). Georgia observed DST in some years before 2005; GSE monthly energies are calendar-month totals, so the 1-hour DST shift is not applied. Documented limitation for pre-2005 average-MW figures | adopted |
