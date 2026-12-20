# Dashboard v0.1 (Streamlit MVP)

Status: **submitted for QA** (Issue #3, owner-authorized acceleration of 2026-12-20). A read-only, narrow release on
the accepted GSE actual balance dataset only. Not deployed. Deployment follows a separate owner merge decision.

## Run locally
```
pip install -r requirements.txt        # streamlit, plotly, pandas
streamlit run streamlit_app.py         # http://localhost:8501
```
Deep links: `?lang=ka|en&page=p_overview|p_generation|p_consumption|p_exchange|p_trends|p_data`.

## Streamlit Community Cloud (after merge to `main`)
* Repository `GiorgiKhorbaladze/Georgia-BalanceCast`, branch `main`, main file `streamlit_app.py`,
  Python 3.12; dependencies from `requirements.txt`; theme from `.streamlit/config.toml`. No secrets needed.
* Suggested URL: `georgia-balancecast.streamlit.app`. Availability is not checked from here.
* Resources: the app reads one 8.5 MB CSV and a 0.5 MB JSON once per process (`st.cache_data`). Measured locally:
  dataset load 0.43 s and peak memory 143 MB for the data layer alone (pandas, measured locally), well within
  Community Cloud limits; the Streamlit process adds its own baseline. It fetches nothing over the network,
  needs no raw PDFs and never writes data.

## Scope
Overview (KPI cards with year filter; monthly generation and consumption; generation mix; largest plants),
generation (mix 1995-latest; hydro by type; year × month heatmap), consumption (consumption and losses;
heatmap), cross-border exchange (imports and exports by country; published net; monthly net), long-term trends,
data and methodology (coverage table; CSV export with record ids, URLs and SHA-256). Georgian and English.
Not included: forecast balances (PR #5 under QA), ESCO, automatic updates. The app says so.

## Data rules implemented (`src/balancecast/dashboard/data.py`, tested in `tests/unit/test_dashboard_data.py`)
* Values only from `value_mwh` of accepted records; GWh = MWh / 1000 for display. No number from mockups.
* Blank or unpublished cells stay gaps (December 2026; 2025-2026 solar/wind only where mapped). Nothing is
  interpolated. Lines do not connect gaps.
* `year`, `year_to_date` and monthly values are kept apart. 2026 (Jan-Nov) is labelled as year to date, excluded
  from annual trend lines, and compared only with the same months of 2025 (sums of published monthly values;
  no comparison if any month is missing).
* Generation mix: thermal, hydro, wind (2026), solar (2025+) as mapped. The rest of the published total is
  shown as "not separately mapped", e.g. the 2016-2025 wind row, which stays unresolved (D-015).
  The parts always add up to the published total. A total is never added to its own components.
* Hydro by type: regulating and seasonal HPPs stack to the hydro total (checked to 0.1 GWh in 383 months). Small
  (deregulated) HPPs are a subset of seasonal and are drawn as an "of which" line, never stacked.
* Net exchange = imports minus exports (positive = net import), the GSE published total. Transit is excluded.
  Exports are drawn below zero and hatched.
* Net consumption from 2000, consumption including losses from 2008, transmission losses from 2012. The
  1995-1999 "Net Consumption" row is unresolved and not used.

## Design (TASK-002)
Tokens and the single Plotly style function are in `src/balancecast/dashboard/theme.py`: teal `#0C4F62`
(primary, actual), orange `#F47B35` (comparison and highlight), canvas `#F5F6F8`, white cards, borders `#E5E7EB`,
ink `#23272F`, muted `#667085`, yellow `#EABF42` only as a fourth category. The mark is original (three bars).
Colour is never the only cue: dashed and diamond markers, export hatching, and text for the net direction.
The author card is in the sidebar (Georgian and English), and the author line is repeated in the footer so it is
reachable on mobile. LinkedIn: https://www.linkedin.com/in/dr-giorgi-khorbaladze-academician-b1b744103. No
portrait: the sibling repositories are outside this session's access. The independent-project notice and the
GSE source attribution are on every page.

## Acceptance evidence (implementer's account, to be verified by QA)
* `pytest`: 129 passed, including the dashboard data tests and a Streamlit `AppTest` smoke run of
  6 pages × 2 languages with no exception.
* Headless Chromium at 1440 px and 390 px, all 6 pages × KA/EN (24 renders): no exception and no horizontal page
  scroll (`scrollWidth = innerWidth`). Each render was viewed. Defects found and fixed during the review:
  * hydro subsets double-counted;
  * mix year labels clipped;
  * legend/title overlap;
  * subtitle clipping on mobile.
* Screenshots: `docs/evidence/dashboard_v0.1/` (11 of the 24).
* KPI values checked against the CSV in the tests:
  * 2026 YTD generation 12,663.8 GWh;
  * Dec 2026 a gap;
  * first year 1995;
  * net consumption from 2000;
  * net = import − export for 2008/2016/2024.
