# Study architecture

Transmission-planning assessment of AUDA-NEPAD PIDA WAPP corridors on **one calibrated physical network** and **one analysis boundary** (SN0 backbone). Factorial work is used only to justify input choices.

Archived 24-case results live in `archive/02_legacy_pf_studies/` (`wapp_ac_pf_study`, `wapp_dc_pf_study`). They are reference, not this study’s output tree.

## Four layers (+ island audit)

```
┌─────────────────────────────────────────────────────────────────┐
│ Layer 1  Dataset sensitivity (appendix, 2×2×6 = 24)             │
│          Show that load/generation datasets move unmet demand.  │
│          Primary pair: GEM + Master Plan 2018.                  │
└───────────────────────────────┬─────────────────────────────────┘
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│ Layer 2  Fixed-injection DC PF                                  │
│          Hold injections fixed; change transmission only.       │
│          Metrics on SN0 lines; whole-system shedding reported.  │
└───────────────────────────────┬─────────────────────────────────┘
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│ Layer 3  Minimum-shedding DC OPF on SN0 subgraph                │
│          min Σ LS_i  s.t. DC balance, 0≤p_g≤p_nom, |f|≤s_nom   │
│          Unconstrained s_max_pu=1e4 vs constrained = 1.0        │
│          Not VOLL economic dispatch.                            │
└───────────────────────────────┬─────────────────────────────────┘
                                │
                     Layer 3b binding-constraint audit
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│ Layer 4  N-1 on SN0                                             │
│          Operating point = constrained min-shed dispatch.       │
│          Phase 1: fixed post-contingency DC PF (x → ∞).         │
└─────────────────────────────────────────────────────────────────┘

Parallel track: island topology audit → corrections only with evidence
```

## Whole-system vs SN0 accounting

| Metric family | Boundary | Notes |
|---------------|----------|-------|
| Total demand, satellite load, island shedding | `whole_system` | 14 sub-networks; ~15,242 MW Master Plan; ~1,161 MW on SN1–13 |
| SN0 load, SN0 generation capacity | `sn0` | ~14,081 MW load on the main island |
| Line utilization, >85%, >100%, max loading (layers 2–4) | `sn0` | Denominator = lines with **both** endpoints in SN0 |
| Min-shed OPF LS (layer 3) | `sn0` | Load-shedding generators on SN0 load buses only |
| N-1 overload / critical elements (layer 4) | `sn0` | Contingency set = SN0 lines; transformers not outaged in phase 1 |
| Island floor (~775 MW) | `whole_system` | All shedding satellites have `cross_SN0 = 0` |

`extract_backbone_network(n)` builds the SN0 subgraph (Option A). The whole-system object is kept in parallel for accounting exports. Manifests tag each metric group with `analysis_boundary: sn0 | whole_system`.

## Island shedding is isolation, not (yet) a modelling-error proof

Fixed DC PF on the primary case sheds **775.4 MW**, all on nine satellite sub-networks, all with **zero** lines to SN0. SN0 shedding under fixed PF is **0 MW**.

That is proven **electrical isolation**. It is **not** proven that every satellite is a PyPSA-Earth / OSM error. Baseline layers 2–4 **do not** auto-merge islands or dump orphan load onto the nearest SN0 bus. See `docs/ISLAND_HANDLING.md`.

Do not claim the 775 MW is “fixed” until `docs/TOPOLOGY_EVIDENCE.yaml` entries exist and `config_topology_corrections.yaml` is rerun as a separate batch.

## Rejection of Tam flow-derived ratings

Study input is `model_inputs_bundle/wapp_elec.nc` (byte-identical PyPSA-Earth export) after `correct_num_parallel` (`{3→1, 6→2}` and `s_nom` rescaled). Target Σ `s_nom` ≈ 269,977 MVA.

**Never** use `s_nom_max = |flow|/β` or `final_wapp_network.nc` as ratings. Those ratings are circular (derived from the flows they then constrain). See `archive/02_legacy_pf_studies/wapp_ac_pf_study/METHODOLOGY.md`.

## Representative 2018 peak framing

The snapshot stored in the NetCDF is `2013-03-16 18:00:00`. Operationally this study treats it as a representative **2018 WAPP peak/stress** hour (Master Plan load year), not as a literal 2013 historical instant.

## Hydro / dispatch conventions

| Layer | Hydro | Dispatch |
|-------|-------|----------|
| 1 (appendix factorial) | `storage_state` | Proportional `p_set` (`distribute_dispatch_for_pf`) |
| 2 (fixed DC PF) | `storage_state` | Same proportional dispatch — matches archived DCPF validation |
| 3 (min-shed OPF) | `dispatch_generators` | OPF redispatch; hydro is a generator at the storage bus |
| 4 (N-1) | `dispatch_generators` | Frozen constrained OPF dispatch (PF fallback if OPF fails) |

The 27 Nov 2026 hydro-deduped package (`outputs/hydro_deduped_dcopf_2026-11-27/`) removes 14 GEM hydro generators that duplicate `StorageUnit`s already in `wapp_elec.nc` (5,786 MW) and keeps the storage units under `hydro_opf.treatment: reservoir_inflow`. The 6 Nov topology-corrected and binding-relief packages still used `dispatch_generators` and counted those plants twice.

Layer 2 validation anchors (archived `wapp_dc_pf_study` primary case, whole-system line metrics): mean loading ~0.325, 36 lines >100%, unmet 775 MW, SN0 unmet 0. SN0-only line metrics are reported alongside and should be close (satellites contribute few branches).

## Layer 3 formulation

Primary:

```
min  Σ_i LS_i     (MW on SN0 load buses)
s.t. DC nodal balance
     0 ≤ p_g ≤ p_nom   (extendable = false)
     |f_l| ≤ s_nom     (corrected s_nom, s_max_pu = 1.0 constrained / 1e4 unconstrained)
```

Layer scripts in `config.yaml` use a single solve: load-shedding generators at marginal cost 1, all other generators at 0. **VOLL = 8000 €/MWh is written when shedding generators are created; it is not the objective.** Optional tie-break `power_flow.min_shed_tie_break` is `none` (`gem_cost` locks shedding per bus and is unused here).

Published November case studies (`scripts/run_dcopf_dual_load_case_study.py`, `scripts/run_hydro_deduped_dcopf.py`, binding-relief) use a two-stage solve with `tie_break="gem_cost_total"` (not read from `config.yaml`). Stage 1 (`apply_min_shed_costs`): every generator and storage unit at marginal cost 0; each load-shedding generator at 1. Thermal duals and total unmet demand come from this stage; a dual is MW of shedding per MW of rating. Stage 2 (`restore_gem_costs`): 0 €/MWh for carriers solar, onwind, offwind, hydro, ror, and hydro storage; 50 €/MWh for all other thermal carriers (placeholders from `gem.marginal_cost_*`, not fuel prices). Shedding marginal cost is set to 0. Total shedding is constrained to the stage-1 total plus `min_shed_total_tolerance_mw` (default 0.05 MW), so shedding may move between buses. Line flows, loadings, and map figures use stage 2.

Validation targets (SN0 subgraph): unconstrained LS ≈ 0 MW; constrained LS ≈ 779 MW (congestion component from `OPF_DECOMPOSITION.md`). This run: **0.0 / 777.7 MW**. Whole-system legacy VOLL OPF total ~1,554 MW = 775 island + 779 SN0. Coded PIDA scenarios restore **0 MW** vs constrained baseline; layer 3b classifies all six as Outcome A (corridors do not intersect the binding SN0 lines). Min-shed shedding buses need not match the VOLL 12-bus list (different tie-break); the MW total does.

## Layer 4

Base point: constrained min-shed OPF on SN0 (fixed DC PF if OPF fails — recorded in the case manifest).

Phase 1: PyPSA `n.lpf_contingency` (BODF) on every SN0 line, same injections. Transformers are **not** in the phase-1 contingency set. Additional shedding is not re-solved in phase 1; the security signal is post-contingency loading.

Phase 2 (optional, `n1.phase2_top_n`): min-shed OPF after actually removing the worst lines. Default 0.

## Non-goals

- No capacity expansion (`p_nom_extendable`, `s_nom_extendable`).
- No Tam explorer-wapp3 notebook workflow.
- No silent island merges.
- No overwrite of archived factorial / sensitivity / OPF-decomposition outputs.
