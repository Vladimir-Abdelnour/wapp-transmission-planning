# Layer 1 — dataset sensitivity (appendix)

This table **is not** the PIDA ranking. It exists only to show that load and
generation dataset choices move whole-system unmet demand, and to justify
**GEM + ECOWAS Master Plan 2018** as the primary input pair for layers 2–4.

Hydro: `storage_state` (same convention as the archived 24-case DC factorial).
Physics: `correct_num_parallel` on `wapp_elec.nc`. Tam flow-derived ratings are not used.

Peak snapshot in the NetCDF is `2013-03-16 18:00:00`, framed operationally as a
representative **2018 WAPP peak/stress** hour, not a literal 2013 historical instant.

## Whole-system unmet demand by dataset pair

| Generation | Load | Min unmet (MW) | Max unmet (MW) | Mean unmet (MW) |
|------------|------|---------------:|---------------:|----------------:|
| gem | masterplan | 775.4 | 775.4 | 775.4 |
| gem | pypsa | 1290.6 | 1290.6 | 1290.6 |
| pypsa | masterplan | 782.7 | 782.7 | 782.7 |
| pypsa | pypsa | 1366.5 | 1366.5 | 1366.5 |

## Why GEM + Master Plan is primary

- Master Plan load cases: unmet demand clusters near **779 MW** (range 775–783).
- PyPSA-Earth native load cases: unmet demand clusters near **1329 MW** (range 1291–1366).
- Load dataset dominates the island-shedding floor; transmission scenarios do not close it.
- GEM is the generation dataset aligned with the plant-level evidence trail used in this study.
- Archived factorial (`wapp_ac_pf_study/` / `wapp_dc_pf_study/`) remains the 24-case reference;
  this layer is a regeneration under the transmission-planning package.

All metrics in `case_summary.csv` for this layer use **whole_system** line
denominators (all 552 branches), matching the archived factorial schema.
