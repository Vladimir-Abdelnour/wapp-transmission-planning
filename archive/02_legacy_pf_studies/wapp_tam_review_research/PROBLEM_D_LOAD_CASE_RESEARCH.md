# Problem D - Load Case and Spatial Allocation Research

**Scope:** Tam review Problem D only. Analysis-only research. No changes were made to the default pipeline or `config.yaml`.

**Important environment limitation:** the local repo was not mounted and `problem_d_masterplan_scale_factors.csv`, `problem_d_bus_loads.csv`, `PROBLEM_D_LOAD_SPATIAL.md`, and the study input bundle were not available through file search. Therefore, exact country MW, top-five-country rankings, and exact D0/D1 bus values for Iseyin bus 102 and Amuwo bus 336 could not be recalculated. The totals and scale factors supplied in the prompt are treated as the authoritative study values; missing repo fields are explicitly marked rather than invented.

## 1. The three totals are measuring different things

### D0 - PyPSA native: about 29.8 GW

The PyPSA-Earth default demand configuration uses `source: gegis` and `prediction_year: 2030`. PyPSA-Earth documentation describes within-country allocation using GDP and population weights. In this study, that produces about **29.8 GW** WAPP peak.

Sources:
- https://github.com/pypsa-meets-earth/pypsa-earth/blob/main/config.default.yaml
- https://github.com/pypsa-meets-earth/pypsa-earth-sec/blob/main/config.pypsa-earth.yaml
- https://pypsa-earth.readthedocs.io/en/stable/api_reference.html

**Interpretation:** D0 is a **2030 scenario-based planning load**, not a measured current WAPP peak.

### D1 - Master Plan: about 15.2 GW

Per the study implementation already documented in `src/demand.py`, D1 applies country-level Master Plan totals/scalars while preserving the PyPSA bus shares inside each country. This produces about **15.2 GW**.

**Interpretation:** D1 corrects the **country totals**, but it does not independently validate where demand is placed inside each country.

### D2 anchor - Tam's approximately 16 GW

Tam's hint now has a direct official WAPP anchor. On June 11, 2026, WAPP reported:

> A peak demand of more than 16,000 MW was recently recorded across the regional grid as a whole.

Source: https://www.ecowapp.org/en/news/wapp-press-release-%E2%80%93-regional-energy-situation

WAPP's own site also displays **11,534 MW Peak Load Q1 2019**, and its 2019 annual report reports annual peak load around **10.9 GW** for the interconnected system.

Sources:
- https://www.ecowapp.org/en/
- https://www.ecowapp.org/sites/default/files/wapp_2019_annual_report_finver-f_25_05.pdf

**Interpretation:** ~16 GW is not merely a midpoint between 15 and 30 GW. It is now defensible as a **current served/interconnected operational benchmark**. However, it is 2026, not a 2030 planning forecast.

## 2. Why the 15 vs 30 GW disagreement is not a simple scaling disagreement

WAPP planning demand and operational served peak are conceptually different. In systems with suppressed demand, limited access, load shedding, and insufficient distribution infrastructure:

`planning / latent demand >= connected demand >= served metered peak during constrained operation`

PyPSA's 2030 GEGIS scenario can therefore be much higher than a present-day WAPP peak without being arithmetically wrong. The problem is whether it is appropriate for the study question and whether its **country and bus-level spatial allocation** is credible.

The supplied scale factors reveal that this is not merely a regional-total issue:

- Guinea-Bissau: D1/D0 about **0.03x**
- Liberia: **0.05x**
- Guinea: **0.10x**
- Burkina Faso: **0.11x**
- Mali: **0.19x**

A single WAPP-wide scale of D0 would preserve these cross-country distortions.

## 3. Country-level sanity checks

### Guinea-Bissau

World Bank documentation reports Bissau demand averaging **17-18 MW**, with peak around **23-24 MW**; another World Bank 2024 project document summarizes **25 MW peak demand in 2023**. World Bank data show electricity access of **40.5% in 2023**.

Sources:
- https://documents1.worldbank.org/curated/en/099648212012363315/pdf/IDU178756441176ad143af18dbe1a2eb6ca2b3ef.pdf
- https://documents1.worldbank.org/curated/en/099050824170015949/pdf/BOSIB13f7a850607e198901efac75563838.pdf
- https://data.worldbank.org/country/guinee-bissau

This is strong evidence that a population/GDP allocation can massively overstate **served grid load** in a low-access country. The supplied ~0.03 D1/D0 factor is directionally credible.

### Liberia

Liberia's regulator reports 2024 peak demand of **94 MW for LEC**, **5.5 MW for JEP**, and **0.052 MW for TEC**. It also reports 315,691 LEC customer connections in 2024.

Source: https://www.lerc.gov.lr/pg_img/LERC_Annual_Report_2024_Final.pdf

The supplied ~0.05 D1/D0 factor again points to a major mismatch between the native population/GDP scenario and current served-grid scale. This does **not** prove the Master Plan is the correct 2030 demand; it proves D0 should not be described as a current operational load.

### Guinea

Electricité de Guinée's 2024 annual report gives a maximum peak of **829 MW**, reached in November 2024.

Source: https://edg.com.gn/wp-content/uploads/2025/07/2024_Rapport-Annuel-A4.pdf

The supplied ~0.10 D1/D0 factor should therefore be checked against the exact D0 and D1 country MW. A large 2030 increase may be plausible, but a 10x country correction cannot be dismissed as normal load growth.

### Nigeria

TCN reports a new transmitted national peak of **5,801.84 MW** on March 4, 2025.

Source: https://www.tcnnews.ng/2025/04/tcn-records-peak-transmission-of.html

This is a **served/transmitted grid peak**, not Nigeria's unconstrained economic demand. It should be used as an operational lower benchmark, not as a ceiling for a 2030 planning case.

## 4. Spatial method critique

### GDP + population

GDP and population are defensible as a **top-down planning proxy** when no feeder/substation/customer data exist. They have two useful properties: complete spatial coverage and a plausible relationship with long-run electricity consumption.

For WAPP, however, GDP + population alone can be structurally biased because it assumes economic/population mass translates smoothly into grid-connected peak load. It does not directly represent:

- electricity access;
- number of connected customers;
- distribution-network reach;
- substation/feeder capacity;
- suppressed demand and load shedding;
- industrial point loads;
- private/captive supply;
- whether a populated raster cell is electrically served by the nearest transmission bus.

The Guinea-Bissau and Liberia checks show why this matters.

### Better hierarchy for WAPP spatial allocation

For a future refinement, use a hierarchical allocation rather than a single raster weight:

1. Fix or choose the **country total** first.
2. Allocate documented bulk loads / industrial loads to known transmission substations.
3. Allocate remaining demand using connected customers, electrification, night-time lights, and distance/access to substations or distribution networks.
4. Use GDP + population as a residual proxy where better evidence is unavailable.
5. Apply QA caps/flags to extreme single-bus concentration and to buses that are transmission-adjacent but not plausible load centers.

Night-time lights should not be used alone because they can understate mines/industry and newly electrified rural demand. Substation proximity should also not be used alone because the nearest transmission node is not necessarily the serving bulk-supply point.

## 5. What Master Plan uniform country scaling preserves and hides

D1 is useful because it fixes the country total while retaining the existing spatial pattern. Mathematically, for bus `i` in country `c`:

`P_i,D1 = P_i,D0 * (P_c,MasterPlan / P_c,D0)`

Therefore D1 preserves:

- each country's internal bus ranking;
- the percentage of country load assigned to each bus;
- every spatial concentration already present in D0.

It hides rather than fixes:

- Iseyin-style load snapping/concentration;
- Amuwo-style urban load concentration;
- demand assigned to weakly connected or distribution-only geography;
- within-country electrification disparities.

This is why Problem D must remain conceptually separate from the satellite topology correction.

## 6. Proposed three documented cases

| Case | Total | Definition | Intended use |
|---|---:|---|---|
| **D0** | ~29.8 GW | Native PyPSA-Earth GEGIS 2030 + GDP/population spatial allocation | Upper/stress 2030 planning sensitivity |
| **D1** | ~15.2 GW | Master Plan country totals, preserving PyPSA within-country bus shares | Country-calibrated planning comparison |
| **D2** | ~16.0 GW | **Provisional:** D1 multiplied systemwide by `16.0/15.2 = 1.052632` | Tam/WAPP operational-aligned sensitivity |

### Why D2 should scale D1, not D0

If D2 were defined by scaling 29.8 GW D0 down to 16 GW, it would preserve the very country-share distortions the Master Plan comparison exposed. Instead:

`P_i,D2 = P_i,D1 * 1.052632`

This preserves D1's country calibration while moving the regional total to the WAPP operational anchor.

D2 should be labeled **operational-aligned**, not "2030 central forecast." If Tam wants a 2030 ~16 GW case, it needs a separate reason beyond the current WAPP peak.

## 7. Top-five countries and known bad nodes

Exact top-five-country lists cannot be reproduced without `problem_d_masterplan_scale_factors.csv`. The research package intentionally does not invent them. Two useful properties are nevertheless fixed:

- D2 has the **same country ranking as D1** because every D1 bus is multiplied by the same 1.052632 factor.
- D0 may have a materially different top-five ranking because its country shares are different.

For the known spatial QA nodes:

- **bus 102, Iseyin:** prior diagnostics identify an approximately **295 MW** single-node concentration in the analyzed model case, far above the scale of the documented Iseyin 132/33 kV station. Exact D0/D1 values require `problem_d_bus_loads.csv`.
- **bus 336, Amuwo:** prior diagnostics identify approximately **122-123 MW** concentrated on one bus in the analyzed model case. Exact D0/D1 values require `problem_d_bus_loads.csv`.

Once D1 bus values are available, D2 impact is exact and trivial:

`Iseyin_D2 = Iseyin_D1 * 1.052632`

`Amuwo_D2 = Amuwo_D1 * 1.052632`

This also demonstrates that a 5.26% D1->D2 regional adjustment **cannot solve spatial concentration**. Spatial QA must be a separate layer.

## 8. Decision framing for Tam

There is no single evidence-based "winner" yet because the cases answer different questions:

- If the question is **2030 latent/planning stress**, D0 is useful but needs country/spatial QA.
- If the question is **Master Plan-consistent WAPP planning**, D1 is better calibrated at country level but inherits native within-country placement.
- If the question is **does the corrected network reproduce the scale of the actually operated regional system**, D2 is the most directly benchmarked case.

The study should therefore avoid writing "the correct WAPP peak is 16 GW" or "PyPSA overestimates demand by 2x" without naming the year and demand concept.

## Executive summary

- Tam's ~16 GW hint now has direct official support: WAPP reported a **recent regional-grid peak above 16,000 MW in June 2026**; WAPP reported about 11 GW in 2019.
- D0 (~29.8 GW) is a **GEGIS 2030 planning scenario**, while ~16 GW is a **served/current operational benchmark**; they are not measuring the same demand concept or year.
- External country checks strongly support the concern that GDP+population over-allocates low-access systems: Guinea-Bissau served peak is only ~23-25 MW, Liberia about 100 MW across listed operators, and Guinea 829 MW in 2024.
- D1 (~15.2 GW) improves country totals but **does not fix bus-level spatial errors** because uniform country scaling preserves every within-country PyPSA share.
- Define D2 provisionally as **1.052632 x D1**, not as a rescaled D0, so the 16 GW sensitivity does not reintroduce D0's country-share distortions.

## Recommended next step for study

For the Tam meeting, retain D0, D1, and D2 as three explicitly named sensitivities and do not change the default study pipeline. Populate the exact country table and top-five rankings from `problem_d_masterplan_scale_factors.csv`, and compute Iseyin/Amuwo D0-D1-D2 rows from `problem_d_bus_loads.csv`. The next methodological improvement should be a separate **spatial QA/calibration layer** that uses electrification/customer/substation evidence to flag or redistribute implausible within-country concentrations; do not use the D1 or D2 scalar as a substitute for that spatial correction.

## Open questions for Tam

1. Is the central study intended to represent **current served operation**, a **specific Master Plan planning year**, or **2030 latent/economic demand**?
2. When Tam says ~16 GW, does he mean a current WAPP-wide synchronized/interconnected peak, or the sum of selected WAPP zones/countries?
3. Should D2 remain a regional scalar on D1, or should we build a country-specific 2024-2025 operational calibration once national peaks are collected?
4. Should industrial/captive demand be included in country totals if it is not supplied through the interconnected transmission system?
5. What threshold should trigger manual spatial review: absolute bus MW, share of country peak, mismatch with local substation MVA, or a combination?
