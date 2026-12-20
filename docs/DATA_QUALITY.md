# Data quality

## Implemented in Phase 1A (prototype, `src/balancecast/validation/reconcile.py`)
1. **Monthly sum vs annual total** per row.
2. **Component sums** using hierarchies verified on the source files:
   * Total Generation = Thermal + Hydro + Wind + Solar (rows present that year)
   * Hydro Power Plants = Including Regulated PPs + Including Seasonal PPs
     ("Including the Deregulated" is a subset of Seasonal - verified against ESCO Jan 2025).
3. **National identity (GSE methodology)** - verified, not assumed:
   `Net Consumption = Total Generation + Net Import/Export - Total Losses and Self-consumption - Transmission Losses`
   Transit is excluded. Blank cells are treated as 0 inside this identity only.
4. Parser structural checks: month header must exist (otherwise hard failure = schema change),
   tokens outside known columns, repeated labels, non-numeric tokens are recorded as warnings.
5. Download checks: file type sniffing (HTML error pages rejected), SHA-256, new/changed/unchanged status.

## Tolerance
Tolerance = sum over all involved values of half a unit of each value's last published decimal.
Example: 12 monthly values with 2 decimals + total with 1 decimal -> 12 x 0.005 + 0.05 = 0.11 GWh.
This is justified by source rounding and is applied identically to every check.

## Phase 1A results on real documents (32 GSE actual files, 1995-2026)
Full evidence: `docs/evidence/phase1a_validation.json`.
* 0 download failures, 0 parse failures; 1 parser warning (2022 repeated label "From Armenia to Turkey", kept as `[2]`).
* Monthly-vs-total: all rows OK in all years.
* Component checks: all OK (26 per full year).
* National identity: max absolute difference 0.104 GWh (2023), within tolerance.
* Cross-source: GSE vs ESCO annual total generation 2019 differs by 7.9 GWh (flagged, unexplained).

Note: internal consistency checks confirm the extraction is coherent; they do not prove every cell
was assigned to the right column. Column assignment is checked indirectly (a misassigned cell would break
monthly-vs-total) and must be spot-checked visually in QA.

## Not yet implemented (Phase 1B/1C)
Duplicate-record checks on normalized records, unit registry checks, negative-value semantics per indicator,
forecast version consistency, cross-source reconciliation at scale, unmapped-category detection,
last-validated-dataset protection.
