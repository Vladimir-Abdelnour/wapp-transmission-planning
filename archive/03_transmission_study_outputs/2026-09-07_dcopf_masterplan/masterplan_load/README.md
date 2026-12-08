> **Audit trail.** This Master Plan 2018 package (~15.2 GW) is archived. The paper primary is `../../wapp_peak_load/` (~16 GW).

# WAPP Master Plan 2018 — dual-load DC OPF case study

**Case study:** CS-B (`masterplan`). WAPP Master Plan 2018 country peaks from `data/national_peak_mw.yaml`, using the same within-country bus shares as PyPSA-Earth scaled per country.
Regional total at the peak snapshot is **15,242 MW** (whole-system, all sub-networks);
SN0 backbone load is **14,081 MW**.

## OPF method

Constrained **minimum-shedding DC OPF** on the SN0 backbone subgraph (~531 lines with both
endpoints in SN0). Objective: minimise Σ load shedding on SN0 load buses (LS marginal cost = 1;
all other generators = 0). Constraints: DC nodal balance, `0 ≤ p_g ≤ p_nom`, `|f_l| ≤ s_nom` with
`s_max_pu = 1.0`. Hydro is treated as `dispatch_generators`. Solver: HiGHS. Maps and CSVs use the
**constrained** dispatch (`loading = |p0| / s_nom`). Unconstrained OPF (`s_max_pu = 1e4`) is run
only as a sanity check (SN0 shedding should be ≈ 0 MW).

## Generation

GEM plants assigned to the nearest in-country bus (`data/custom_powerplants.csv`, max 150 km).
Network physics: `correct_num_parallel: true`. Base network: `model_inputs_bundle/wapp_elec.nc`.

## File inventory

| Map | Line CSV | Scenario |
|-----|----------|----------|
| `masterplan__baseline__line_loading.png` | `masterplan__baseline__lines.csv` | Baseline (no project) |
| `masterplan__ci_ghana__line_loading.png` | `masterplan__ci_ghana__lines.csv` | CI–Ghana |
| `masterplan__ghana_togo_benin__line_loading.png` | `masterplan__ghana_togo_benin__lines.csv` | Ghana–Togo–Benin |
| `masterplan__nigeria_niger_benin_togo_burkina__line_loading.png` | `masterplan__nigeria_niger_benin_togo_burkina__lines.csv` | North Core |
| `masterplan__clsg__line_loading.png` | `masterplan__clsg__lines.csv` | CLSG |
| `masterplan__all_upgrades__line_loading.png` | `masterplan__all_upgrades__lines.csv` | All upgrades |

Meta table: `masterplan__dcopf_summary_meta.csv` (one row per scenario).

## Snapshot and load

- Snapshot in `elec.nc`: `2013-03-16 18:00:00` (representative 2018 WAPP stress hour)
- Load dataset: `masterplan` — WAPP Master Plan 2018
- Regional total: 15,242.0 MW

## Colour scale (maps)

- **Blue** ≤ 85% — below congestion threshold
- **Amber** 85–100% — congested
- **Red** > 100% — overloaded

Line width is scaled modestly by `s_nom`. Maps show SN0 backbone lines only (OPF dispatch) on an
**Esri World Imagery** satellite basemap.

## Citation

WAPP transmission planning study, dual-load DC OPF case study, 7 September 2026.
