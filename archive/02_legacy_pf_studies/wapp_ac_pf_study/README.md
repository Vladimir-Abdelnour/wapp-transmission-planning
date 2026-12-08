# WAPP power-flow factorial study (24 cases)

Reproducible PyPSA **DC linear power flow** (LPF) analysis for the West African Power Pool. DC LPF is the primary solver; corrected OSM network physics (`num_parallel` 3→1 / 6→2 plus `s_nom` scaling) is applied to every case. See `METHODOLOGY.md`.

**Design:** `2 generation × 1 base network × 2 load × 6 transmission scenarios = 24 cases`.

**Primary case:** `gen_gem__load_masterplan__tx_baseline`.

## References used

| Source | Role |
|---|---|
| `explorer-wapp3-elec-v2.ipynb` | Reference implementation of the four corridor interventions (voltage upgrade / reconductor / ties) |
| Unpublished July 2026 manuscript | Defined the PIDA projects and study framing. Not included in this repository. |
| `model_inputs_bundle/` | Master Plan peaks, GEM plants, corrected `wapp_projects.yaml`, local `wapp_elec.nc` |

**Important fidelity notes (also in case manifests):**

- GH–TG–BJ and CLSG are **second-circuit reinforcement proxies** because those corridors already exist in the OSM-derived `elec.nc` (documented in `data/wapp_projects.yaml`).
- GH–TG–BJ uses the **corrected** line list (Tema–Sakété; excludes notebook lines `527`/`467` west of Tema).
- Stochastic Athari/Sadeghian parameter draws from the notebook are **not** used (deterministic type-based parameters). OSM `num_parallel` inflation is corrected; `s_nom` is scaled with \(N\) (PyPSA 0.35.2 does not do this automatically).
- Transformer `x=0.1` pu / `s_nom=2000` MVA are **placeholders**.
- Hydro storage units are kept (`storage_state`); single-snapshot SOC is inert but `p_nom` counts as island capacity.

## Setup

```bash
cd wapp_ac_pf_study
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Or reuse the existing analysis environment that already has PyPSA 0.35.x.

## Obtain the base network (no manual browser download)

The workflow resolves the first existing candidate in `config.yaml`:

1. `../model_inputs_bundle/wapp_elec.nc` (PyPSA-Earth WAPP extract bundled with this repo)
2. Sibling `pypsa-earth-outputs/wapp-v3/networks/elec.nc` if present

Optional — clone the official repo and prepare a WAPP build (still no browser step):

```bash
python -m src --build-pypsa-earth --prepare-network
```

Then follow the logged snakemake instructions inside `data/external/pypsa-earth` to produce `networks/elec.nc`, and add that path to `base_network_candidates`.

## Run all 24 cases

```bash
cd wapp_ac_pf_study
python -m src
```

Useful flags:

```bash
python -m src --dry-run          # build manifests only
python -m src --cases gen_pypsa__load_masterplan__tx_baseline
python -m src --skip-viz
```

## Outputs

| Path | Content |
|---|---|
| `outputs/cases/<case_id>/` | `manifest.json`, `summary.json`, `buses/lines/transformers/generators.csv`, `network_case.nc` |
| `outputs/tables/case_summary.csv` | All-case metrics |
| `outputs/tables/project_deltas_vs_baseline.csv` | Per-project Δ vs baseline |
| `outputs/tables/project_effect_highlights.json` | Qualitative flags |
| `outputs/figures/` | Loading / congestion / convergence plots |
| `outputs/reproducibility_manifest.json` | Hashes, versions, case list |
| `outputs/limitations.json` | Explicit gaps / proxies / assumptions |
| `logs/run.log` | Full run log |

### Case ID scheme

`gen_{pypsa|gem}__load_{pypsa|masterplan}__tx_{baseline|ci_ghana|ghana_togo_benin|nigeria_niger_benin_togo_burkina|clsg|all_upgrades}`

## Workflow sections (mapped to code)

1. Study configuration — `config.yaml`, `src/config.py`
2. Data loading — `src/fetch_network.py`
3. Input validation — `prepare.validate_network`
4. Base-network preparation — `prepare.load_base_network`, `copy_base_into_processed`
5. Network physics correction — `prepare.correct_network_physics` (always on)
6. Generation-dataset mapping — `src/generation.py`
7. Load-dataset mapping — `src/demand.py`
8. Transmission-project definitions — `data/wapp_projects.yaml`, `src/projects.py`
9. Hydro treatment + extendability freeze — `prepare.apply_hydro_treatment`, `prepare.disable_extendability`
10. Scenario construction — `src/scenarios.py`
11. Pre-power-flow validation — slack/PV, reactive defaults, dispatch balance (gens + storage in capacity)
12. Power-flow execution — `src/powerflow.py` (`n.lpf` primary; `n.pf` optional)
13. Results extraction — `src/extract.py`
14. Diagnostics — per-case `pf_meta.json`, validation issues
15. Comparative analysis — `src/compare.py`
16. Visualization — `src/viz.py`
17. Reproducibility summary — `outputs/reproducibility_manifest.json`
18. Limitations — `outputs/limitations.json` + evidence tags in each manifest

## Notebook

See `notebooks/01_wapp_ac_pf_study.ipynb` for a sectioned walkthrough that calls the same library code.
