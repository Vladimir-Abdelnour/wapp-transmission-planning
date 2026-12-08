# WAPP dual-load DC OPF — Tam delivery (October 2026)

Start here. Everything for the **paper primary** (~16 GW) and **PyPSA sensitivity** (~30 GW) lives under this folder.

## Send to Tam (one file)

| File | Contents |
|------|----------|
| **`delivery/WAPP_DCOPF_TAM_DELIVERY.zip`** | Both load packages, `analysis/`, `TAM_UTILIZATION_TABLES.md`, this README |

Optional smaller attachments: `wapp_peak_load.zip` and `pypsa_load.zip` (one load case each).

## Paper figures (maps)

**Use the compact overlay PNGs** (utilization colors with project lines layered above in magenta):

```
wapp_peak_load/maps/dual_panel/wapp_peak__{scenario}__dual_panel.png   ← primary ~16 GW
pypsa_load/maps/dual_panel/pypsa__{scenario}__dual_panel.png           ← sensitivity
```

`{scenario}`: `baseline`, `ci_ghana`, `ghana_togo_benin`, `nigeria_niger_benin_togo_burkina`, `clsg`, `all_upgrades`

Single-panel variants: `maps/line_loading/`, `maps/topology_upgrade/`.

## Folder layout

```
dcopf_case_studies/
├── README.md                          ← you are here
├── TAM_UTILIZATION_TABLES.md          ← copy-paste tables for email
├── delivery/
│   └── WAPP_DCOPF_TAM_DELIVERY.zip
├── wapp_peak_load/                    ← PRIMARY paper case (~16,044 MW)
│   ├── maps/dual_panel|line_loading|topology_upgrade/
│   ├── csv/
│   ├── wapp_peak__dcopf_summary_meta.csv
│   └── wapp_peak__utilization_congestion_table.csv
├── pypsa_load/                        ← sensitivity (~29,782 MW)
│   └── (same structure)
├── analysis/                          ← shedding memos + congestion deltas
└── archive/
    └── 2025-09-07_masterplan_pre_wapp_peak/   ← Sep 2026 masterplan DCOPF (audit only)
```

All **layer 1–4**, island audit, and Tam review CSVs from earlier runs:
**`outputs/archive/2026-10-04_previous_runs/`** (see **`docs/OUTPUTS_HISTORY.md`**).

## Load cases

| Folder | Load | Role |
|--------|------|------|
| `wapp_peak_load/` | WAPP synchronized peak ~16 GW (Master Plan × 16/15.2) | **Primary in paper** |
| `pypsa_load/` | Native PyPSA-Earth / GEGIS ~30 GW | High-demand sensitivity |
| `archive/.../masterplan_load/` | Master Plan ~15.2 GW | Pre–Oct 2026 audit; not paper primary |

## Regenerate

From `wapp_transmission_planning_study/` with `.venv` active:

```bash
.venv/bin/python scripts/run_dcopf_dual_load_case_study.py --load both
.venv/bin/python scripts/run_dcopf_tam_analysis.py
# maps only (after CSVs exist):
.venv/bin/python scripts/run_dcopf_dual_load_case_study.py --load both --maps-only
```

## Map legend

- Title: publication-style scenario and load titles; mean utilization is **p.u.** (= fraction of `s_nom`).
- Colours: blue ≤85%, amber 85–100%, red >100%; magenta = added/uprated line layered above utilization.
- Extent: interconnected sub-network SN0 only (satellite islands excluded).

WAPP transmission planning study — dual-load DC OPF.
