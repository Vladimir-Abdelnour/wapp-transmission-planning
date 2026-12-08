# Problem I — WAPP satellite topology correction

## Headline

Field validation shows **11 of 13 satellites are real transmission nodes disconnected in OSM**, not genuine electrical islands. Topology correction (Case 1) removes **750 MW** of artificial shedding (775 → 25 MW). Only Agadez (SN13) remains a real non-WAPP island (25 MW in Case 1; 0 MW in Case 2 with SONICHAR). **SN6 (Sokodé) and SN7 (Freetown Powership) must remain in the interconnected system.** SN2 (ALSCON) and SN5 (Badaguichiri) stay excluded as captive industrial.

## Cases

| Case | Name | Purpose | PyPSA sub-networks | Graph components (lines+tx) | Satellite shed MW |
|-----:|------|---------|--------------------:|----------------------------:|------------------:|
| 0 | `as_built` | Document the OSM bug (Tam-identical topology) | 14 | 14 | 775.4 |
| 1 | `topology_corrected` | Field-validated ties; exclude SN2/SN5 stats; SN13 isolated | 4 | 4 | 25.2 |
| 2 | `topology_spatial_qa` | Case 1 + SN3/SN10 load spread + gen QA | 4 | 4 | 0.0 |

WAPP-connected scope after Case 1: **1 backbone + SN13 isolated + SN2/SN5 captive pockets** (4 PyPSA sub-networks). Interconnected-scope shedding (captives excluded): **25.2 MW** (essentially SN13 = 25.2 MW).

## Method (not centroid-to-nearest-SN0)

Problem B’s `nearest_sn0_bus` is a **centroid** heuristic and overstates gap length on multi-bus islands (SN7 “64 km” is the cluster centroid; the real OSM gap is ~6 km at bus 470). This patch:

1. Uses **one synthetic branch per satellite** on the shortest **same-voltage, same-country** bus pair between the island and the growing backbone.
2. Prefers named field-validation anchors (e.g. SN11→bus 505, SN6→bus 217) when they exist and match voltage; otherwise logs a warning and falls back to Problem B `nearest_sn0_bus`.
3. Sets length = haversine × routing factor (1.20 <20 km, 1.25 20–80 km, 1.30 longer).
4. Sets `s_nom` from the median of existing same-voltage lines in-country (not a blank 500 MVA placeholder unless no analogue exists).
5. **Never ties SN13 (Agadez / Zone Nord) to SN0.**
6. Does **not** add a 160 km Freetown–inland corridor for SN7: Kingtom (bus 254) has no SN0 neighbour within 5 km; the cluster is already internally wired, and the missing OSM edge is the 161 kV hop 470–13.

Tie order: SN3, SN10, SN11, SN1, SN6, SN7, SN4, SN9, SN12, SN8.

## Component checks

| Check | Case 0 | Case 1 | Case 2 |
|-------|--------|--------|--------|
| `n_sub_networks` | 14 | 4 | 4 |
| SN6 bus 223 on backbone | False | True | True |
| SN7 buses 254/471 on backbone | False | True | True |
| SN13 still isolated | True | True | True |
| SN2/SN5 not on backbone | — | True | True |

## Original-SN shedding before / after

|   sn |   n_buses_c0 |   load_mw_c0 |   gen_mw_c0 |   shed_mw_c0 | on_backbone_c0   |   current_sub_network_c0 |   n_buses_c1 |   load_mw_c1 |   gen_mw_c1 |   shed_mw_c1 | on_backbone_c1   |   current_sub_network_c1 |   load_mw_c2 |   gen_mw_c2 |   shed_mw_c2 | on_backbone_c2   |
|-----:|-------------:|-------------:|------------:|-------------:|:-----------------|-------------------------:|-------------:|-------------:|------------:|-------------:|:-----------------|-------------------------:|-------------:|------------:|-------------:|:-----------------|
|    0 |          490 |    14080.9   |     25024.3 |        0     | True             |                        0 |          490 |    14080.9   |     25024.3 |        0     | True             |                        0 |    14363.1   |    25074.3  |            0 | True             |
|    1 |            1 |       31.867 |         0   |       31.867 | False            |                        1 |            1 |       31.867 |         0   |        0     | True             |                        0 |       31.867 |        0    |            0 | True             |
|    2 |            2 |      148.946 |       369   |        0     | False            |                        2 |            2 |        0     |       369   |        0     | False            |                        1 |        0     |      369    |            0 | False            |
|    3 |            1 |      295.465 |         0   |      295.465 | False            |                        3 |            1 |      295.465 |         0   |        0     | True             |                        0 |       13.252 |        0    |            0 | True             |
|    4 |            3 |       93.866 |         0   |       93.866 | False            |                        4 |            3 |       93.866 |         0   |        0     | True             |                        0 |       93.866 |        0    |            0 | True             |
|    5 |            2 |       31.727 |        38.5 |        0     | False            |                        5 |            2 |        0     |        38.5 |        0     | False            |                        2 |        0     |       38.5  |            0 | False            |
|    6 |            1 |       28.562 |        50   |        0     | False            |                        6 |            1 |       28.562 |        50   |        0     | True             |                        0 |       28.562 |        0    |            0 | True             |
|    7 |            5 |      156.449 |       214.8 |        0     | False            |                        7 |            5 |      156.449 |       214.8 |        0     | True             |                        0 |      156.449 |      214.8  |            0 | True             |
|    8 |            5 |       33.131 |         0   |       33.131 | False            |                        8 |            5 |       33.131 |         0   |        0     | True             |                        0 |       33.131 |       24    |            0 | True             |
|    9 |            4 |       82.13  |         0   |       82.13  | False            |                        9 |            4 |       82.13  |         0   |        0     | True             |                        0 |       82.13  |        0    |            0 | True             |
|   10 |            4 |      188.109 |        20   |      168.109 | False            |                       10 |            4 |      188.109 |        20   |        0     | True             |                        0 |      188.109 |        0    |            0 | True             |
|   11 |            4 |       42.011 |         0   |       42.011 | False            |                       11 |            4 |       42.011 |         0   |        0     | True             |                        0 |       42.011 |       50.22 |            0 | True             |
|   12 |            1 |        3.663 |         0   |        3.663 | False            |                       12 |            1 |        3.663 |         0   |        0     | True             |                        0 |        3.663 |        0    |            0 | True             |
|   13 |            2 |       25.181 |         0   |       25.181 | False            |                       13 |            2 |       25.181 |         0   |       25.181 | False            |                        3 |       25.181 |       37.6  |            0 | False            |

_`on_backbone` uses the component that contains original SN0 buses. Shedding is the island-floor `load_shedding_*` p_set after `distribute_dispatch_for_pf` (same identity as Problems B/G, not OPF)._

## Synthetic ties (Case 1 / 2)

|   sn | site                                     | line_id          | branch_kind   |   bus_a |   bus_b |   v_nom |   v_nom_a |   v_nom_b |   haversine_km |   routing_factor |   length_km |   s_nom_mva | s_nom_source                            | line_type                   | source           | confidence   | merged_into_backbone   |   n_sub_networks_after_tie | note                                                                                                                                                                                                                         |
|-----:|:-----------------------------------------|:-----------------|:--------------|--------:|--------:|--------:|----------:|----------:|---------------:|-----------------:|------------:|------------:|:----------------------------------------|:----------------------------|:-----------------|:-------------|:-----------------------|---------------------------:|:-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
|    3 | Iseyin 132/33 kV, Oyo                    | tie_sn3_102_295  | line          |     102 |     295 |     132 |       132 |       132 |       65.9633  |             1.25 |    82.4541  |     147.467 | median_same_voltage_in_country_or_class | 243-AL1/39-ST1A 20.0        | field_validation | medium       | True                   |                         13 | Same-voltage Ibadan/Iwo 132 kV bus 295 preferred over Problem B 330 kV bus 480 (63 km, would need a transformer).                                                                                                            |
|   10 | Amuwo-Odofin / Ojo, Lagos                | tie_sn10_337_51  | line          |     337 |      51 |     132 |       132 |       132 |        7.0682  |             1.2  |     8.48184 |     147.467 | median_same_voltage_in_country_or_class | 243-AL1/39-ST1A 20.0        | field_validation | high         | True                   |                         12 | Min-gap 132 kV pair 337–51 (~7.1 km); internal lines merge 336–339.                                                                                                                                                          |
|   11 | Abrobakro / Bonoua–Ayamé, Côte d'Ivoire  | tie_sn11_380_505 | line          |     380 |     505 |      90 |        90 |        90 |       14.663   |             1.2  |    17.5956  |     100.546 | median_same_voltage_in_country_or_class | 243-AL1/39-ST1A 20.0        | field_validation | high         | True                   |                         11 | Named SN0 anchor 505 (field/Problem B). Closest SN11 bus is 380 (~15 km, same 90 kV); centroid 6 km was a centroid artefact.                                                                                                 |
|    1 | Botota CLSG 225 kV, Liberia              | tie_sn1_23_22    | line          |      23 |      22 |     225 |       225 |       225 |      105.251   |             1.3  |   136.827   |     502.728 | median_same_voltage_in_country_or_class | Al/St 240/40 2-bundle 220.0 | field_validation | medium       | True                   |                         10 | CLSG Yekepa–Botota–Buchanan chain. Single 225 kV OSM gap; centroid nearest SN0 (bus 22 @ 105 km) matches min-gap pair.                                                                                                       |
|    6 | Sokodé CEB 161 kV (not Blitta mini-grid) | tie_sn6_223_217  | line          |     223 |     217 |     161 |       161 |       161 |       55.4152  |             1.25 |    69.269   |     179.865 | median_same_voltage_in_country_or_class | 243-AL1/39-ST1A 20.0        | field_validation | high         | True                   |                          9 | Sokodé is a CEB 161 kV node. Tie 223–217 (Kara/CEB backbone). Sheikh Mohamed solar is relocated in Case 2, not here.                                                                                                         |
|    7 | Freetown / Kingtom Karpowership cluster  | tie_sn7_470_13   | line          |     470 |      13 |     161 |       161 |       161 |        6.11425 |             1.2  |     7.3371  |     179.865 | median_same_voltage_in_country_or_class | 243-AL1/39-ST1A 20.0        | field_validation | high         | True                   |                          8 | No SN0 bus within 5 km of Kingtom (bus 254). The cluster is already internally connected; the OSM gap is ~6 km at 161 kV between bus 470 and SN0 bus 13 (Bumbuna side). A 160 km Freetown–inland fake corridor is not added. |
|    4 | Ibadan–Iwo–Ede/Osogbo corridor           | tie_sn4_492_292  | line          |     492 |     292 |     132 |       132 |       132 |        5.58788 |             1.2  |     6.70546 |     147.467 | median_same_voltage_in_country_or_class | 243-AL1/39-ST1A 20.0        | field_validation | high         | True                   |                          7 | Min-gap 132 kV pair 492–292 (~5.6 km), not centroid bus 291 @ 21 km.                                                                                                                                                         |
|    9 | Gombe/Yobe, Ashaka–Potiskum corridor     | tie_sn9_485_477  | line          |     485 |     477 |     132 |       132 |       132 |        8.74487 |             1.2  |    10.4938  |     147.467 | median_same_voltage_in_country_or_class | 243-AL1/39-ST1A 20.0        | field_validation | high         | True                   |                          6 | Min-gap 132 kV pair 485–477 (~8.7 km). Do not attach Dadin Kowa HPP.                                                                                                                                                         |
|   12 | Hiré / Divo–Taabo, Côte d'Ivoire         | tie_sn12_386_400 | line          |     386 |     400 |      90 |        90 |        90 |        9.10825 |             1.2  |    10.9299  |     100.546 | median_same_voltage_in_country_or_class | 243-AL1/39-ST1A 20.0        | field_validation | high         | True                   |                          5 | Orphan 90 kV bus; do not drop the 4 MW load.                                                                                                                                                                                 |
|    8 | Barkin Ladi / Riyom, Plateau             | tie_sn8_303_290  | line          |     303 |     290 |     132 |       132 |       132 |        7.09158 |             1.2  |     8.50989 |     147.467 | median_same_voltage_in_country_or_class | 243-AL1/39-ST1A 20.0        | field_validation | high         | True                   |                          4 | Min-gap 132 kV pair 303–290 (~7.1 km), not centroid @ 37 km.                                                                                                                                                                 |

## Shedding delta (as_built → topology_corrected)

|   sn |   shed_mw_as_built |   shed_mw_corrected |   delta_mw | on_backbone_corrected   |
|-----:|-------------------:|--------------------:|-----------:|:------------------------|
|    0 |              0     |               0     |      0     | True                    |
|    1 |             31.867 |               0     |     31.867 | True                    |
|    2 |              0     |               0     |      0     | False                   |
|    3 |            295.465 |               0     |    295.465 | True                    |
|    4 |             93.866 |               0     |     93.866 | True                    |
|    5 |              0     |               0     |      0     | False                   |
|    6 |              0     |               0     |      0     | True                    |
|    7 |              0     |               0     |      0     | True                    |
|    8 |             33.131 |               0     |     33.131 | True                    |
|    9 |             82.13  |               0     |     82.13  | True                    |
|   10 |            168.109 |               0     |    168.109 | True                    |
|   11 |             42.011 |               0     |     42.011 | True                    |
|   12 |              3.663 |               0     |      3.663 | True                    |
|   13 |             25.181 |              25.181 |      0     | False                   |

## Excluded captives (SN2, SN5)

|   sn |   n_buses | buses   |   load_mw_zeroed |   gen_mw_retained | action                     | reason                                           |
|-----:|----------:|:--------|-----------------:|------------------:|:---------------------------|:-------------------------------------------------|
|    2 |         2 | 81;96   |          148.946 |             369   | zero_loads_keep_buses_gens | ALSCON captive smelter (grid ties incomplete)    |
|    5 |         2 | 164;165 |           31.727 |              38.5 | zero_loads_keep_buses_gens | Badaguichiri cement captive (future export only) |

Loads on these pockets are zeroed for interconnected statistics; buses, lines, and generators remain for a future-tie sensitivity. They are **not** deleted.

## Generator relocation / restore (Case 2)

| generator                                        | action               | from_bus                                        |   to_bus |   p_nom_mw |   distance_km | status                    | reason                                                                                                                   |
|:-------------------------------------------------|:---------------------|:------------------------------------------------|---------:|-----------:|--------------:|:--------------------------|:-------------------------------------------------------------------------------------------------------------------------|
| gem_178_Sheikh_Mohamed_Bin_Zayed_solar_farm      | relocate             | 223                                             |      460 |      30    |         88.87 | operating_mislocated      | GEM snapped Sheikh Mohamed (Blitta (8.3078, 1.0103)) onto Sokodé bus 223; nearest_original_sn0_tg_bus_no_bus_within_15km |
| gem_179_Sheikh_Mohamed_Bin_Zayed_solar_farm      | relocate             | 223                                             |      460 |      20    |         88.87 | operating_mislocated      | GEM snapped Sheikh Mohamed (Blitta (8.3078, 1.0103)) onto Sokodé bus 223; nearest_original_sn0_tg_bus_no_bus_within_15km |
| gem_168_Snake_Island_Integrated_Free_Zone_solar_ | zero_p_nom           | 339                                             |      339 |      20    |          0    | proposed_not_operating    | Snake Island / Amuwo IPP-class solar treated as non-operating in Case 2                                                  |
| restored_Ayame_I_II_hydro                        | restore_native_hydro | native:16 hydro @ 369 (dropped by GEM)          |      369 |      50.22 |          3.42 | operating_restored        | Native elec.nc has 50.22 MW ror hydro on bus 369 (Ayamé I+II); GEM omitted it                                            |
| optional_nesco_plateau_hydro                     | add_optional         |                                                 |      303 |      24    |          0    | optional_field_suggestion | NESCO Plateau hydro ~20–26 MW (midpoint 24 MW); not in GEM extract                                                       |
| optional_sonichar_zone_nord                      | add_optional         | native C49 coal 37.60 MW @ 407 (dropped by GEM) |      407 |      37.6  |          0    | optional_zone_nord_only   | SONICHAR / Anou Araren ~37.6 MW restored on SN13; must not connect to SN0                                                |

## Load redistribution (Case 2)

| rule                      |   from_bus |   to_bus |   to_load_id |   mw_moved |   neighbor_distance_km |   neighbor_load_before_mw |   keep_mw |   excess_mw | method                                    |
|:--------------------------|-----------:|---------:|-------------:|-----------:|-----------------------:|--------------------------:|----------:|------------:|:------------------------------------------|
| sn3_iseyin_cap_and_spread |        102 |      480 |          480 |     19.718 |                  63.31 |                     7.685 |   nan     |     nan     | nan                                       |
| sn3_iseyin_cap_and_spread |        102 |      291 |          291 |     20.542 |                  64.87 |                     8.006 |   nan     |     nan     | nan                                       |
| sn3_iseyin_cap_and_spread |        102 |      295 |          295 |     34     |                  65.96 |                    13.252 |   nan     |     nan     | nan                                       |
| sn3_iseyin_cap_and_spread |        102 |       77 |           77 |    106.206 |                  71.23 |                    41.394 |   nan     |     nan     | nan                                       |
| sn3_iseyin_cap_and_spread |        102 |      292 |          292 |    101.747 |                  95.25 |                    39.656 |   nan     |     nan     | nan                                       |
| sn3_iseyin_cap_and_spread |        102 |      102 |          102 |   -282.213 |                   0    |                   295.465 |    13.252 |     282.213 | median of 5 nearest NG backbone bus loads |
| sn10_equal_split_bus336   |        336 |      336 |          336 |    -92.219 |                   0    |                   122.959 |   nan     |     nan     | nan                                       |
| sn10_equal_split_bus336   |        336 |      337 |          337 |     30.74  |                  37.39 |                   nan     |   nan     |     nan     | nan                                       |
| sn10_equal_split_bus336   |        336 |      338 |          338 |     30.74  |                  17.19 |                   nan     |   nan     |     nan     | nan                                       |
| sn10_equal_split_bus336   |        336 |      339 |          339 |     30.74  |                  25.86 |                   nan     |   nan     |     nan     | nan                                       |

## Interpretation for Tam

- The **775 MW** figure is real *as a graph identity* (isolated load, no local gen, no slack → shed). It is **not** real WAPP unserved energy.
- Correcting OSM false islands leaves **Agadez / SONICHAR Zone Nord (SN13)** as the only genuine isolated regional grid.
- SN6 is **Sokodé CEB 161 kV**, not the Blitta mini-grid. SN7 is **Kingtom Powership on a private lead into the SL 161 kV cluster**, not a captive island.
- SN2 (ALSCON) and SN5 (Badaguichiri) stay out of interconnected totals.
- This analysis layer does **not** change the default PIDA ranking. Enabling Case 1 as the study primary requires explicit sign-off (and a full layer 2–4 rerun).

## Opt-in min-shed OPF

Not run. Pass `--run-opf` to solve a min-shed DC OPF on the Case 1 graph (leaves `run_layer3_min_shed_opf.py` defaults untouched).

```bash
python scripts/analysis_tam_review/problem_i_topology_correction.py --run-opf
```

## Warnings

_None._
