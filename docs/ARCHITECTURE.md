# Architecture

Status: Phase 1A. Implemented parts are marked **[impl]**; the rest is proposed.

```
src/balancecast/
  http.py              [impl] timeouts, retries w/ backoff, 1 req/s rate limit, file-type sniffing
  discovery/gse.py     [impl] GSE JSON API discovery by stable menu id
  discovery/esco.py    [impl] ESCO link discovery
  raw_store.py         [impl] content-addressed cache + manifest (new/changed/unchanged, versions kept)
  parsers/numbers.py   [impl] decimal-comma/dot, thousands separators, blank != zero
  parsers/calendar.py  [impl] KA/EN/legacy month names, leap years, average MW
  parsers/georgian.py  [impl] AcadNusx legacy-font decoding
  parsers/gse_actual.py[impl] coordinate-based parser for GSE actual balance PDFs
  validation/reconcile.py [impl] monthly-vs-total, component and identity checks
  scheduling.py        [impl] expected-period logic (Asia/Tbilisi, day 20)
  normalize/           [proposed 1B] mapping to observations + registries
  parsers/gse_forecast.py, esco_balance.py, html tables [proposed 1B]
  pipeline/            [proposed 1C] update run, validation gate, atomic publish
app/                   [later] Streamlit (read-only consumer of published Parquet)
```

## Data flow (target)
discover -> download (hash, dedupe) -> parse -> normalize -> validate -> **publish only if validation passes**
-> `data/published/` (Parquet + `status.json`). The Streamlit app reads only `data/published/`.

## Storage strategy (proposal, D-003)
* Raw PDFs: not committed (redistribution terms unverified; ~28 MB now, grows yearly). Cached in Actions cache /
  workflow artifacts; manifest with SHA-256 committed, so any change is detectable and reproducible.
* Published datasets: Parquet in Git (small: ~25k cells for all GSE actual years), rewritten only when content
  hash changes, so repeated runs create no commits.
* Previous dataset versions: retained through Git history plus a machine-readable revision log.

## Technology choices
Python 3.11+, pdfplumber (coordinate extraction is required to distinguish blank cells), pandas + pyarrow,
pytest, GitHub Actions. DuckDB optional for the app. No database server, API service or Docker - no requirement found.
