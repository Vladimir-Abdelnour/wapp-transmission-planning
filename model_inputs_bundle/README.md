# WAPP model input and assumption bundle

This folder gathers the principal files that define or document the technical inputs used in the WAPP transmission study. It is intended as a readable inventory, not as a replacement for the original directory structure: the current analysis code still points to the original locations.

## Start here

For the corrected Scenario B workflow, the four most important editable inputs are:

1. `national_peak_mw.yaml` — national peak-demand totals.
2. `custom_powerplants.csv` — replacement generator inventory and capacities.
3. `wapp_projects.yaml` — definitions of the four transmission interventions.
4. `study_config.py` — scalar modeling and reporting assumptions.

The principal baseline model is `wapp_elec.nc`. The remaining files document or expose upstream PyPSA-Earth inputs, spatial data, renewable profiles, and the evidence used for selected corrections.

## How the paper describes the model

The paper, *Transmission Planning and Development for the West African Power Pool (WAPP)*, describes a DC power-flow capacity analysis of a representative peak-demand condition. Its technical outputs are mean line utilization, the share of lines above 85% of rated capacity (congestion), overloaded lines, and interconnected load. It explicitly does not represent a full SCED or SCUC study.

The paper says that three major classes of default PyPSA-Earth inputs were adjusted:

- **Generation:** the paper contrasts a 24,102 MW WRI/GPPD-derived PyPSA-Earth total with 30,572 MW reported by WAPP members and says the latter was statistically assigned to generator buses using the Sadeghian et al. method.
- **Transmission parameters:** it says default voltage-based impedance and ampacity assumptions were replaced or adjusted using empirical/statistical relationships, including stochastic assignment of power-flow and gauge factors.
- **Demand:** it reports a PyPSA-Earth estimated system peak of 30,059 MW and treats one peak condition as a snapshot for DC power flow.

The current corrected code does not reproduce all those statements literally. The differences are identified below so that paper-era assumptions are not confused with the current implementation.

## File-by-file guide

### Direct inputs to the current corrected analysis

#### `wapp_elec.nc`

The PyPSA-Earth WAPP network loaded as the corrected baseline. This NetCDF file is the consolidated electrical model: buses, loads, generators, storage units, lines, transformers, carriers, component parameters, and time-dependent values. It is therefore the most important single technical input.

The corrected workflow loads this file, selects the peak snapshot, reallocates demand where enabled, applies circuit-count corrections, and then applies project definitions. Many upstream assumptions are already embedded in this file, so changing a copied CSV does not automatically change the network.

Original location: `pypsa-earth-outputs/wapp-v3/networks/elec.nc`.

#### `national_peak_mw.yaml`

Country-level peak-demand targets taken from the 2018 WAPP/ECOWAS Revised Master Plan, Volume 1, Table 1. The values total **15,348 MW**, including Gambia. Gambia may be absent from the WAPP network extract.

In the corrected workflow, each country's PyPSA-Earth bus loads are multiplied by a common country-specific scale factor so that their sum matches the reported national peak. The spatial distribution *within* each country is preserved from PyPSA-Earth.

This differs from the paper's description of a 30,059 MW PyPSA-Earth system peak. It also uses “potential demand,” which includes served load, unserved demand, and self-generation according to the Master Plan. It should not be interpreted as metered coincident regional demand without further validation.

#### `custom_powerplants.csv`

The Scenario B generator inventory derived from the February 2025 Global Energy Monitor Global Integrated Power Tracker. It contains 215 WAPP-area records totaling 25,793.3 MW according to `data_provenance.json`, with plant name, fuel, technology, capacity, country, commissioning information, and coordinates.

The current implementation removes ordinary generators from `wapp_elec.nc`, retains storage units, and assigns these plants to the nearest in-country bus within 150 km. Units that cannot be assigned are skipped. The code assigns zero marginal cost to hydro, solar, and onshore wind and 50 €/MWh to other mapped generators.

This is **not the same method stated in the paper**. The paper says 30,572 MW of actual installed capacity was statistically assigned using Sadeghian et al.; the present file instead provides a 25,793.3 MW plant-level GEM inventory assigned geographically. Results should identify which implementation they use.

#### `wapp_projects.yaml`

The explicit definitions of the four AUDA-NEPAD/PIDA corridor cases and the combined case. It records project names, source URLs, represented intervention, corridor, line and bus identifiers, voltage, conductor type, parallel-circuit factors, transformer assumptions, and explanatory caveats.

The modeled cases are:

- Côte d'Ivoire–Ghana 225-to-330 kV voltage upgrade.
- Ghana–Togo–Benin second-circuit reinforcement on an already represented 330 kV corridor.
- Nigeria–Niger–Benin/Togo–Burkina Faso mixed uprate plus two new ties.
- CLSG second-circuit reinforcement on an already represented 225 kV corridor.
- A combined case applying all four interventions.

Two interpretation warnings are critical. Ghana–Togo–Benin and CLSG are reinforcement proxies because those corridors already exist in the baseline network; they do not estimate the benefit of first constructing those interconnections. Also, the 0.1 p.u. transformer reactance and 2,000 MVA transformer rating used in voltage-upgrade cases are explicitly labeled as unsourced placeholders.

#### `study_config.py`

A snapshot of the Python configuration containing assumptions that are not stored in data tables. Important settings include:

- Peak snapshot: `2013-03-16 18:00:00`.
- Demand reallocation enabled.
- Value of lost load: 8,000 €/MWh.
- Operational security margin: 70% of nominal line and transformer capacity.
- Congestion/utilization diagnostics use thermal `s_nom` as the denominator.
- Binding threshold: 99.9% of the enforced operational limit.
- Minimum reportable change in shedding: 50 MW.
- Central hydro treatment: storage state with initial state of charge at 50%.
- Hydro opportunity-cost sensitivity: 25 €/MWh.
- Solver: HiGHS.
- Scenario B-prime availability assumption, implemented elsewhere: 20% of generators forced out and remaining units randomly derated to 10%, 30%, 50%, 70%, or 90% availability.

The paper's headline congestion definition remains loading above 85% of rated capacity. The 70% security margin is a separate operational constraint used by the corrected OPF workflow.

### Correction evidence and provenance

#### `num_parallel_osm_check.csv`

A ten-record audit table for suspicious OpenStreetMap-derived circuit counts. It documents line IDs, endpoints, voltage, length, original and corrected parallel counts, and midpoint coordinates. The current correction maps `num_parallel = 3` to 1 and `6` to 2, then recalculates dependent electrical values.

The notes state that the Overpass spot check was deferred, so this is evidence and a reproducibility aid, not complete independent validation of every correction.

#### `data_provenance.json`

Retrieval metadata, source URLs, SHA-256 hashes for the WAPP Master Plan and GEM workbook, the path of the circuit-count check, and summary statistics for the custom power-plant extract. This file documents lineage; it does not directly modify the network.

### Upstream PyPSA-Earth tabular inputs

#### `pypsa_earth_powerplants.csv`

The Africa-wide upstream power-plant table used in the PyPSA-Earth build represented here. It contains plant identity, fuel, technology, capacity, dates, coordinates, source identifiers, and assigned bus. It reflects the original PyPSA-Earth generation basis, not the corrected Scenario B replacement inventory.

The paper associates the default generation input with the WRI Global Power Plant Database. Use `custom_powerplants.csv`, not this file, when describing the current Scenario B generator correction.

#### `pypsa_earth_costs.csv`

Technology-data assumptions such as capital cost, fixed and variable operating cost, efficiency, lifetime, fuel cost, and emissions, with units and citations. Cost values may be inherited into a built network, but this CSV is not read directly by the present analysis scripts.

The paper frames its technical exercise primarily as capacity/power-flow analysis rather than a fully validated production-cost study. Cost-based OPF conclusions remain sensitive to missing, zero, default, and manually assigned marginal costs.

#### `pypsa_earth_demand_profiles.csv`

An Africa-wide hourly demand table with timestamps as rows and modeled demand nodes as columns. It supplies upstream temporal load shapes during PyPSA-Earth construction.

This file is very large and is **not read directly by the current corrected workflow**. The relevant load time series is already embedded in `wapp_elec.nc`; the workflow then selects one peak snapshot and rescales country totals using `national_peak_mw.yaml`.

### Load and network geography

#### `africa-loads.geojson`

A convenient geospatial export of African modeled loads. It is useful for mapping and checking load locations, but it is not the authoritative runtime load input for the corrected workflow. Runtime loads come from `wapp_elec.nc` and are adjusted using `national_peak_mw.yaml`.

#### `all_clean_lines.geojson`

The cleaned Africa-wide OpenStreetMap transmission-line geometry used upstream when building the PyPSA-Earth network. It supports inspection of routes, voltage tags, and line geometry. It is not read directly by the corrected analysis.

#### `all_clean_substations.geojson`

The cleaned Africa-wide OpenStreetMap substation geometry used upstream to construct buses and network topology. It is useful for checking geographic assignments and corridor endpoints, but is not a direct current runtime input.

#### `country_shapes.geojson`

Country boundary shapes used upstream for spatial filtering, country attribution, and map construction. It does not define electrical behavior.

### Renewable availability resources

#### `profile_solar.nc`

Africa-wide solar availability profiles produced upstream from weather and spatial-resource modeling. These profiles normally constrain time-varying renewable output in PyPSA-Earth.

#### `profile_onwind.nc`

Africa-wide onshore-wind availability profiles produced upstream. Like the solar profile, it is primarily a build-stage resource and is not read directly by the current one-snapshot corrected workflow.

#### `profile_hydro.nc`

Africa-wide hydro inflow/availability information produced upstream. The current study also imposes separate hydro operational assumptions through `study_config.py`; therefore the upstream profile and the study's single-snapshot hydro treatment should not be conflated.

## Paper-to-input crosswalk

| Paper concept | File(s) in this bundle | Current interpretation |
|---|---|---|
| Representative peak demand | `wapp_elec.nc`, `national_peak_mw.yaml`, `pypsa_earth_demand_profiles.csv` | Network time series are reduced to one snapshot; country totals are then rescaled to 2018 Master Plan potential peaks. |
| Installed generation | `wapp_elec.nc`, `pypsa_earth_powerplants.csv`, `custom_powerplants.csv` | Scenario A preserves its NetCDF generation; Scenario B replaces ordinary generators with the GEM extract. This differs from the paper's stated 30,572 MW statistical assignment. |
| Generator dispatch/availability | `wapp_elec.nc`, `study_config.py` | Scenario B initially dispatches in proportion to nominal capacity and balances to load; B-prime adds stochastic outages/deratings. |
| Transmission topology and parameters | `wapp_elec.nc`, `all_clean_lines.geojson`, `all_clean_substations.geojson`, `num_parallel_osm_check.csv` | NetCDF is authoritative at runtime; circuit-count corrections are applied in code. The paper's broader stochastic ampacity/impedance method is not a standalone input in this bundle. |
| Planned transmission projects | `wapp_projects.yaml` | Explicit corridor interventions, including two reinforcement proxies and placeholder transformer values. |
| Renewable availability | `profile_solar.nc`, `profile_onwind.nc`, `profile_hydro.nc` | Upstream profiles; much of their effect is already embedded in the built network. |
| Economic assumptions | `pypsa_earth_costs.csv`, `study_config.py` | Upstream technology costs plus study-level VOLL and hydro opportunity-cost settings; not a fully validated production-cost dataset. |
| Spatial attribution | `country_shapes.geojson`, line/substation GeoJSON files, plant/load coordinates | Used for model construction, mapping, country assignment, nearest-bus placement, and corridor checks. |

## Known limitations and cautions

- **Copies are not wired into the code.** Editing a file here will not change a run unless configuration paths are deliberately redirected.
- **Built versus raw data:** `wapp_elec.nc` already incorporates many upstream CSV, GeoJSON, and profile assumptions. Avoid applying the same transformation twice.
- **Paper versus current code:** the paper's 30,572 MW statistical generator assignment and 30,059 MW demand description do not match the current Scenario B GEM inventory and 15,348 MW national-peak table.
- **Single-snapshot scope:** conclusions describe one representative condition, not annual adequacy, chronological hydro constraints, unit commitment, ramping, reserves, contingencies, or voltage/reactive-power behavior.
- **Project fidelity:** Ghana–Togo–Benin and CLSG are modeled as additional reinforcement of corridors already present in the baseline. They cannot support claims about the benefit of first-time interconnection.
- **Unsourced engineering assumptions:** specified transformer reactance/rating values are placeholders; new-tie lengths use straight-line distance multiplied by 1.25 rather than routed survey lengths.
- **Circuit-count validation:** the correction table records the issue and intended mapping, but its own notes indicate that external OSM checks remain incomplete.
- **Costs:** default and assigned marginal costs require validation of units, price year, fuel assumptions, and missing values before strong economic conclusions are drawn.

## Suggested minimum citation set

When documenting a run, cite or archive at least the exact versions of `wapp_elec.nc`, `national_peak_mw.yaml`, `custom_powerplants.csv`, `wapp_projects.yaml`, `study_config.py`, and `data_provenance.json`, together with hashes and the PyPSA version. If the run uses Scenario A, also identify the exact preserved scenario-specific NetCDF rather than treating `wapp_elec.nc` as its sole source.
