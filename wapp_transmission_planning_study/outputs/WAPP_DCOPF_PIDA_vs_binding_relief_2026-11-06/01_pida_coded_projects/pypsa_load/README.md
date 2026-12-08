# PyPSA-Earth / GEGIS 2030 — dual-load DC OPF case study

**Role:** sensitivity (`pypsa`). Demand-only sensitivity. Native PyPSA-Earth / GEGIS 2030 snapshot loads from `elec.nc`, with within-country shares from GDP + population weights. Generation stays the GEM fleet with no technology-specific availability or derating, so this is not a 2030 operating case. Shedding below is instantaneous MW at one snapshot, not annual unserved energy.
Regional total at the peak snapshot is **29,616 MW** (whole-system, all sub-networks);
interconnected-network load is **29,590 MW**.

## OPF method

Constrained **minimum-shedding DC OPF** on the interconnected transmission subgraph
(PyPSA sub-network 0, ~560 lines with both endpoints in that sub-network).
Each shedding generator is capped by demand at its own bus after load scaling and
topology edits (`0 ≤ LS ≤ D`). The primary objective minimises the sum of that
shedding. A second solve then minimises GEM operating cost while holding total
shedding within 0.05 MW of that minimum, so line flows are comparable across
scenarios. Shedding may move between buses in the second solve. Duals reported
in the limiting-branch CSVs come from the first solve and are MW of shedding per
MW of thermal rating, not currency congestion prices.

Constraints: DC nodal balance, `0 ≤ p_g ≤ p_nom`, `|f_l| ≤ s_nom` with `s_max_pu = 1.0`.
Hydro is treated as `dispatch_generators`. Solver: HiGHS. Maps and line CSVs use the
**second-solve** dispatch (`loading = |p0| / s_nom`). Unconstrained OPF (`s_max_pu = 1e4`)
is a sanity check only. Zero lines above 100% in the constrained solve is the thermal
cap, not evidence that the network has spare operational capacity. The count of lines
above 85% is a loading screen. Identical shedding totals mean the project missed the
binding cut; they are not a ranking by mean utilization.

## What each scenario is

See `SCENARIO_DEFINITIONS.md` in the package root. The coastal scenario reinforces a
corridor already in the reference network. It is not a first-build case. CLSG
(lines 51, 47, 48, 50, 52, 59, 57, 53, 55 and 61) is already in the baseline at
its existing ratings and is not an intervention. `synthetic_tie_rating_sensitivity.csv`
varies ratings of repaired ties without fitting those ratings to the simulated flows.

## Generation

GEM plants assigned to the nearest in-country bus (`data/custom_powerplants.csv`, max 150 km).
No forced-outage rate, renewable profile, or hydro availability is applied in the
generation-mapping step. Network physics: `correct_num_parallel: true`.
Base network: `model_inputs_bundle/wapp_elec.nc`.

## File inventory

| Dual-panel map | Line CSV | Scenario |
|----------------|----------|----------|
| `maps/dual_panel/pypsa__baseline__dual_panel.png` | `csv/pypsa__baseline__lines.csv` | Baseline (no project) |
| `maps/dual_panel/pypsa__ci_ghana__dual_panel.png` | `csv/pypsa__ci_ghana__lines.csv` | CI–Ghana |
| `maps/dual_panel/pypsa__ghana_togo_benin__dual_panel.png` | `csv/pypsa__ghana_togo_benin__lines.csv` | Ghana–Togo–Benin |
| `maps/dual_panel/pypsa__nigeria_niger_benin_togo_burkina__dual_panel.png` | `csv/pypsa__nigeria_niger_benin_togo_burkina__lines.csv` | Niger–Benin–Togo–Burkina Faso |
| `maps/dual_panel/pypsa__all_upgrades__dual_panel.png` | `csv/pypsa__all_upgrades__lines.csv` | All upgrades |

Also in `maps/line_loading/` and `maps/topology_upgrade/` (single-panel audit variants).

Meta table: `pypsa__dcopf_summary_meta.csv` (one row per scenario).
Publication table: `pypsa__utilization_congestion_table.csv`.
The publication table leads with demand served and shedding avoided. Mean loading,
the median, and the 90th percentile are supporting context. Limiting-branch CSVs
list thermal-limit duals. Shedding-by-bus CSVs include local demand so each bus
can be checked against `LS ≤ D`.

## Snapshot and load

- Snapshot in `elec.nc`: `2013-03-16 18:00:00` (representative 2018 WAPP stress hour)
- Load dataset: `pypsa` — PyPSA-Earth / GEGIS 2030
- Regional total: 29,615.8 MW

## Colour scale (maps)

- **Blue** ≤ 85% — below congestion threshold
- **Amber** 85–100% — congested
- **Red** > 100% — overloaded
- **Magenta** — added or uprated project line, layered above the utilization colors

Individual lines are coloured by utilization (`|p0| / s_nom`), not annotated with decimals.
The mean utilization in the title is that fraction averaged over the interconnected lines
(for example `0.312` is 31.2% of `s_nom`). Line width is scaled modestly by `s_nom`.

Maps show the WAPP transmission network on an **Esri World Imagery** satellite basemap with
Natural Earth 110m country borders. Interconnected WAPP transmission network (PyPSA sub-network 0); satellite islands excluded.

## Citation

WAPP transmission planning study, dual-load DC OPF case study, 7 September 2026.
