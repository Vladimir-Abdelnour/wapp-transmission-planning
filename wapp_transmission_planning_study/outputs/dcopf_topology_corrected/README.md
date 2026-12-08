# Current DC OPF — topology-corrected (6 Nov 2026)

This is the **live** Tam-facing package. False OSM islands are tied into the interconnected network before the OPF. Agadez (SN13) stays isolated.

## Headline numbers (WAPP peak)

| | MW |
|--|--:|
| Whole-system load | 15,854 |
| OPF (interconnected) load | 15,828 |
| Outside OPF (Agadez) | ~26.5 |
| Baseline min-shed | 1,111.7 |

CLSG (the ten 225 kV circuits at 502.7 MVA) is in the baseline and is not a scenario. `all_upgrades` is CI–GH, Ghana–Togo–Benin, and North Core only.

PyPSA sensitivity: OPF load 29,590 MW; baseline min-shed 12,128 MW.

Copy-paste tables: [`TAM_UTILIZATION_TABLES.md`](TAM_UTILIZATION_TABLES.md)

## Layout

```
dcopf_topology_corrected/
├── README.md
├── TAM_UTILIZATION_TABLES.md
├── wapp_peak_load/     # primary (~16 GW scaled Master Plan)
├── pypsa_load/         # sensitivity (~30 GW GEGIS)
├── wapp_peak_load.zip
└── pypsa_load.zip
```

Each load folder: `maps/dual_panel|line_loading|topology_upgrade/`, `csv/`, summary meta, utilization table.

## How this was produced

From `wapp_transmission_planning_study/` with `.venv` active:

```bash
../.venv/bin/python scripts/run_dcopf_dual_load_case_study.py \
  --load both \
  --topology-case topology_corrected \
  --basemap none \
  --output-root outputs/dcopf_topology_corrected
```

Default `--topology-case` is still `as_built` (untied). Re-running **without** `topology_corrected` will overwrite this folder with the old 14.82 GW OPF. Do not do that unless that is the intent.

Optional analysis CSVs: `../.venv/bin/python scripts/run_dcopf_tam_analysis.py` writes `analysis/` here.

## Maps

Use `maps/dual_panel/` first. Extent is the interconnected subgraph (SN0 after ties). Magenta = added/uprated project lines.

## Older packages

| Package | Archive path |
|---------|----------------|
| Oct 2026 as-built (14.82 GW in OPF, 1.22 GW outside) | `archive/03_transmission_study_outputs/2026-10-04_dcopf_as_built_untied/` |
| Sep 2026 masterplan | `archive/03_transmission_study_outputs/2026-09-07_dcopf_masterplan/` |
| Tam Problems A–J (island map) | `archive/03_transmission_study_outputs/2026-08_tam_review_problems_a_j/` |
