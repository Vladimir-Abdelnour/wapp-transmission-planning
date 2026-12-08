# Sensitivity — hydro dispatch and DC OPF

**Fixed DC PF with `storage_state` hydro remains the paper primary** (24-case factorial under `wapp_dc_pf_study/config.yaml`). This note is a **focused rerun** of the six `gen_gem__load_masterplan__tx_*` cases only. It does not change network physics, project YAML, or the factorial design.

Configs: `config_sensitivity.yaml` (Batch A) and `config_sensitivity_opf.yaml` (Batch B). Outputs: `outputs_sensitivity/` and `outputs_sensitivity_opf/`.

## Why `dispatch_generators`

In linear PF, `StorageUnit` does not inject. The paper-primary `storage_state` path therefore counts ~6.3 GW of hydro as island *capacity* but leaves it undelivered; the main-island slack (`gem_4_Aksombo_hydroelectric_plant`) picks up the residual. That inflates slack MW and slightly distorts line flows.

`dispatch_generators` replaces each storage unit with a `hydro_disp_*` generator at the same bus (`p_nom` unchanged, `marginal_cost = 0` €/MWh to match VRE). Those units join proportional `p_set` (Batch A) and economic dispatch (Batch B). Reservoir energy is not modeled (single snapshot).

## Why DC OPF

Fixed-injection DC PF answers: *given this dispatch, where are the flows and overloads?*  
DC OPF (`n.optimize`, HiGHS, `s_max_pu = 1.0` so the limit is the corrected thermal rating) answers: *if generation can redispatch at documented marginal costs, how much congestion remains, and does VOLL shedding fall?*

It is **not** capacity expansion. Generator `p_set` is cleared before OPF so the solver is not pinned to the PF injection. OSM extra columns (`voltage_bus0`, `bus0_lon`, …) are dropped only in the OPF path; they break PyPSA 0.32’s bus-port detection.

## Primary case before / after

`gen_gem__load_masterplan__tx_baseline`

| | Paper primary `storage_state` + DC PF | Batch A hydro dispatch + DC PF | Batch B hydro dispatch + DC OPF |
|---|---:|---:|---:|
| Solver / `metric_source` | `dc` | `dc` | `dc_opf` |
| Hydro units | 20 storage (not dispatched) | 20 `hydro_disp_*` gens (6,314 MW) | same |
| Mean line loading | 0.325 | 0.313 | 0.277 |
| Lines >85% / >100% | 53 / 36 | 45 / 29 | 22 / 5† |
| Akosombo slack (MW) | 574 | **459** | 521‡ |
| Total slack (MW) | 1,397 | **1,260** | 1,132‡ |
| Unmet demand (MW) | 775 | **775** | 1,554 |

† OPF `s_max_pu=1.0`; the five “>100%” lines sit on the bound (max loading 1.000).  
‡ Under OPF, `control=Slack` is only a label from the PF pipeline; the MW is the unit’s optimized output, not a balancing residual.

Akosombo slack falls 574 → 459 MW under hydro dispatch, as expected. Island shedding stays **775 MW** in both DC PF modes: converting storage to generators does not interconnect isolated load.

## Six cases × two modes

Batch A — DC PF, hydro dispatch (`outputs_sensitivity/slack_audit.csv`):

| Transmission | Mean \|P\|/s_nom | n >100% | Slack MW | Unmet MW |
|---|---:|---:|---:|---:|
| baseline | 0.313 | 29 | 1,260 | 775 |
| ci_ghana | 0.313 | 29 | 1,260 | 775 |
| ghana_togo_benin | 0.312 | 29 | 1,260 | 775 |
| nigeria_niger_benin_togo_burkina | **0.297** | **27** | 1,260 | 775 |
| clsg | 0.310 | 30 | 1,260 | 775 |
| all_upgrades | 0.292 | 27 | 1,260 | 775 |

Batch B — DC OPF, hydro dispatch (`outputs_sensitivity_opf/slack_audit.csv`):

| Transmission | Mean \|P\|/s_nom | n >100% | Slack MW | Unmet MW |
|---|---:|---:|---:|---:|
| baseline | 0.277 | 5 | 1,132 | 1,554 |
| ci_ghana | 0.278 | 6 | 1,128 | 1,554 |
| ghana_togo_benin | 0.281 | 6 | 1,297 | 1,554 |
| nigeria_niger_benin_togo_burkina | 0.275 | 5 | 1,147 | 1,554 |
| clsg | 0.275 | 7 | 1,129 | 1,554 |
| all_upgrades | 0.281 | 7 | 1,277 | 1,554 |

All **6/6** cases converged in both batches (`method: dc` / `dc_opf`).

## Ranking and what OPF does not do

Under **fixed DC PF**, NG–NE–BJ/TG–BF remains the strongest **single** corridor vs baseline (mean loading −0.016, >85% share −2.0 pp). `all_upgrades` is slightly better because it includes that package.

Under **DC OPF**, thermal limits already bind, so project deltas collapse to tenths of a percent. NG–NE still has the only non-positive overload-share delta among single projects; CLSG has a similar mean-loading cut. Ranking is weaker because OPF has already removed most overloads.

**OPF does not fix island shedding without new ties.** Unmet demand is 1,554 MW in every OPF case (the 775 MW island shortfall plus ~779 MW of main-system load that is cheaper to shed at VOLL than to serve through congested corridors). No PIDA proxy in this set reduces that number. Redispatch can keep lines at `s_nom`; it cannot serve buses that are electrically islanded or uneconomic to reach.

### OPF shedding decomposition (recommended diagnostic)

Run `scripts/run_opf_decomposition.py` with `config_opf_decomposition.yaml` (outputs under `outputs_opf_decomposition/`). See **`OPF_DECOMPOSITION.md`** for full results.

| Case | Unmet (MW) | Interpretation |
|------|----------:|----------------|
| Unconstrained OPF (`s_max_pu=10⁴`) | **775** | Island / topology floor |
| Constrained OPF | **1,554** | + **779 MW** congestion shedding on main island (SN 0) |
| Constrained + any PIDA project | **1,554** | No MW restored in current YAML implementations |

Under fixed PF, only the 775 MW island component appears. The decomposition separates **structural** from **congestion-limited** unmet demand and gives line loading an operational reading (who is unserved, not only how loaded lines are).
