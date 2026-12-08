# Figure revision, 1 December 2026

New run. `outputs/hydro_deduped_dcopf_2026-11-27/` was not rewritten.

The fleet is the hydro-deduplicated GEM plus reservoir fleet. This run removed 14 GEM hydro generators (5,786.0 MW). Hydro storage on the solved network is 6,313.6 MW. A GEM Kainji generator is absent.

Each scenario is an independent edit of the common baseline. `all_upgrades` applies the three projects together. CLSG is already in the baseline and is not a scenario.

Stage 1 minimises load shedding with supply cost 0. Stage 2 holds that shedding total within 0.05 MW and dispatches with placeholder costs of 0 €/MWh for hydro, solar, and wind and 50 €/MWh for thermal plant. Line colours use the stage-2 flows. Shedding in the tables is the stage-1 total, on the solved boundary. Load outside that boundary is reported separately and is not counted as interconnected shedding.

A line is overloaded only when |flow| / rating exceeds 1.005. Values between 1.000 and that threshold stay in the amber band.

## Scenario comparison

| Load | Case | Solved load (MW) | Outside OPF (MW) | Unmet (MW) | Avoided (MW) | Mean loading | Lines > 85% | Overloaded | Alleviated | Newly congested |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| wapp_peak | baseline | 15,827.5 | 26.5 | 1,121.1 | 0.0 | 0.281 | 33 | 0 | 0 | 0 |
| wapp_peak | ci_ghana | 15,827.5 | 26.5 | 1,123.6 | -2.5 | 0.281 | 33 | 0 | 0 | 0 |
| wapp_peak | ghana_togo_benin | 15,827.5 | 26.5 | 1,121.1 | 0.0 | 0.279 | 33 | 0 | 0 | 0 |
| wapp_peak | north_core | 15,827.5 | 26.5 | 1,111.7 | 9.4 | 0.275 | 36 | 0 | 6 | 9 |
| wapp_peak | all_upgrades | 15,827.5 | 26.5 | 1,111.7 | 9.4 | 0.278 | 36 | 0 | 6 | 9 |
| pypsa | baseline | 29,590.1 | 25.7 | 13,364.0 | 0.0 | 0.347 | 56 | 0 | 0 | 0 |
| pypsa | ci_ghana | 29,590.1 | 25.7 | 13,364.0 | 0.0 | 0.352 | 56 | 0 | 6 | 6 |
| pypsa | ghana_togo_benin | 29,590.1 | 25.7 | 13,364.2 | -0.2 | 0.332 | 55 | 0 | 1 | 0 |
| pypsa | north_core | 29,590.1 | 25.7 | 12,470.3 | 893.7 | 0.352 | 56 | 0 | 10 | 10 |
| pypsa | all_upgrades | 29,590.1 | 25.7 | 12,502.4 | 861.6 | 0.349 | 57 | 0 | 10 | 11 |

Published hydro-deduped WAPP-peak baseline unmet demand was 1,121.1 MW. This run's baseline is 1,121.1 MW.

## Figure 9 panel count

Tam asked for a 2 × 5 figure. The coded scenario set has five panels: baseline, Côte d'Ivoire–Ghana, Ghana–Togo–Benin, North Core, and all three together. The July 2026 draft draws CLSG as its own map (its Figure 8) and the combined case as its Figure 9. Those ten CLSG circuits are already in the reference network at 225 kV and 502.7 MVA. They were not doubled and were not removed. This package follows the 1 December numbering: Figure 8 is the combined case, and Figure 9 is the panel figure. Figure 9 places three panels on the top row and two centered on the bottom row. Empty panels were not added.

## Basemap

The frame matches the reference regional map: a nearly square window from the Atlantic and Western Sahara across to Cameroon, and from the Gulf of Guinea north through all of Mali and Niger into Algeria. The basemap is the Esri World Topographic Map: subtle terrain, pale green vegetation, light blue water, and the map's own sparse labels. Administrative boundaries in that basemap stay thin. The WAPP outline is drawn on top of that basemap as one thick line, dissolved from Benin, Burkina Faso, Côte d'Ivoire, The Gambia, Ghana, Guinea, Guinea-Bissau, Liberia, Mali, Niger, Nigeria, Senegal, Sierra Leone, and Togo. Cape Verde is a member and is absent from this continental extract. Mauritania, Algeria, Cameroon, and Gabon stay outside the outline. The scale bar is 0–1,000 km. Place names come from the basemap, not from a second set of labels.

The highest line loading in any solved case is 1.000. No line is drawn red.

Existing circuits are thin and coloured by utilization: blue at or below 85% of rating, amber above 85% and at or below 100%, red above 100%. Added or reinforced circuits are solid purple, which stays distinct from the black WAPP outline. The legend lists all four classes.

Standalone figures have no caption and no title. Captions are in `CAPTIONS.md`.

## Files

- `figures/wapp_peak/` — Figures 4–9 for the 16 GW case, PNG, PDF, and SVG
- `figures/pypsa/` — the same figures for the PyPSA demand sensitivity
- `tables/scenario_comparison.csv`
- `tables/congestion_change_summary.csv`
- `tables/line_congestion_changes.csv`
- `tables/line_utilization.csv`
