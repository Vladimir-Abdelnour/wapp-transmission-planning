# Transmission planning for the West African Power Pool

This repository is a reproducible DC power-flow study of the interconnected West African Power Pool (WAPP). It tests one representative peak hour: how much demand the grid can serve, which corridors are heavily loaded, and how three regional reinforcements change that result.

The electrical model starts from a PyPSA-Earth network. Generation is replaced with a February 2025 Global Energy Monitor plant list. Country demand is scaled to the 2018 ECOWAS/WAPP Master Plan, then to a regional total of about 16 GW. A second demand case keeps the PyPSA-Earth spatial pattern at about 30 GW, so the same reinforcements can be read under a much tighter system.

The study code is released under the [MIT License](LICENSE). Datasets keep the terms of their publishers. See [NOTICE.md](NOTICE.md).

## What the cases measure

Each case is a two-stage direct-current optimal power flow on a single hour.

1. Serve as much load as the line and transformer ratings allow. Supply is free at this stage, so the result is minimum load shedding, measured in MW.
2. Hold that shedding fixed and dispatch the fleet with placeholder costs: 0 €/MWh for hydro, solar, and wind, and 50 €/MWh for other plant. Line colours on the maps use these flows.

Congestion means a branch loaded above 85% of its thermal rating. A branch is called overloaded above 100.5% of rating. Mean loading is the average of |flow| / rating across branches in the solved network.

The solved network is the interconnected system. A small amount of load sits outside that boundary and is reported separately. It is not counted as shedding.

The timestamp stored in the network file is `2013-03-16 18:00`. Treat it as a representative peak hour for the 2018 planning horizon, not as a historical reconstruction of that evening.

## Read the results here

Start with the 1 December 2026 figures and the comparison table:

`wapp_transmission_planning_study/outputs/figure_revision_2026-12-01/`

| | WAPP peak, about 16 GW | PyPSA demand, about 30 GW |
|---|---:|---:|
| Load inside the solved network | 15,828 MW | 29,590 MW |
| Load outside the solved network | 27 MW | 26 MW |
| Unmet demand, baseline | 1,121 MW | 13,364 MW |
| Unmet demand avoided by North Core | 9 MW | 894 MW |
| Mean line loading, baseline | 28% | 35% |
| Branches above 85%, baseline | 33 | 56 |

At the 16 GW peak, Côte d'Ivoire–Ghana and Ghana–Togo–Benin do not reduce unmet demand. North Core avoids about 9 MW. The combined case matches North Core, because the other two projects do not add further relief on this hour. Mean loading stays near 28%, while 33 to 36 branches remain above 85%. The stress is local. Most of the grid is lightly loaded.

Under the 30 GW demand pattern, the same North Core reinforcement avoids about 894 MW of unmet demand. Applying all three projects together avoids 862 MW, slightly less than North Core alone. Côte d'Ivoire–Ghana and Ghana–Togo–Benin still leave unmet demand at the baseline level.

The Côte d'Ivoire–Liberia–Sierra Leone–Guinea (CLSG) circuits are already in the reference network at 225 kV. They are not built again and they are not removed. The scenario set is baseline, Côte d'Ivoire–Ghana, Ghana–Togo–Benin, North Core, and those three together.

Maps use blue at or below 85% of rating, amber from 85% through 100%, and purple for a circuit that the scenario adds or reinforces. Captions are in `CAPTIONS.md` in the same folder. The underlying numbers are in `tables/`.

The workbook and plant-level hydro notes for the same fleet are in `wapp_transmission_planning_study/outputs/hydro_deduped_dcopf_2026-11-27/`. Fourteen GEM hydro units, 5,786 MW, were removed there because the same plants were already present as PyPSA-Earth hydro storage. The storage units were kept.

## How the network was prepared

The base file is `model_inputs_bundle/wapp_elec.nc`.

- **Demand.** Master Plan country totals are in `model_inputs_bundle/national_peak_mw.yaml` and sum to 15,348 MW. Within each country, the PyPSA-Earth bus shares are kept. The WAPP-peak case then multiplies every bus by 16.0 / 15.2.
- **Generation.** Ordinary generators are replaced by `model_inputs_bundle/custom_powerplants.csv` (215 units, 25,793 MW). Each plant is assigned to the nearest in-country bus within 150 km. Hydro, solar, and wind are given a zero marginal cost. Other mapped plant is given 50 €/MWh.
- **Ratings.** OpenStreetMap circuit counts of 3 and 6 on a sample of lines are corrected to 1 and 2, and the thermal ratings are rescaled. The audit table is `model_inputs_bundle/num_parallel_osm_check.csv`.
- **Projects.** Corridor definitions, voltages, and the statement of what each project represents are in `wapp_transmission_planning_study/data/wapp_projects.yaml`. Ghana–Togo–Benin and CLSG are reinforcements of corridors that already exist. They describe a second circuit, not the benefit of building the interconnection for the first time. Transformer reactance of 0.1 pu and a 2,000 MVA transformer rating, where a voltage upgrade needs them, are placeholders.

A file-by-file account of the inputs is in [model_inputs_bundle/README.md](model_inputs_bundle/README.md). Methods are in [wapp_transmission_planning_study/STUDY_ARCHITECTURE.md](wapp_transmission_planning_study/STUDY_ARCHITECTURE.md).

## Repository layout

| Path | Contents |
|---|---|
| `wapp_transmission_planning_study/` | Current study: code, configuration, and results |
| `wapp_transmission_planning_study/src/` | Network preparation, power flow, and maps |
| `wapp_transmission_planning_study/scripts/` | Commands that rebuild each results package |
| `wapp_transmission_planning_study/outputs/figure_revision_2026-12-01/` | Figures and comparison tables from 1 December 2026 |
| `wapp_transmission_planning_study/outputs/hydro_deduped_dcopf_2026-11-27/` | Hydro-deduplicated cases and `RESULTS_FOR_TAM.xlsx` |
| `wapp_transmission_planning_study/docs/TIMELINE.md` | Order of the published runs |
| `model_inputs_bundle/` | Base network and the tables used to modify it |
| `archive/` | Earlier power-flow packages, kept so later numbers can be traced |

Later runs write a new folder under `outputs/`. They do not overwrite an earlier package.

## Reproduce the cases

Python 3.12 is the version this study was run with.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt

cd wapp_transmission_planning_study
python scripts/run_hydro_deduped_dcopf.py
python scripts/run_figure_revision_2026_12_01.py
```

The first command rebuilds the hydro-deduplicated cases. The second redraws the December figures from that fleet. Both read `model_inputs_bundle/wapp_elec.nc`. The solver is HiGHS.

Earlier dual-load packages, the fixed-injection power flow, the minimum-shedding layer, and the N-1 screen have their own commands in [wapp_transmission_planning_study/README.md](wapp_transmission_planning_study/README.md).

## Scope

These cases describe transfer capability and thermal loading on one hour. They do not dispatch a full year, commit units, hold reserves, or solve voltage and reactive power. Shedding of about 1,121 MW at the 16 GW peak is unmet demand on the interconnected network after redispatch. It is a transmission result for this fleet and these ratings.

Placeholder fuel costs are there so that stage 2 has a unique dispatch. They are not a production-cost forecast. A project that leaves unmet demand unchanged can still move which branches sit above 85%. The comparison tables report both quantities.

## License and data

Study code and the guides in this repository: [MIT License](LICENSE), copyright 2026 Vladimir Abdelnour.

The network, plant list, national peaks, and basemap come from PyPSA-Earth, OpenStreetMap, Global Energy Monitor, the ECOWAS/WAPP Master Plan, and Natural Earth. Their terms are collected in [NOTICE.md](NOTICE.md). Cite those sources when you reuse the inputs. Cite *West African Power Trade Outlook* (Power Africa Senior Advisors Group Programme Report) when you use its interconnector transfer capacities. The source list is in [archive/01_references/README.md](archive/01_references/README.md).
