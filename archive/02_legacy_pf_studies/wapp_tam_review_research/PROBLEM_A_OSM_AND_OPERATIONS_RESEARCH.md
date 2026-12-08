# Problem A - OSM and Operational Interconnector Research

**Scope:** Tam review Problem A only. Analysis-only research. No changes were made to `src/scenarios.py`, the default `config.yaml`, or the study pipeline.

**Important environment limitation:** the local workspace `` was not mounted in this session, and the requested repo files were not found in conversation/library search. Therefore, exact `bus0`, `bus1`, endpoint coordinates, and several line IDs/raw OSM fields from `problem_a_interconnector_lines.csv` could not be read. User-supplied line IDs (325, 473, 1) and the supplied model/report MW values were preserved. Missing repo-derived fields are intentionally blank rather than guessed.

## 1. Core finding

The blanket `num_parallel` correction is **not defensible as a universal rule**. PyPSA defines `num_parallel` as the number of parallel circuits when a standard line type is used, while PyPSA-Earth's OSM cleaning logic distinguishes `circuits` from `cables`. For 50/60 Hz AC, three cables make one three-phase circuit. Therefore:

- raw OSM `cables=3` can legitimately become `circuits=1`;
- raw OSM `cables=6` can legitimately become `circuits=2`;
- but a cleaned/stored `circuits=3` or PyPSA `num_parallel=3` means **three circuits**, not three phase conductors.

A blanket 3->1 / 6->2 operation is justified only if the study-version import path can be shown to have copied raw `cables` directly into `num_parallel`. Current PyPSA-Earth documentation indicates that its cleaning function already converts cable counts to circuit counts.

Sources:
- PyPSA line semantics: https://docs.pypsa.org/v1.0.5/api/components/types/lines/
- PyPSA-Earth `fill_circuits` logic: https://pypsa-earth.readthedocs.io/en/latest/api-reference/data-download/

## 2. Operational MW is not thermal MVA

The Power Africa/Tony Blair Institute 2017 Table 1 values are best interpreted as **available/commercial transfer capacities**, not conductor thermal ratings. WAPP's older engineering master plan makes this distinction explicit. Examples:

- Côte d'Ivoire-Ghana: existing 225 kV corridor about 327 MVA thermal, while the 2017 Outlook reports 280 MW transfer.
- Ghana-Togo legacy interconnection: two 161 kV single-circuit lines, each about 128 MVA, versus 216 MW 2017 transfer.
- Nigeria-Benin: Ikeja West-Sakete is about 686 MVA thermal in WAPP 2011, but WAPP documented a 150 MW operating agreement at that time and the Outlook reports 210 MW in 2017.
- Côte d'Ivoire-Burkina: World Bank documentation gives about 120 MW transfer capability in normal operation despite the 225 kV conductor's larger MVA rating.
- Legacy OMVS: WAPP reported 250 MVA equipment but only about 110-150 MW practical transfer in historical operation, depending on the segment and operating state.

Sources:
- Power Africa / TBI Outlook PDF: https://2017-2020.usaid.gov/sites/default/files/documents/1860/wapt.pdf
- WAPP 2011 Master Plan Vol. 1: https://www.ecowapp.org/sites/default/files/mp_wapp_volume_1.pdf
- World Bank Burkina interconnection evidence: https://documents1.worldbank.org/curated/en/225541468769486122/pdf/302350BF.pdf

This means Tam's concern is correct: **thermal line MVA, operational N-1/transfer MW, and contracted/commercial transfer MW must be stored as different concepts.**

## 3. Interconnector-by-interconnector findings

| Interconnector | Physical/OSM evidence | Operational evidence | Recommendation |
|---|---|---|---|
| Ghana-Togo | OSM maps multiple 161 kV crossings plus a separate 330 kV crossing. WAPP 2011 documents two 161 kV single circuits. | 216 MW in 2017 applies to the legacy arrangement. The 330 kV Volta-Mome Hagou-Sakete Coastal Backbone has since been implemented. | Keep 2 circuits only for the legacy 161 kV pair if line 473 represents that asset. Do not fold the 330 kV line into the same rating. |
| Côte d'Ivoire-Ghana | OSM way 340024643; WAPP describes existing 225 kV interconnection as single circuit. | 280 MW Outlook vs about 327 MVA thermal. 400/330 kV reinforcement was still in ESIA/pre-investment stages in 2024-2026. | `num_parallel=1`; use 280 MW operational sensitivity for existing corridor. |
| Côte d'Ivoire-Burkina | OSM way 275997839; WAPP describes 225 kV Ferkessédougou-Kodeni/Bobo as single circuit. | World Bank: about 120 MW transfer capability in normal operation; Outlook: 113 MW. | `num_parallel=1`; use about 120 MW central operational cap or 113 MW strict Outlook cap. |
| Côte d'Ivoire-Mali | OSM way 194922070, 225 kV. | Outlook: 80 MW. No authoritative current ATC found that supersedes it. | `num_parallel=1` unless raw tags prove otherwise; 80 MW for reported-cap case. |
| Mali-Senegal | OSM shows two 225 kV cross-border ways. A new Kayes-Tambacounda double-circuit line is real. | Kayes-Tambacounda was fully commissioned Dec. 9, 2022. World Bank gives 600 MW maximum transit, 300 MW/circuit. | **Split by physical path.** The old 250 MW Outlook value is not a valid present-day bilateral thermal cap. |
| Nigeria-Niger | OSM maps two separate 132 kV corridors: Birnin Kebbi-Niamey and Katsina-Gazoua. | WAPP 2011 gives about 84.6 MVA thermal per line; Outlook gives 80 MW bilateral operational transfer. | One circuit per path; do not represent the two paths as generic parallel circuits on one geometry. Use 80 MW only for 2017 operational-cap sensitivity. |
| Nigeria-Benin | OSM way 224381271, 330 kV Ikeja-Sakete. | WAPP 2011: about 686 MVA thermal but 150 MW operating agreement; Outlook 2017: 210 MW. Reinforcement still a WAPP project in 2025. | `num_parallel=1` existing circuit; use 210 MW operational sensitivity. |
| Ghana-Burkina | OSM way 930744194, 225 kV Bolgatanga-Ouagadougou. | EIB project definition: around 100 MW export capability; Outlook supplied value 182 MW. | `num_parallel=1`; 100 MW conservative operational/design benchmark, 182 MW higher sensitivity. |

OSM cross-border inventory: https://wiki.openstreetmap.org/wiki/Power_networks/Grid_connections/Africa

Additional sources:
- Ghana-Burkina EIB: https://www.eib.org/en/projects/all/20100346
- Ghana-Côte d'Ivoire reinforcement status: https://gridcogh.com/general-reports/
- Ghana-Côte d'Ivoire ESIA: https://gridcogh.com/wp-content/uploads/2024/11/Gh-CDI-Draft-Final-ESIA.pdf
- Kayes-Tambacounda commissioning: https://energie.gouv.ml/projet-regional-manantali-2/
- Kayes-Tambacounda 600 MW maximum transit: https://documents1.worldbank.org/curated/en/099071323124540189/pdf/BOSIB18fe634d01b79f144ce194bf1a8367730fb30.pdf
- Ghana-Togo-Benin 330 kV implemented: https://gridcogh.com/wp-content/uploads/2024/11/Gh-CDI-Draft-Final-ESIA.pdf

## 4. Duplicate/shared-corridor check

**No evidence supports treating CI-Burkina, CI-Mali, and CI-Ghana as duplicate copies of one physical interconnector.** They are distinct corridors:

- CI-Ghana is the eastward 225 kV Abobo/Riviera-Prestea interconnection.
- CI-Burkina is the northbound Ferkessédougou-Bobo/Ouagadougou path.
- CI-Mali is the Ferkessédougou-Sikasso/Mali path.

The suspicious feature is instead that the model gives several of them the **same generic post-blanket rating (478)**. CI-Burkina and CI-Mali also share upstream northern Côte d'Ivoire network constraints, so bilateral branch ratings alone can overstate simultaneous export capability even if each physical branch is correctly represented.

## 5. Reported-MW-cap sensitivity

Applying the eight supplied Outlook MW values as bilateral active-power caps gives:

- Sum of eight model values after blanket correction: **4,711 MW-equivalent**
- Sum of eight reported transfer caps: **1,411 MW**
- Reported-cap total / post-blanket total: **30.0%**
- Reduction relative to post-blanket aggregate: **70.0%**

This **1,411 MW is an active-power transfer-cap sensitivity**, not a replacement value for the global network's line `s_nom` sum. It should be implemented as per-interconnector MW constraints or a documented approximation, not by claiming that 1,411 MW is the corresponding thermal MVA.

For a present-day topology, the 2017 cap case is deliberately conservative and historically anchored. It is **not** a correct present-day cap for every corridor because Ghana-Togo-Benin and especially Mali-Senegal have since gained new transmission assets.

## 6. OSM spot-check status and reproducible query

The OSM API/Overpass endpoint could not be successfully executed from this environment. Therefore `osm_circuits` and `osm_cables` are left as `not retrieved` in `problem_a_osm_spotcheck.csv`. The spot-check uses the current OSM Wiki cross-border index to identify mapped way IDs and voltage.

**Research date:** 2026-08-26

Recommended Overpass QL to run from the repo environment or Overpass Turbo:

```overpass
[out:json][timeout:60];
way(id:194922070,275997839,340024643,930744194,302155695,557271381,672503070,672635540,224381271,564410484,565169231,199113247,1165379044);
out tags center;
```

For each returned way, capture at minimum `circuits`, `cables`, `voltage`, `operator`, `name`, and `ref`, and join to `problem_a_interconnector_lines.csv` by geometry/endpoints rather than by country pair alone.

## 7. Recommended rating architecture for the study

Use three separate fields/concepts in the analysis layer:

1. **Physical circuit count** - from authoritative transmission documents and OSM tags.
2. **Thermal branch rating (MVA)** - conductor/type-based branch limit used for AC power flow.
3. **Operational transfer limit (MW)** - bilateral/path transfer capability, N-1/security limit, or commercial transfer cap where documented.

Do not force one of these to stand in for the other two.

## Executive summary

- Blanket `num_parallel` 3->1 / 6->2 is **not globally justified** unless raw study data prove those numbers were cable counts; current PyPSA-Earth already converts AC cables to circuits.
- The large model/report discrepancies mainly reflect **thermal MVA vs operational MW**, not a single universal circuit-count error.
- CI-GH, CI-BF, CI-ML, NG-BJ, and GH-BF are best treated as one physical circuit each; NG-Niger is two **separate** 132 kV corridors; Ghana-Togo has two legacy 161 kV circuits plus a separate newer 330 kV path.
- Mali-Senegal must be path-specific because the 225 kV double-circuit Kayes-Tambacounda line was fully commissioned in 2022 with 600 MW maximum transit.
- The strict eight-row 2017 reported-cap sensitivity totals **1,411 MW**, only **30.0%** of the supplied post-blanket 4,711 MW aggregate, but it must be labeled an operational transfer case rather than thermal `s_nom`.

## Recommended next step for study

Do **not** promote the blanket divisor as the corrected base case. First map every model interconnector row to a physical corridor using `problem_a_interconnector_lines.csv`, execute the supplied Overpass query, and assign circuit count line-by-line. Keep the existing thermal-rating case as a physical envelope, then add a separate `A_reported_cap_2017` operational-transfer sensitivity using the eight reported MW values. For current-network studies, split new assets such as the 330 kV Ghana-Togo-Benin backbone and the 2022 Kayes-Tambacounda double circuit from legacy corridors instead of hiding them inside bilateral caps.

## Open questions for Tam

1. Does Tam want the primary comparison to represent **2017 operating capability**, **current 2024-2026 infrastructure**, or a historical physical network calibrated to 2017 commercial constraints?
2. Should documented operational transfer limits be enforced as bilateral/path constraints in OPF, or used only as validation benchmarks against physical thermal limits?
3. For Ghana-Togo and Mali-Senegal, should new post-2017 corridors be included in the central topology or isolated into a newer-network sensitivity?
4. Is the desired N-1 standard a formal transfer-capacity constraint, or should N-1 emerge later from contingency analysis on physically rated branches?
