# Tam review — diagnostic analysis (read-only)

Separate scripts responding to Tam's Aug 2026 validation email. **These do not modify the main study pipeline.**

## Problems mapped to scripts

| ID | Tam's question | Script | Primary outputs |
|----|----------------|--------|-----------------|
| **A** | Is `num_parallel` 3→1 / 6→2 too aggressive? Compare to Power Trade Outlook transfer MW | `problem_a_interconnector_capacity.py`, `problem_a_osm_hydrate.py` | `PROBLEM_A_*.md/csv` |
| **B** | Why 14 sub-networks / 775 MW satellite shedding? List SN1–13 | `problem_b_satellite_inventory.py` | `PROBLEM_B_*.md/csv` |
| **C** | Did 150 kV cutoff create artificial islands? | `problem_c_voltage_threshold.py` | `PROBLEM_C_*.md/csv` |
| **D** | How is Master Plan / PyPSA load spatially allocated? | `problem_d_load_spatial.py`, `problem_d_hydrate.py` | `PROBLEM_D_*.md/csv` |
| **E** | How are GEM plants connected to buses? | `problem_e_gem_spatial.py` | `PROBLEM_E_*.md/csv` |
| **F** | Map of network + load + generation | `problem_f_spatial_map.py` | `problem_f_spatial_map.png`, GeoJSON |
| **G** | Tam notebook topology vs study | `problem_g_topology_compare.py` | `PROBLEM_G_*.md/csv` |
| **H** | Generation vs load bus map | `problem_h_gen_load_bus_map.py` | `problem_h_gen_load_bus_map.png` |
| **I** | Topology-corrected cases 0/1/2 (OSM false islands) | `problem_i_topology_correction.py` | `PROBLEM_I_*.md/csv`, optional `.nc` |
| **J** | GEM plant-to-bus map (visual complement to E) | `problem_j_gem_visual.py` | `problem_j_gem_*.png`, GeoJSON, `PROBLEM_J_GEM_VISUAL.md` |

Reference document: Power Africa / Tony Blair Institute, *West African Power Trade Outlook* (Power Africa Senior Advisors Group Programme Report). The PDF is not in this repository.

## Run

```bash
cd wapp_transmission_planning_study
source ../.venv/bin/activate
python scripts/analysis_tam_review/run_all.py
```

Outputs: `archive/03_transmission_study_outputs/2026-08_tam_review_problems_a_j/`

## Problem I cases

| Case | Name | What it does |
|------|------|----------------|
| 0 | `as_built` | Current `elec.nc` + GEM + Master Plan. Documents the OSM bug (~775 MW satellite shedding). |
| 1 | `topology_corrected` | Synthetic ties for SN1,3,4,6,7,8,9,10,11,12. SN2/SN5 excluded from interconnected stats. SN13 (Agadez) stays isolated. |
| 2 | `topology_spatial_qa` | Case 1 + SN3/SN10 load spread + SN6/SN11/SN10 generator QA + optional NESCO (SN8) + optional SONICHAR on SN13 only. |

Run just Problem I:

```bash
python scripts/analysis_tam_review/problem_i_topology_correction.py
python scripts/analysis_tam_review/problem_i_topology_correction.py --run-opf  # optional min-shed OPF
```

This does **not** change `config.yaml` or the default PIDA pipeline.

## Status

Run `run_all.py` after any network input change. Review markdown summaries first, then CSV/GeoJSON detail.
