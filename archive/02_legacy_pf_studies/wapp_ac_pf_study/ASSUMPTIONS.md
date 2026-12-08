# Assumptions and unresolved inputs

See also `outputs/limitations.json` after a run and per-case `manifest.json` evidence entries.

## Documented assumptions (not silently invented)

1. **Transformer placeholders** for voltage upgrades: `x = 0.1` pu, `s_nom = 2000` MVA (same as many units already in `elec.nc`).
2. **New-tie lengths**: great-circle distance × 1.25 (PyPSA-Earth `length_factor`), not surveyed routes.
3. **Load power factor** = 0.95 when `q_set` is empty in the snapshot extract (used only if AC PF is run).
4. **Generator Q limits** = ±0.3 · `p_nom` when missing (AC only; unused by DC LPF).
5. **GEM marginal costs**: hydro/solar/onwind = 0 €/MWh; all other carriers = 50 €/MWh.
6. **GEM bus mapping**: nearest in-country bus within 150 km; unmapped units skipped and listed.
7. **Balance method**: proportional `p_set` by generator `p_nom` per island; shortfall after counting storage as capacity reserve → explicit `load_shedding_*` generators at VOLL = 8000 €/MWh (reported as unmet demand, not hidden rescaling).

## Network physics correction

OSM `num_parallel` values 3 and 6 are remapped to 1 and 2 on every case (`correct_network_physics`). After remap, `calculate_dependent_values()` refreshes \(x,r\); `s_nom` is then scaled by \(N_{\mathrm{new}}/N_{\mathrm{old}}\) because PyPSA 0.35.2 does not recompute pre-set ratings (see `model_inputs_bundle/network_params_comparison.md` §2). Intended system total is ~270 GVA, not the OSM-inflated ~711 GVA. Flow-derived / stochastic ratings are not used.

## Hydro treatment (`storage_state`)

All `storage_units` from `elec.nc` are kept. `cyclic_state_of_charge=False` and `state_of_charge_initial = 0.5 · p_nom · max_hours`. On a **single-snapshot** DC LPF the reservoir energy limit is non-binding (SOC is inert); hydro `p_nom` still counts toward island available capacity but is not auto-dispatched. Empty `storage_units` is treated as an error (hydro must not have been dropped).

## Extendability disablement

After generation, load, and project edits, `p_nom_extendable` / `s_nom_extendable` are set `False` on generators, storage units, lines, transformers, and links. GEM plants are added with `p_nom_extendable=False`. This is a fixed-injection PF study, not capacity expansion.

## Unresolved / needs better evidence

- As-built CLSG-free baseline (to model first-time CLSG interconnection rather than a second circuit).
- Surveyed lengths and conductor datasheets for new NG–NE–BJ/TG–BF ties.
- Validated transformer impedances at upgrade substations.
- Optional AC PF on the main island remains unconverged under peak injection; **DC LPF is the primary solver** (`power_flow.method: dc`) and is the basis for utilization / congestion / overload tables.
- Regeneration of `elec.nc` from the latest PyPSA-Earth commit for the user’s machine (clone helper provided; snakemake build is local).
