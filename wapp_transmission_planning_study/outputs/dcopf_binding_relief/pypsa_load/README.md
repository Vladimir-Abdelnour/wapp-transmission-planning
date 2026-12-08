# PyPSA-Earth / GEGIS 2030 — binding-cut relief DC OPF

**Role:** amendment package. Same min-shed DC OPF as the PIDA case study.
The interventions are second circuits on branches whose WAPP-peak thermal
duals are nonzero. They are not PIDA corridors.

Regional total **29,616 MW**; interconnected load **29,590 MW**.

## OPF method

Constrained minimum-shedding DC OPF on the interconnected subgraph, local
shedding caps `0 ≤ LS ≤ D`, then GEM-cost dispatch holding total shedding
within 0.05 MW. Duals are MW of shedding per MW of rating.

A second circuit is `parallel_factor = 2` (rating × 2, impedance ÷ 2), the
same device as the Ghana–Togo–Benin second circuit.

## File inventory

| Dual-panel map | Line CSV | Scenario |
|----------------|----------|----------|
| `maps/dual_panel/pypsa__baseline__dual_panel.png` | `csv/pypsa__baseline__lines.csv` | Baseline (no project) |
| `maps/dual_panel/pypsa__ng_north_132__dual_panel.png` | `csv/pypsa__ng_north_132__lines.csv` | NG north 132 kV (183+120) |
| `maps/dual_panel/pypsa__ng_east_132__dual_panel.png` | `csv/pypsa__ng_east_132__lines.csv` | NG east 132 kV (192+113) |
| `maps/dual_panel/pypsa__ng_south_132__dual_panel.png` | `csv/pypsa__ng_south_132__lines.csv` | NG south 132 kV (193) |
| `maps/dual_panel/pypsa__ng_kebbi_132__dual_panel.png` | `csv/pypsa__ng_kebbi_132__lines.csv` | NG Birnin Kebbi 132 kV (199) |
| `maps/dual_panel/pypsa__ci_90kv_333__dual_panel.png` | `csv/pypsa__ci_90kv_333__lines.csv` | CI 90 kV (333) |
| `maps/dual_panel/pypsa__surveyed_binding__dual_panel.png` | `csv/pypsa__surveyed_binding__lines.csv` | All OSM binding branches |
| `maps/dual_panel/pypsa__all_binding_relief__dual_panel.png` | `csv/pypsa__all_binding_relief__lines.csv` | All nine binding branches |

Meta table: `pypsa__dcopf_summary_meta.csv`.
Publication table: `pypsa__utilization_congestion_table.csv`.

## Colour scale

- **Blue** ≤ 85% — below congestion threshold
- **Amber** 85–100% — congested
- **Overloaded** — a line above 100% of rating would appear as `#ef5350`;
  these constrained solves do not produce one
- **Red** (`#c62828`) with white casing — branch given a second circuit

Snapshot: `2013-03-16 18:00:00`. Topology: `topology_corrected`.
