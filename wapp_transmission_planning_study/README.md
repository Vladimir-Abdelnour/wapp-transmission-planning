# WAPP transmission-planning study

Four analytical layers plus a parallel island topology audit, on **one** calibrated physical network and **one** PIDA analysis boundary (SN0 backbone).

The 24-case factorial lives in `archive/02_legacy_pf_studies/` (`wapp_ac_pf_study`, `wapp_dc_pf_study`). This package does not write there.

## Outputs

**Latest:** `outputs/hydro_deduped_dcopf_2026-11-27/` (27 Nov 2026 hydro counted once).
Read `README.md` there, then `RESULTS_FOR_TAM.xlsx`. Rebuild with
`python scripts/run_hydro_deduped_dcopf.py`.

**Previous map package:** `outputs/dcopf_topology_corrected/` (6 Nov 2026 topology-corrected dual-load DC OPF). Not overwritten by the hydro run.

**Archived:** [`../archive/README.md`](../archive/README.md). History: **`docs/OUTPUTS_HISTORY.md`**. Chronology: **`docs/TIMELINE.md`**.

## How to run (current Tam package)

```bash
cd wapp_transmission_planning_study
source ../.venv/bin/activate
python scripts/run_dcopf_dual_load_case_study.py --load both --topology-case topology_corrected --output-root outputs/dcopf_topology_corrected
```

## How to run (legacy layers)

```bash
cd wapp_transmission_planning_study
source ../.venv/bin/activate

# Layer 2 — fixed-injection DC PF (PIDA structural analysis)
python -m src.run --config config.yaml --layer 2
# equivalent:
python scripts/run_layer2_fixed_dcpf.py

# Layer 3 — minimum-shedding DC OPF on SN0
python scripts/run_layer3_min_shed_opf.py

# Layer 3b — why projects restore 0 MW
python scripts/run_binding_constraint_audit.py

# Layer 4 — N-1 on SN0
python scripts/run_layer4_n1.py

# Parallel track — island audit (no auto-fix)
python scripts/run_island_audit.py

# Appendix — 24-case dataset factorial (not the PIDA ranking table)
python scripts/run_layer1_dataset_sensitivity.py

# Only after docs/TOPOLOGY_EVIDENCE.yaml has sourced ties
python scripts/run_topology_correction.py --config config_topology_corrections.yaml
```

Python: `../.venv/bin/python` only (see `.cursor/rules/python-venv.mdc`).

## Layer diagram

```
Layer 1  dataset sensitivity (appendix)
              │  justifies GEM + Master Plan
              ▼
Layer 2  fixed-injection DC PF on SN0     ← PIDA structural ranking
              │
              ▼
Layer 3  min-shed DC OPF on SN0           ← load-serving under thermal limits
              │
         Layer 3b  binding-constraint audit
              │
              ▼
Layer 4  N-1 on SN0                       ← security value if intact LS unchanged

Parallel: island topology audit ──► corrections only if TOPOLOGY_EVIDENCE.yaml is populated
```

## Accounting

| View | What it includes | Used for |
|------|------------------|----------|
| **whole_system** | All 14 sub-networks, all lines | Island shedding (775 MW floor), national demand |
| **sn0 / backbone** | Buses and branches with both ends in SN0 | PIDA PF, min-shed OPF, N-1 |

Every case manifest records `analysis_boundary: sn0 | whole_system` per metric group.

## Primary case

- Generation: GEM
- Load: ECOWAS Master Plan 2018
- Transmission: baseline + 5 PIDA-coded scenarios in `data/wapp_projects.yaml`
- Physics: `num_parallel` correction on `model_inputs_bundle/wapp_elec.nc`
- **Not used:** Tam `s_nom_max = |flow|/β` or `final_wapp_network.nc`

Peak snapshot in the NetCDF is `2013-03-16 18:00:00`. Operationally this is a representative **2018 WAPP peak/stress** hour, not a literal 2013 historical instant.

## What this study does not claim

- The 775 MW island shedding is **not** “fixed” until evidenced topology corrections are documented and rerun.
- Layer 3 is **not** a VOLL = 8000 €/MWh economic dispatch. Primary OPF is minimum shedding.
- Proxy PIDA scenarios (second-circuit reinforcements) are not first-time interconnection evidence. See `data/wapp_projects.yaml`.

See `STUDY_ARCHITECTURE.md` for methods.
