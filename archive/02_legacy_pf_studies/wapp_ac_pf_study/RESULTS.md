# Results explanation — WAPP power-flow factorial study

**Re-run after network physics correction is complete** (DC factorial, 2026-08-24). Historical sections below are the uncorrected OSM-rating run (Σ `s_nom` ~711 kMVA). Do not use them as paper tables. See the **addendum** at the end for primary-case before/after.

Companion docs: `METHODOLOGY.md`, `README.md`, `ASSUMPTIONS.md`, `PROVENANCE.md`, `outputs/limitations.json`.

This note originally interpreted artifacts from the completed 24-case run (`started_at` 2026-08-12T00:42Z, `finished_at` 2026-08-12T02:32Z, PyPSA 0.35.2) **before** the `num_parallel` / `s_nom` correction.

## What was computed

Factorial design: **2 generation × 2 load × 6 transmission = 24 cases**.

| Factor | Levels |
|---|---|
| Generation | `pypsa` (native `elec.nc` fleet) · `gem` (GEM plants mapped to buses) |
| Load | `pypsa` (~29.8 GW peak from network snapshot) · `masterplan` (~15.2 GW national peaks) |
| Transmission | `baseline` · `ci_ghana` · `ghana_togo_benin` · `nigeria_niger_benin_togo_burkina` · `clsg` · `all_upgrades` |

Peak snapshot: `2013-03-16 18:00:00`. Base network: `model_inputs_bundle/wapp_elec.nc` (sha256 `9b3f3568…`).

---

## Critical caveat: all metrics are LPF diagnostics

**None of the 24 cases achieved AC power-flow convergence on the main island.**

- Sub-network `0` (main WAPP island) failed AC Newton–Raphson in every case (often hitting the 100-iteration cap with huge residual).
- Smaller islands (`1`–`13`) generally converged.
- The pipeline then ran a **linear power flow (LPF)** and labeled all loading / congestion / loss metrics `metric_source = lpf_diagnostic`.

**How to read this:** comparative **P-side** signals (mean line loading, share of lines above 85%/100% of `s_nom`, unmet demand) are still useful for ranking scenarios relative to each other. Absolute Q, voltage, and loss magnitudes from failed AC solves are **not** trustworthy — several cases show astronomical `generation_q_mvar` / `line_q_loss_mvar` and flat `v_mag_pu = 1.0` everywhere, which are artifacts of the failed AC / LPF path, not physical voltages.

Figures: `outputs/figures/convergence.png` (0 converged / 24 failed).

---

## Dominant finding: load dataset dwarfs everything else

| Load dataset | Demand (MW) | Typical mean line loading | Typical % lines >85% | Unmet demand (MW) |
|---|---:|---:|---:|---:|
| `masterplan` | 15,242 | ~0.16–0.21 | ~2.5–4% | ~775 (GEM) / ~793 (PyPSA gen) |
| `pypsa` | 29,782 | ~0.62–0.79 | ~24–29% | ~4,320 (GEM) / ~6,329 (PyPSA gen) |

Generation choice (`gem` vs `pypsa`) matters much less for loading than load choice. Transmission upgrades move metrics within a load family but do not close the gap between Master Plan and PyPSA peak demand.

Figures: `mean_line_loading.png`, `congestion_share.png`.

---

## Transmission project effects (vs same gen×load baseline)

Source tables: `outputs/tables/project_deltas_vs_baseline.csv`, `project_effect_highlights.json`.

### Strongest relief: NG–NE–BJ/TG–BF and the combined package

Under **PyPSA load** (high-stress), the largest improvements vs baseline are:

| Scenario | Δ mean loading | Δ % lines >85% | Δ % lines >100% |
|---|---:|---:|---:|
| `nigeria_niger_benin_togo_burkina` | ≈ −0.11 | ≈ −3.2 to −3.4 pp | ≈ −5.0 to −5.5 pp |
| `all_upgrades` | ≈ −0.12 to −0.15 | ≈ −4.1 to −4.8 pp | ≈ −5.5 to −6.2 pp |

So the eastern multi-country corridor (voltage uprates + new ties) drives most of the measured congestion relief; stacking all projects adds a further incremental gain.

### Modest / mixed single-corridor effects

| Scenario | Pattern |
|---|---|
| `ghana_togo_benin` | Small congestion reduction under PyPSA load; little change under Master Plan |
| `clsg` | Mild relief with GEM+PyPSA load; under PyPSA gen + PyPSA load it **increases** overload share |
| `ci_ghana` | Near-zero effect under Master Plan; tiny congestion cut only in some PyPSA-load cases |

### Master Plan load (already light)

Congestion is already low (~3% of lines >85%). `nigeria_niger_benin_togo_burkina` and `all_upgrades` still reduce the >85% share slightly. Under **PyPSA generation + Master Plan load**, those same two scenarios **reduce congestion but slightly raise** the >100% overload share — capacity is redistributed, not uniformly relieved.

### What does *not* change with transmission

Across all upgrades:

- **Unmet demand** is unchanged vs the matching baseline (capacity shortfall / island shedding, not a transfer constraint these projects fix in this setup).
- **Island count** stays at 14.
- **AC convergence** does not improve (still fails on island 0).

---

## Unmet demand (load shedding)

Explicit `load_shedding_*` generators at VOLL = 8000 €/MWh report capacity shortfalls after proportional dispatch by island.

| Gen × load | Unmet demand (MW) | Share of demand |
|---|---:|---:|
| GEM × Master Plan | 775 | ~5.1% |
| PyPSA gen × Master Plan | 793 | ~5.2% |
| GEM × PyPSA load | 4,320 | ~14.5% |
| PyPSA gen × PyPSA load | 6,329 | ~21.3% |

GEM reduces shedding under the heavier PyPSA load (more mapped capacity), but neither fleet covers the PyPSA peak without shedding. Transmission scenarios do not change these values.

---

## How to navigate the output tree

| Path | Role |
|---|---|
| `outputs/tables/case_summary.csv` | One row per case: demand, loading, congestion %, unmet demand, convergence flags |
| `outputs/tables/project_deltas_vs_baseline.csv` | Per-project Δ vs baseline within each gen×load pair + boolean effect flags |
| `outputs/tables/project_effect_highlights.json` | Short qualitative labels per project case |
| `outputs/figures/convergence.png` | AC success/fail counts |
| `outputs/figures/mean_line_loading.png` | Heatmap of mean line loading by gen\|load × scenario |
| `outputs/figures/congestion_share.png` | % lines >85% and >100% for all 24 cases |
| `outputs/cases/<case_id>/summary.json` | Same metrics as the CSV row, plus PF warnings |
| `outputs/cases/<case_id>/pf_meta.json` | Per-subnetwork AC convergence, iteration counts, LPF note |
| `outputs/cases/<case_id>/manifest.json` | Evidence tags, applied diffs, generation/load provenance |
| `outputs/cases/<case_id>/{buses,lines,transformers,generators}.csv` | Component-level extracts for that case |
| `outputs/reproducibility_manifest.json` | Config, network hash, case list, timestamps |
| `outputs/limitations.json` | Machine-readable study limitations |
| `logs/run.log` | Full run log |

Case IDs: `gen_{pypsa|gem}__load_{pypsa|masterplan}__tx_{scenario}`.

---

## Bottom-line interpretation

1. **Do not treat these as validated AC operating points.** Use them as a reproducible, comparative LPF stress screen under documented assumptions.
2. **Demand level is the main driver** of thermal stress: Master Plan peaks look manageable on average; PyPSA snapshot peaks stress ~¼–⅓ of lines into congestion/overload territory under LPF.
3. **Among PIDA-style reinforcements, the Nigeria–Niger–Benin/Togo–Burkina package (and `all_upgrades`) produce the clearest congestion relief**, especially at high load. CI–Ghana, GH–TG–BJ, and CLSG are weaker or mixed — and GH–TG–BJ / CLSG are second-circuit **proxies** on corridors already present in OSM (`PROVENANCE.md`).
4. **Upgrades do not fix generation adequacy** in this study: unmet demand is invariant to transmission scenario.
5. Next technical priorities (also in `ASSUMPTIONS.md`): restore AC convergence on island 0, replace transformer placeholders, and obtain a true pre-CLSG topology if first-time interconnection is the policy question.

---

## Addendum — corrected network physics (DC primary, 2026-08-24)

Re-run of the 24-case factorial from `wapp_dc_pf_study/` after `correct_network_physics()` (OSM `num_parallel` 3→1 / 6→2 plus `s_nom` × \(N_{\mathrm{new}}/N_{\mathrm{old}}\)). All **24/24** cases converged with `method: dc` and `metric_source: dc`. Tables: `wapp_dc_pf_study/outputs/tables/case_summary.csv`, `project_deltas_vs_baseline.csv`. Rankings vs the uncorrected run can shift; that is expected.

### Primary case only: `gen_gem__load_masterplan__tx_baseline`

| | Before (OSM ratings, ~711 kMVA) | After (corrected, 269,977 MVA) |
|---|---:|---:|
| Σ `s_nom` | 711,178 MVA | **269,977 MVA** |
| `num_parallel` | {1:170, 3:263, 6:119} | {1:433, 2:119} |
| Converged / `metric_source` | true / `dc` | true / `dc` |
| Mean line loading | 0.173 | **0.325** |
| Lines >85% | 15 (2.7%) | **53 (9.6%)** |
| Lines >100% | 11 (2.0%) | **36 (6.5%)** |
| Max line loading | 2.39 | 2.40 |
| Unmet demand (`dispatch.total_shedding_mw`) | 775.4 MW | 775.4 MW |

Congestion roughly triples because thermal ratings fall to ~38% of the OSM-inflated total; flows themselves are similar (max loading barely moves — the worst line was not among the remapped set). Shedding is unchanged on this case: hydro storage sits on the main island, which already had surplus GEM capacity. Overload count is tens of lines at ~240% peak, not hundreds at pathological loading.

Project deltas (same gen×load, vs this baseline): `nigeria_niger_benin_togo_burkina` and `all_upgrades` still give the largest congestion cuts (−1.5 / −1.5 pp on the >100% share). CI–Ghana, GH–TG–BJ, and CLSG remain near-zero.

