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
  validation/reconcile.py [impl] per-period checks with year-specific required rows
  validation/crosscheck.py [impl] second PDF engine row comparison, GSE vs ESCO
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
* Raw PDFs: never committed or republished, including in public Actions artifacts (D-004). Each run re-downloads
  from the public sources into an ephemeral cache. The committed manifest (URL history, SHA-256 per version) makes
  every change detectable, and a cache that is missing or corrupt is re-created (`RawStore.ensure_file`).
* Published datasets: Parquet in Git (about 19k cells for all GSE actual years), with attribution, source URLs and
  versions, rewritten only when the content hash changes. The manifest's `last_seen` must not trigger commits (1C).
* Previous dataset versions: retained through Git history plus a machine-readable revision log.

## Technology choices
Python 3.11+, pdfplumber (coordinate extraction is required to distinguish blank cells), pandas + pyarrow,
pytest, GitHub Actions. DuckDB optional for the app. No database server, API service or Docker - no requirement found.
