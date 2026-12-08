# Problem B — Satellite sub-network inventory

## WAPP synchronization context (from Tam's email + public reports)

- WAPP operates in synchronous **areas** (Zone A/B/C historically).
- Areas 2 and 3 synchronized in **2023**; Area 1 (Nigeria, Niger, parts of Benin/Togo) lagged.
- **November 2025:** WAPP operated all three areas synchronously during a regional test.

**Implication for PyPSA:** Electrical connectivity in the model is built from **OSM transmission lines**
embedded in `elec.nc`, not from WAPP operational sync status. A satellite sub-network means
**no graph path** through modelled lines/transformers to SN0 — not necessarily that the real country
is nationally isolated.

Satellites with large load and zero generation are the highest-priority topology review targets.

**Total satellite load:** 1161.1 MW
**Total satellite shedding:** 775.4 MW
**Shedding satellites:** 9

## Summary table (SN1–SN13)

|   sn | handling_class        | disposition                                             | countries   |   n_buses | v_nom_kV   |   load_mw |   gen_mw |   stor_mw |   shed_mw |   n_lines_internal |   n_lines_cross_sn0 |   nearest_sn0_bus |   nearest_sn0_km |   centroid_lat |   centroid_lon |
|-----:|:----------------------|:--------------------------------------------------------|:------------|----------:|:-----------|----------:|---------:|----------:|----------:|-------------------:|--------------------:|------------------:|-----------------:|---------------:|---------------:|
|    1 | zero_line_orphans     | FIX or REDISTRIBUTE LOAD — orphan bus, zero lines       | LR:1        |         1 | 225.0      |     31.87 |      0   |      0    |     31.87 |                  0 |                   0 |                22 |        105.251   |         6.6551 |        -9.3858 |
|    2 | self_sufficient       | EXCLUDE — ALSCON captive smelter (NG industrial island) | NG:2        |         2 | 132.0      |    148.95 |    369   |      0    |      0    |                  1 |                   0 |                40 |         61.0563  |         4.6078 |         7.7459 |
|    3 | zero_line_orphans     | FIX or REDISTRIBUTE LOAD — orphan bus, zero lines       | NG:1        |         1 | 132.0      |    295.47 |      0   |      0    |    295.47 |                  0 |                   0 |               480 |         63.3119  |         7.9665 |         3.6096 |
|    4 | near_backbone_pockets | FIX TIE or EXCLUDE — load pocket, no SN0 connection     | NG:3        |         3 | 132.0      |     93.87 |      0   |      0    |     93.87 |                  2 |                   0 |               291 |         20.5336  |         7.6024 |         4.2045 |
|    5 | self_sufficient       | EXCLUDE — Badaguichiri cement captive plant (NE)        | NE:2        |         2 | 66.0;132.0 |     31.73 |     38.5 |      0    |      0    |                  0 |                   0 |               411 |         99.3368  |        13.9629 |         5.5203 |
|    6 | self_sufficient       | VERIFY/EXCLUDE — Sheikh Mohamed solar mini-grid (TG)    | TG:1        |         1 | 161.0      |     28.56 |     50   |      0    |      0    |                  0 |                   0 |               217 |         55.4152  |         9.0334 |         1.1384 |
|    7 | self_sufficient       | EXCLUDE — Doğan Bey PowerShip (SL floating asset)       | SL:5        |         5 | 161.0      |    156.45 |    214.8 |     49.36 |      0    |                  4 |                   0 |                13 |         64.0178  |         8.7965 |       -12.296  |
|    8 | remote_local          | FIX TIE or EXCLUDE — load pocket, no SN0 connection     | NG:5        |         5 | 132.0      |     33.13 |      0   |      0    |     33.13 |                  4 |                   0 |               290 |         36.9175  |         9.5204 |         8.8085 |
|    9 | remote_local          | FIX TIE or EXCLUDE — load pocket, no SN0 connection     | NG:4        |         4 | 132.0      |     82.13 |      0   |      0    |     82.13 |                  3 |                   0 |               477 |         41.9655  |        11.2511 |        11.2709 |
|   10 | near_backbone_pockets | VERIFY TIE — local gen but no link to SN0               | NG:4        |         4 | 132.0      |    188.11 |     20   |      0    |    168.11 |                  3 |                   0 |                51 |         15.7758  |         6.4536 |         3.2368 |
|   11 | near_backbone_pockets | FIX TIE or EXCLUDE — load pocket, no SN0 connection     | CI:4        |         4 | 90.0       |     42.01 |      0   |      0    |     42.01 |                  3 |                   0 |               505 |          6.11823 |         5.3532 |        -3.4303 |
|   12 | zero_line_orphans     | FIX or REDISTRIBUTE LOAD — orphan bus, zero lines       | CI:1        |         1 | 90.0       |      3.66 |      0   |      0    |      3.66 |                  0 |                   0 |               400 |          9.10825 |         6.2294 |        -5.2033 |
|   13 | remote_local          | FIX TIE or EXCLUDE — load pocket, no SN0 connection     | NE:2        |         2 | 132.0      |     25.18 |      0   |      0    |     25.18 |                  1 |                   0 |               173 |        441.961   |        18.0006 |         7.5976 |

## Shedding satellites only

|   sn | handling_class        | disposition                                         | countries   |   n_buses |   v_nom_kV |   load_mw |   gen_mw |   stor_mw |   shed_mw |   n_lines_internal |   n_lines_cross_sn0 |   nearest_sn0_bus |   nearest_sn0_km |   centroid_lat |   centroid_lon |
|-----:|:----------------------|:----------------------------------------------------|:------------|----------:|-----------:|----------:|---------:|----------:|----------:|-------------------:|--------------------:|------------------:|-----------------:|---------------:|---------------:|
|    1 | zero_line_orphans     | FIX or REDISTRIBUTE LOAD — orphan bus, zero lines   | LR:1        |         1 |        225 |     31.87 |        0 |         0 |     31.87 |                  0 |                   0 |                22 |        105.251   |         6.6551 |        -9.3858 |
|    3 | zero_line_orphans     | FIX or REDISTRIBUTE LOAD — orphan bus, zero lines   | NG:1        |         1 |        132 |    295.47 |        0 |         0 |    295.47 |                  0 |                   0 |               480 |         63.3119  |         7.9665 |         3.6096 |
|    4 | near_backbone_pockets | FIX TIE or EXCLUDE — load pocket, no SN0 connection | NG:3        |         3 |        132 |     93.87 |        0 |         0 |     93.87 |                  2 |                   0 |               291 |         20.5336  |         7.6024 |         4.2045 |
|    8 | remote_local          | FIX TIE or EXCLUDE — load pocket, no SN0 connection | NG:5        |         5 |        132 |     33.13 |        0 |         0 |     33.13 |                  4 |                   0 |               290 |         36.9175  |         9.5204 |         8.8085 |
|    9 | remote_local          | FIX TIE or EXCLUDE — load pocket, no SN0 connection | NG:4        |         4 |        132 |     82.13 |        0 |         0 |     82.13 |                  3 |                   0 |               477 |         41.9655  |        11.2511 |        11.2709 |
|   10 | near_backbone_pockets | VERIFY TIE — local gen but no link to SN0           | NG:4        |         4 |        132 |    188.11 |       20 |         0 |    168.11 |                  3 |                   0 |                51 |         15.7758  |         6.4536 |         3.2368 |
|   11 | near_backbone_pockets | FIX TIE or EXCLUDE — load pocket, no SN0 connection | CI:4        |         4 |         90 |     42.01 |        0 |         0 |     42.01 |                  3 |                   0 |               505 |          6.11823 |         5.3532 |        -3.4303 |
|   12 | zero_line_orphans     | FIX or REDISTRIBUTE LOAD — orphan bus, zero lines   | CI:1        |         1 |         90 |      3.66 |        0 |         0 |      3.66 |                  0 |                   0 |               400 |          9.10825 |         6.2294 |        -5.2033 |
|   13 | remote_local          | FIX TIE or EXCLUDE — load pocket, no SN0 connection | NE:2        |         2 |        132 |     25.18 |        0 |         0 |     25.18 |                  1 |                   0 |               173 |        441.961   |        18.0006 |         7.5976 |

## Cross-reference to documented WAPP corridors

If a shedding satellite centroid lies near CLSG / OMVG / Coastal Backbone / North Core but has `n_lines_cross_sn0 = 0`, flag as **likely OSM or construction gap**.

See `problem_b_satellite_buses.csv` and `problem_b_satellite_loads.csv` for full bus/load lists.
