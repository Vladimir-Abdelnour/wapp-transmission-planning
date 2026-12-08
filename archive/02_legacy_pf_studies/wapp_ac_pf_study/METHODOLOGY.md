# Methodology — WAPP transmission factorial study

This study evaluates PIDA corridor reinforcements on a **fixed-injection DC power flow** at the peak hour, using a corrected PyPSA-Earth network. Generation and load are sensitivity dimensions; network physics corrections apply to every case.

## Study question

At the WAPP peak snapshot (`2013-03-16 18:00`), how do four PIDA-style transmission projects (and their combination) change:

- line utilization \(|P|/s_{\mathrm{nom}}\)
- congestion (loading \(> 0.85\))
- overload (loading \(> 1.0\))
- interconnected load served
- unmet demand (explicit load shedding)

relative to a common baseline, under two generation inventories and two demand datasets.

The solver is **DC linear power flow** (PyPSA `n.lpf()`). Voltages are flat at 1 pu; reactive power is not modeled. AC Newton–Raphson remains available as an optional diagnostic (`power_flow.method: ac`) but is not the paper-aligned primary path.

Hydro `storage_state` and fixed injections are the paper primary. A focused sensitivity (`dispatch_generators` hydro plus optional DC OPF) is documented in `SENSITIVITY.md`; it does not replace this factorial.

## Why stochastic \(s_{\mathrm{nom,max}} = |P|/\beta\) was rejected

The explorer notebook overwrote type-based ratings with Sadeghian β-ampacity draws \(s_{\mathrm{nom,max}} = |\mathrm{flow}|/\beta\). That is circular for a planning study: thermal limits become a function of the flows they are meant to constrain, so congestion and overload rates are artifacts of the random draw rather than of the grid. Athari stochastic \(x_{\mathrm{pu}}\) / X/R overlays were rejected for the same reason — they make the flow pattern unrepeatable. This study keeps conductor-type physics and a deterministic circuit-count correction.

## Why OSM `num_parallel` is corrected

PyPSA-Earth writes \(s_{\mathrm{nom}} = \sqrt{3}\,V\,I_{\mathrm{nom}}\,N\) from OSM circuit tags. Those tags are inflated: 382 of 552 lines have \(N \in \{3,6\}\) (see `model_inputs_bundle/network_params_comparison.md` and `num_parallel_osm_check.csv`). Intended mapping is **3→1, 6→2**.

Without the remap, total line rating is **~711,178 MVA**. After remap plus \(s_{\mathrm{nom}}\) scaling, it is **~269,977 MVA** (~38% retained). PyPSA 0.35.2’s `calculate_dependent_values()` updates \(x,r,b\) from the new \(N\) but **leaves pre-set `s_nom` unchanged**; the pipeline therefore multiplies `s_nom` by \(N_{\mathrm{new}}/N_{\mathrm{old}}\). Stochastic \(x/r\) and `s_nom_max` are never applied.

## Pipeline (every case)

```
1. load_base_network          elec.nc, single peak snapshot
2. correct_network_physics    num_parallel remap + s_nom scale
3. apply_generation_dataset   factorial: pypsa | gem
4. apply_load_dataset         factorial: pypsa | masterplan
5. apply_project              if tx ≠ baseline
6. apply_hydro_treatment      storage_state (primary) or dispatch_generators (sensitivity)
7. disable_extendability      freeze p_nom / s_nom
8. ensure_reactive_defaults   AC Q fill; no-op harm for DC
9. add_load_shedding          VOLL = 8000 €/MWh, explicit unmet demand
10. distribute_dispatch_for_pf  gens + storage in island capacity; gens only dispatched
11. assign_slack_and_pv
12. validate_network
13. calculate_dependent_values  after project edits
```

Each step is recorded in the case `manifest.json`.

## Factorial design

**2 generation × 2 load × 6 transmission = 24 cases.** Network physics, hydro treatment, and extendability disablement are **not** factorial factors — they apply to all cases.

| Dimension | Levels | Role |
|---|---|---|
| Generation | `pypsa` (Earth fleet) · `gem` (GEM plants, storage kept) | Sensitivity |
| Load | `pypsa` (~29.8 GW GEGIS peak) · `masterplan` (~15.2 GW national peaks) | Sensitivity |
| Transmission | `baseline` · `ci_ghana` · `ghana_togo_benin` · `nigeria_niger_benin_togo_burkina` · `clsg` · `all_upgrades` | Policy interventions |

GH–TG–BJ and CLSG are second-circuit **proxies** on corridors already present in OSM (`PROVENANCE.md`).

## Primary case

`primary_case: gen_gem__load_masterplan__tx_baseline`

This is the paper headline combination (GEM inventory + Master Plan peaks + no project). It is not a separate code path; outputs flag `is_primary_case: true` when the case id matches.

## Metric definitions

| Metric | Definition |
|---|---|
| Utilization | \(\lvert P_0\rvert / s_{\mathrm{nom}}\) on lines (and transformers analogously) |
| Congestion | loading \(> 0.85\) |
| Overload | loading \(> 1.0\) |
| Unmet demand | sum of `load_shedding_*` generator output (MW) at the snapshot |
| Interconnected load | snapshot demand on buses in the solved topology |
| Project delta | metric(project) − metric(same gen×load baseline) |

`metric_source` is `dc` when the primary solver is LPF. Dispatch reports `total_shedding_mw` and per-island `storage_cap_mw` explicitly.
