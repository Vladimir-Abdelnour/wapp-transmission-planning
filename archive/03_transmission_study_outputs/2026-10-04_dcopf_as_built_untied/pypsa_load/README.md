# PyPSA-Earth / GEGIS 2030 — dual-load DC OPF case study

**Role:** sensitivity (`pypsa`). Sensitivity case. Native PyPSA-Earth / GEGIS 2030 snapshot loads from `elec.nc`, with within-country shares from GDP + population weights.
Regional total at the peak snapshot is **29,782 MW** (whole-system, all sub-networks);
interconnected-network load is **28,004 MW**.

## OPF method

Constrained **minimum-shedding DC OPF** on the interconnected transmission subgraph
(PyPSA sub-network 0, ~531 lines with both endpoints in that sub-network). Objective:
minimise Σ load shedding on those load buses (LS marginal cost = 1; all other generators = 0).
Constraints: DC nodal balance, `0 ≤ p_g ≤ p_nom`, `|f_l| ≤ s_nom` with `s_max_pu = 1.0`.
Hydro is treated as `dispatch_generators`. Solver: HiGHS. Maps and CSVs use the **constrained**
dispatch (`loading = |p0| / s_nom`). Unconstrained OPF (`s_max_pu = 1e4`) is run only as a sanity
check (shedding on this subgraph should be ≈ 0 MW).

## Generation

GEM plants assigned to the nearest in-country bus (`data/custom_powerplants.csv`, max 150 km).
Network physics: `correct_num_parallel: true`. Base network: `model_inputs_bundle/wapp_elec.nc`.

## File inventory

| Dual-panel map | Line CSV | Scenario |
|----------------|----------|----------|
| `maps/dual_panel/pypsa__baseline__dual_panel.png` | `csv/pypsa__baseline__lines.csv` | Baseline (no project) |
| `maps/dual_panel/pypsa__ci_ghana__dual_panel.png` | `csv/pypsa__ci_ghana__lines.csv` | CI–Ghana |
| `maps/dual_panel/pypsa__ghana_togo_benin__dual_panel.png` | `csv/pypsa__ghana_togo_benin__lines.csv` | Ghana–Togo–Benin |
| `maps/dual_panel/pypsa__nigeria_niger_benin_togo_burkina__dual_panel.png` | `csv/pypsa__nigeria_niger_benin_togo_burkina__lines.csv` | Niger–Benin–Togo–Burkina Faso |
| `maps/dual_panel/pypsa__clsg__dual_panel.png` | `csv/pypsa__clsg__lines.csv` | CLSG |
| `maps/dual_panel/pypsa__all_upgrades__dual_panel.png` | `csv/pypsa__all_upgrades__lines.csv` | All upgrades |

Also in `maps/line_loading/` and `maps/topology_upgrade/` (single-panel audit variants).

Meta table: `pypsa__dcopf_summary_meta.csv` (one row per scenario).
Publication table: `pypsa__utilization_congestion_table.csv`.

## Snapshot and load

- Snapshot in `elec.nc`: `2013-03-16 18:00:00` (representative 2018 WAPP stress hour)
- Load dataset: `pypsa` — PyPSA-Earth / GEGIS 2030
- Regional total: 29,781.5 MW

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
