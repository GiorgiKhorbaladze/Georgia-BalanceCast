# Legacy public GSE actual-balance snapshots

Checked 2026-12-20 10:56 UTC from this environment (`curl -L`, TLS verified).

| URL | Result | Body SHA-256 |
|---|---|---|
| https://www.gse.com.ge/sw/static/file/2025_Eng_NOV.pdf | 301 to `https://gse.com.ge/sw/static/file/2025_Eng_NOV.pdf`, then 200 `text/html` | `8e6ce7cf9586...27a0` |
| https://gse.com.ge/sw/static/file/2025_Eng_NOV.pdf | 200 `text/html` | `8e6ce7cf9586...27a0` |
| https://gse.com.ge/sw/static/file/2019_Eng_21.10.19.pdf | 200 `text/html` | `8e6ce7cf9586...27a0` |
| https://gse.com.ge/sw/static/file/does_not_exist_xyz.pdf (control) | 200 `text/html` | `8e6ce7cf9586...27a0` |

All bodies are the same single-page-application HTML as the control path, i.e. the site's fallback page, not the
documents. These snapshots are **not retrievable** and are not part of the dataset. No other legacy actual-balance
URLs were discovered through the public API (`admin.gse.com.ge/api/{ka,en}/menu/...`, menu id 125), which lists
exactly one file per year and edition. Earlier intra-year editions (e.g. a November 2025 year-to-date file)
therefore cannot be reconstructed from GSE; only the current files are versioned from 2026-12-20 on.
