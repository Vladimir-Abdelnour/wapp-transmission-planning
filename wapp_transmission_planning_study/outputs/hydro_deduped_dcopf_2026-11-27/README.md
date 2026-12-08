# Hydro-deduped DC OPF

This folder is a new run. Older packages under `outputs/` were not rewritten.

## Hydro fix

GEM hydro plants that also exist as PyPSA-Earth hydro `StorageUnit`s were counted twice: once from `data/custom_powerplants.csv` and once from `model_inputs_bundle/wapp_elec.nc`. The GEM generator is removed. The storage unit is kept, with its `p_nom`, `max_hours`, and inflow series.

Match rule, in `src/generation.py`: fuel maps to carrier `hydro`, and exactly one storage unit in the same country has capacity within 0.05 MW. Distance from the GEM coordinates to that bus is stored on the row. The 50.0 km figure is used only if several storage units share the capacity. Gouina is the far site: the GEM coordinate and the storage bus differ by about 51 km, and the 140 MW Mali unit is unique.

Removed **14** GEM generators, **5,786.0 MW**. The kept storage units for those plants total **5,786.0 MW**.

| Plant removed | Country | MW removed | Storage unit kept | Bus | Site distance (km) |
|---|---|---:|---|---|---:|
| Aksombo hydroelectric plant | GH | 1,020.0 | 4 hydro | 187 | 0.61 |
| Bui hydroelectric plant | GH | 404.0 | 3 hydro | 421 | 0.43 |
| Buyo hydroelectric plant | CI | 165.0 | 11 hydro | 502 | 2.40 |
| Garafiri hydroelectric plant | GN | 80.0 | 1 hydro | 178 | 0.57 |
| Gouina hydroelectric plant | ML | 140.0 | 29 hydro | 7 | 50.49 |
| Jebba hydroelectric plant | NG | 578.0 | 7 hydro | 48 | 3.80 |
| Kainji hydroelectric plant | NG | 760.0 | 6 hydro | 26 | 0.31 |
| Kaleta hydroelectric plant | GN | 240.0 | 0 hydro | 414 | 0.67 |
| Kossou hydroelectric plant | CI | 174.0 | 9 hydro | 366 | 0.41 |
| Manantali hydroelectric plant | ML | 200.0 | 10 hydro | 232 | 0.48 |
| Shiroro hydroelectric plant | NG | 600.0 | 5 hydro | 56 | 0.51 |
| Souapiti hydroelectric plant | GN | 450.0 | 32 hydro | 414 | 3.93 |
| Soubre hydroelectric plant | CI | 275.0 | 33 hydro | 148 | 4.33 |
| Zungeru hydroelectric plant | NG | 700.0 | 34 hydro | 98 | 23.67 |

Six other hydro storage units in `wapp_elec.nc` have no GEM conventional-storage twin, so nothing was removed for them. They stay in the model at **527.6 MW**. A name is filled only when the nearest same-country hydro row in `model_inputs_bundle/pypsa_earth_powerplants.csv` is within 30 km and 1 MW. The other three stay unnamed.

| Storage unit | Name from the Earth file | Country | MW | Bus |
|---|---|---|---:|---|
| 12 hydro | Nangbeto Togo | TG | 64.764 | 227 |
| 13 hydro | Bumbuna Sierra Leone | SL | 49.363 | 470 |
| 20 hydro | Selingue Mali | ML | 43.439 | 465 |
| 30 hydro |  | CI | 112 | 148 |
| 31 hydro |  | NE | 130 | 170 |
| 14 hydro |  | SN | 128 | 242 |

Unit `31 hydro` is the one with no inflow time series. Its static inflow in `wapp_elec.nc` is 0.

Kainji is the storage unit at 760 MW. The GEM Kainji generator (760 MW) is the row removed above.

## What the OPF does with the reservoir

`config.yaml` `hydro_opf.treatment` is `reservoir_inflow`. `src/prepare.py` leaves the storage units in the network. For this one snapshot it sets `cyclic_state_of_charge` to false and `state_of_charge_initial` to 0.5 times `p_nom * max_hours` (the fraction already in config). Inflow for the snapshot `2013-03-16 18:00:00` stays on the unit.

That initial energy covers at least **210.1 hours** at `p_nom` on the smallest reservoir in this fleet (`state_of_charge_initial / (p_nom / efficiency_dispatch)`). The hourly inflow is in the energy balance and does not set the power limit. The power limit is `p_nom`. `efficiency_dispatch`, `efficiency_store`, `p_min_pu`, and `max_hours` are the values stored in `wapp_elec.nc` (dispatch efficiency 0.9, store efficiency 0, `p_min_pu` 0). One storage unit has no inflow time series; its static inflow is 0. See `reservoirs_kept.csv`.

## Network boundary

The solve is the same one used for the topology-corrected package: build the GEM / WAPP-peak case, tie the field-validated OSM islands (`topology_corrected`), then keep the connected component extracted by `extract_backbone_network` (PyPSA sub-network `"0"` after that repair). Agadez is not tied. Captive SN2 and SN5 stay off this component; their loads are zeroed by the existing topology routine and are not OPF demand.

- Paper SN0, before ties: SN0 (490 buses)
- Boundary solved: SN0 (490 buses), SN1 (1 bus), SN10 (4 buses), SN11 (4 buses), SN12 (1 bus), SN3 (1 bus), SN4 (3 buses), SN6 (1 bus), SN7 (5 buses), SN8 (5 buses), SN9 (4 buses)
- Original sub-networks not in the solve: SN13 (2 buses), SN2 (2 buses), SN5 (2 buses)

Bus lists are in `boundary_membership.csv`. Capacity below uses these same bus sets. The paper SN0 set is `sn0_bus_index` before the ties. The solved boundary is the bus set of the network passed to `n.optimize`.

## Installed capacity (MW)

Load-shedding generators are excluded. Hydro storage counts as carrier `hydro`. `delta_mw` is after minus before.

| Boundary | Carrier | Before | After | Delta |
|---|---|---:|---:|---:|
| paper_sn0 | ALL | 31,288.5 | 25,502.5 | -5,786.0 |
| paper_sn0 | gas | 16,085.4 | 16,085.4 | 0.0 |
| paper_sn0 | hydro | 12,050.2 | 6,264.2 | -5,786.0 |
| paper_sn0 | oil | 923.4 | 923.4 | 0.0 |
| paper_sn0 | onwind | 218.0 | 218.0 | 0.0 |
| paper_sn0 | other | 897.5 | 897.5 | 0.0 |
| paper_sn0 | solar | 1,114.0 | 1,114.0 | 0.0 |
| run_boundary | ALL | 31,622.7 | 25,836.7 | -5,786.0 |
| run_boundary | biomass | 32.0 | 32.0 | 0.0 |
| run_boundary | gas | 16,247.4 | 16,247.4 | 0.0 |
| run_boundary | hydro | 12,099.6 | 6,313.6 | -5,786.0 |
| run_boundary | oil | 923.4 | 923.4 | 0.0 |
| run_boundary | onwind | 218.0 | 218.0 | 0.0 |
| run_boundary | other | 897.5 | 897.5 | 0.0 |
| run_boundary | solar | 1,204.8 | 1,204.8 | 0.0 |
| whole_system | ALL | 32,030.2 | 26,244.2 | -5,786.0 |
| whole_system | biomass | 32.0 | 32.0 | 0.0 |
| whole_system | gas | 16,616.4 | 16,616.4 | 0.0 |
| whole_system | hydro | 12,099.6 | 6,313.6 | -5,786.0 |
| whole_system | oil | 923.4 | 923.4 | 0.0 |
| whole_system | onwind | 218.0 | 218.0 | 0.0 |
| whole_system | other | 927.5 | 927.5 | 0.0 |
| whole_system | solar | 1,213.3 | 1,213.3 | 0.0 |

Country and carrier detail: `capacity_by_country.csv`.

## Cases

All rows use the deduped fleet. The first seven are the WAPP peak load (`wapp_peak`: Master Plan 2018 peaks times 16/15.2). The last row keeps that fleet and replaces demand with the PyPSA-Earth snapshot in `wapp_elec.nc`. Thermal limits are `|flow| <= s_nom` except the unconstrained row, which sets `s_max_pu` to 10000.0.

Each solve has two stages (`src/min_shed.py`):

1. Minimum sum of load shedding. Shedding at a bus cannot exceed that bus's demand.
2. GEM operating cost, with total shedding held within 0.05 MW of stage 1.

Unmet demand in the table is stage 1, in MW at the snapshot, on the solved boundary. Lines above 85% and mean loading are unweighted `|p0| / s_nom` on AC lines in the stage-2 dispatch. Mean loading does not include transformers. Binding lines are stage-1 thermal duals with absolute shadow price above 0.0001. Gas dispatch is stage-2 generator output whose carrier is `gas`.

| Case | Solved load (MW) | Unmet (MW) | Lines > 85% | Mean loading | Gas (MW) | Binding lines |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 15,827.5 | 1,121.1 | 31 | 0.287 | 6,849.4 | 16 |
| unconstrained | 15,827.5 | 0.0 | 64 | 0.393 | 7,748.6 | 0 |
| ghana_togo_benin | 15,827.5 | 1,121.1 | 31 | 0.286 | 6,880.0 | 16 |
| ci_ghana | 15,827.5 | 1,123.6 | 32 | 0.292 | 6,919.2 | 16 |
| north_core | 15,827.5 | 1,111.7 | 36 | 0.273 | 6,698.0 | 9 |
| all_upgrades | 15,827.5 | 1,111.7 | 35 | 0.279 | 6,503.0 | 9 |
| all_nine_binding | 15,827.5 | 496.8 | 33 | 0.301 | 7,285.8 | 15 |
| pypsa_30gw | 29,590.1 | 13,364.0 | 57 | 0.347 | 8,731.5 | 19 |

Country splits: `unmet_by_country.csv`, `gas_by_country.csv`. Line list: `lines_above_85.csv`.

## Marginal costs

Two different cost vectors are used. Neither is a fuel-price forecast.

**Stage 1, minimum shedding.** `run_min_shed_opf` calls `apply_min_shed_costs(n, ls_cost=1.0)`. Every generator and every storage unit gets `marginal_cost = 0`. Each load-shedding generator gets `marginal_cost = 1.0`. `config.yaml` `min_shed_opf.ls_marginal_cost` is also 1.0; this call passes the literal 1.0 and does not read that key. `config.yaml` `power_flow.voll_eur_per_mwh` is 8000.0. `add_load_shedding` in `src/prepare.py` writes that number onto the shedding generators, and stage 1 replaces it with 1.0 before the solve. The 1.0 weight is a penalty for unserved energy, not a value of lost load.

**Stage 2, dispatch given that shedding total.** `restore_gem_costs` in `src/min_shed.py` reads `config.yaml`:

- `gem.marginal_cost_vre` = 0.0 €/MWh for carriers `solar`, `onwind`, `offwind`, `hydro`, `ror`, and for hydro storage units
- `gem.marginal_cost_thermal` = 50.0 €/MWh for every other carrier

Those two numbers are placeholders in the study config. They are not PyPSA technology-data medians. PyPSA's default generator `marginal_cost` is 0; the GEM step in `src/generation.py` writes the placeholders; stage 1 clears them; stage 2 writes them again. Hydro storage in `wapp_elec.nc` already has `marginal_cost` 0. `reservoir_inflow` sets it to `hydro_opf.opportunity_cost_eur_per_mwh` = 0.0 before stage 1 sets it to 0.

Load-shedding `marginal_cost` is set to 0 in stage 2. The shedding total is capped by a constraint, not by price.

Fuel strings are mapped in `src/generation.py` `_carrier_from_fuel`. The key `gas` is tested before `oil`. A GEM fuel string that contains both gas and oil is carrier `gas`.

Costs on the baseline network after stage 2 (what the cost-minimising dispatch saw):

| Component | Carrier | €/MWh | Units | Capacity (MW) |
|---|---|---:|---:|---:|
| Generator | load_shedding | 0.0 | 425 | 15,827.5 |
| Generator | onwind | 0.0 | 5 | 218.0 |
| Generator | solar | 0.0 | 60 | 1,204.8 |
| Generator | biomass | 50.0 | 1 | 32.0 |
| Generator | gas | 50.0 | 98 | 16,247.4 |
| Generator | oil | 50.0 | 12 | 923.4 |
| Generator | other | 50.0 | 12 | 897.5 |
| StorageUnit | hydro | 0.0 | 20 | 6,313.6 |

## What depends on these costs

Stage 1 does not use the 0 / 50 €/MWh split. **Total unmet demand** and **which lines have a nonzero thermal dual** come from stage 1. They move when capacity, demand, or line ratings change. They do not move because gas is priced at 50 rather than some other positive number, as long as shedding stays more expensive than every supply unit (here, 1 versus 0).

**Gas output** and the split among oil, coal, biomass, and `other` come from stage 2. Every one of those carriers has the same 50 €/MWh placeholder, so the solver has no fuel-price reason to prefer gas. The gas MW in the table is the stage-2 solution, not a unique merit order. Hydro, solar, and wind are priced at 0, so they are used before that thermal block when the network can carry them.

**Lines above 85% and mean line loading** are measured on the stage-2 flows. They can change when the equal-cost thermal split changes which side of a corridor the power comes from. They are not the binding-line list. The binding list is the stage-1 duals in `binding_lines.csv`.

## Caveats

- One hour, snapshot `2013-03-16 18:00:00`. Unmet demand is MW at that hour, not annual energy.
- No forced-outage rate and no renewable availability profile. Reservoir energy does not bind in this single hour because the initial state of charge is half of `p_nom * max_hours`.
- The ~30 GW row is the PyPSA-Earth demand already stored on that snapshot. Generation is the same deduped GEM-plus-reservoir fleet, not a 2030 build plan.
- Synthetic ties use the ratings already coded in `src/topology_corrections.py`. This run does not refit them.
- The nine-line case is the seven OSM circuits in `data/wapp_binding_relief_projects.yaml` (`surveyed_binding`) plus a second circuit on `tie_sn3_102_295` and `tie_sn10_337_51`, which is the same set as the earlier binding-relief package.
