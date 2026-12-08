# Problem D — Hydrated load case comparison

## Country totals

- **D0 (PyPSA native):** 29,781.5 MW
- **D1 (Master Plan):** 15,348.0 MW
- **D2 (provisional):** 16,155.8 MW (= D1 × 1.0526)

## Top 5 countries by D0 (PyPSA native)

| country   |   pypsa_native_mw_d0 |
|:----------|---------------------:|
| NG        |              7389.1  |
| GN        |              4195.93 |
| GH        |              3129.83 |
| ML        |              3063.69 |
| BF        |              2928.39 |

## Top 5 countries by D1 (Master Plan)

| country   |   masterplan_mw_d1 |
|:----------|-------------------:|
| NG        |               8250 |
| GH        |               2225 |
| CI        |               1420 |
| SN        |                656 |
| ML        |                568 |

## Focus buses (spatial QA)

|   bus | label                    | country   |   load_mw_d0_pypsa |   load_mw_d1_masterplan |   load_mw_d2_operational_16gw | d2_method                                         | notes                                                                   |
|------:|:-------------------------|:----------|-------------------:|------------------------:|------------------------------:|:--------------------------------------------------|:------------------------------------------------------------------------|
|   102 | Iseyin 132/33 kV         | NG        |             264.63 |                  295.47 |                        311.02 | D1 × 1.052632 (16.0/15.2 WAPP operational anchor) | Orphan/satellite load concentration — topology corrected in Problem I   |
|   336 | Amuwo-Odofin / Ojo Lagos | NG        |             110.13 |                  122.96 |                        129.43 | D1 × 1.052632 (16.0/15.2 WAPP operational anchor) | Single-bus urban load concentration — redistributed in Problem I Case 2 |

See `PROBLEM_D_LOAD_CASE_RESEARCH.md` for case definitions and external sources.
