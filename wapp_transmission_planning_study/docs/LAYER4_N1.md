# Layer 4 — N-1 on SN0

## Purpose

Even when intact-network min-shed OPF load serving is unchanged across PIDA scenarios, transmission can still change **security**: post-contingency overloads on the backbone.

## Operating point

Constrained min-shed DC OPF dispatch from layer 3 (`dispatch_generators` hydro), on the SN0 subgraph. If that OPF fails, the runner falls back to fixed DC PF injections and records `operating_point: fixed_dcpf_fallback`.

## Contingency set (phase 1)

- **Included:** every SN0 line (both endpoints in SN0).
- **Excluded:** transformers. Phase 1 is a line-outage screen, not a full TPL-001-style bus/transformer catalogue.
- **Not included:** satellite (SN1–13) branches — they are outside the PIDA analysis boundary.

## Method (phase 1)

PyPSA **`n.lpf_contingency`** (branch outage distribution factors):

1. Freeze generator `p_set` at the OPF (or PF) solution, including load-shedding output.
2. Assign slack and run one intact DC LPF.
3. Apply BODF to every SN0 line outage. Post-contingency flow on the outaged line is zero (BODF diagonal = −1).
4. Record SN0 max loading and count of lines >100%.

This is **not** a loop of `x → ∞` LPFs. (That approach is a no-op on this network: `calculate_dependent_values` → `apply_line_types` restores `x` from the OSM line type.)

DC BODF can report **infinite** post-contingency flow when the outaged line is a radial cut (denominator \(1-\mathrm{PTDF}_{ll}\) vanishes). Those cases are counted as `n_singular_bodf` and excluded from `n1_max_loading_worst`. The comparable PIDA security metric is post-contingency **overload counts**.

## Method (phase 2, optional)

`n1.phase2_top_n` (default 0): actually remove the worst lines and re-solve min-shed OPF. Enable only when a post-contingency load-serving number is required.

## Outputs

- `outputs/layer4_n1/tables/layer4_n1_summary.csv` — one row per transmission scenario
- `outputs/layer4_n1/tables/layer4_n1_project_deltas.csv` — vs baseline
- `outputs/layer4_n1/tables/layer4_n1_critical_elements_baseline.csv` — top intact-to-outage loadings
- Per-scenario contingency CSVs

`analysis_boundary` for all of the above is `sn0`.

## Observed results (GEM + Master Plan, constrained min-shed OPF dispatch)

531 SN0 line contingencies (533 when North Core / all-upgrades add ties). About 50 BODF-singular (radial) outages per scenario are excluded from worst-loading.

| Scenario | Intact lines >100% | N-1 worst finite loading | N-1 worst # >100% | Mean # >100% | Δ worst # vs baseline |
|----------|-------------------:|-------------------------:|------------------:|-------------:|----------------------:|
| Baseline | 7 | 19.3 pu (line 205) | 58 | 8.25 | — |
| CI–Ghana | 7 | 12.6 pu | 49 | 7.91 | **−9** |
| Ghana–Togo–Benin | 7 | 47.1 pu | 81 | 7.93 | +23 |
| North Core | 5 | 83.9 pu | 76 | 9.19 | +18 |
| CLSG | 7 | 38.3 pu | 104 | 8.29 | +46 |
| All upgrades | 5 | 28.9 pu | 123 | 9.88 | +65 |

On this snapshot, **only CI–Ghana reduces post-contingency overload counts and worst finite loading**. North Core remains the strongest **intact-network** overload relief (layer 2) but does not improve this N-1 screen — new ties can create harsher post-contingency redistributions. Intact min-shed load serving is unchanged (layer 3 restores 0 MW).
