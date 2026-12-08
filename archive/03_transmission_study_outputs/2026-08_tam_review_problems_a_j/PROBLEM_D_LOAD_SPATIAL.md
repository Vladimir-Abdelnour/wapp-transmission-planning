# Problem D — Load spatial allocation

## How PyPSA-Earth builds spatial load weights

From `WAPP_topology_and_load_verification.md` and PyPSA-Earth `build_demand_profiles.py`:

1. **Country totals** come from GEGIS SSP2-2.6 projections (`prediction_year: 2030`), not metered 2018 demand.
2. **Within-country distribution** uses GDP + population (`upsample()`), **not** electrification rate or grid access.
3. Low-access countries (Guinea-Bissau, Liberia, Guinea, Burkina, Mali) receive disproportionate nodal load.

## How Master Plan scaling works in our code (`demand.py`)

For each country `c`: `scale_factor = masterplan_peak[c] / pypsa_native_total[c]`, applied uniformly to **every load bus in that country**. Spatial **shares** are unchanged; only the national total moves.

## Tam's point on 16 GW current peak

Master Plan totals ~15.2 GW; PyPSA native ~29.8 GW. Neither is automatically "correct" — choice must be documented. Tam suggests ~16 GW operational peak may be a reasonable target; that sits between the two.

## Country totals (MW)

| case       | country   |   load_mw |   n_load_points |   n_buses |
|:-----------|:----------|----------:|----------------:|----------:|
| masterplan | NG        |  8250     |             159 |       159 |
| masterplan | GH        |  2225     |              79 |        79 |
| masterplan | CI        |  1420     |              69 |        69 |
| masterplan | SN        |   656     |              22 |        22 |
| masterplan | ML        |   568     |              13 |        13 |
| masterplan | GN        |   421     |              17 |        17 |
| masterplan | SL        |   362     |              10 |        10 |
| masterplan | BF        |   318     |              13 |        13 |
| masterplan | NE        |   304     |              15 |        15 |
| masterplan | BJ        |   276     |              11 |        11 |
| masterplan | TG        |   253     |              11 |        11 |
| masterplan | LR        |   111     |               7 |         7 |
| masterplan | GW        |    78     |               4 |         4 |
| pypsa      | NG        |  7389.1   |             159 |       159 |
| pypsa      | GN        |  4195.93  |              17 |        17 |
| pypsa      | GH        |  3129.83  |              79 |        79 |
| pypsa      | ML        |  3063.69  |              13 |        13 |
| pypsa      | BF        |  2928.39  |              13 |        13 |
| pypsa      | GW        |  2519.31  |               4 |         4 |
| pypsa      | LR        |  2078.87  |               7 |         7 |
| pypsa      | CI        |  1971.71  |              69 |        69 |
| pypsa      | SN        |   901.747 |              22 |        22 |
| pypsa      | SL        |   621.038 |              10 |        10 |
| pypsa      | BJ        |   344.328 |              11 |        11 |
| pypsa      | TG        |   327.55  |              11 |        11 |
| pypsa      | NE        |   310.03  |              15 |        15 |

## Master Plan scale factors vs PyPSA native

| country   |   pypsa_native_mw |   masterplan_peak_mw |   scale_factor |
|:----------|------------------:|---------------------:|---------------:|
| NG        |           7389.1  |                 8250 |         1.1165 |
| GN        |           4195.93 |                  421 |         0.1003 |
| GH        |           3129.83 |                 2225 |         0.7109 |
| ML        |           3063.69 |                  568 |         0.1854 |
| BF        |           2928.39 |                  318 |         0.1086 |
| GW        |           2519.31 |                   78 |         0.031  |
| LR        |           2078.87 |                  111 |         0.0534 |
| CI        |           1971.71 |                 1420 |         0.7202 |
| SN        |            901.75 |                  656 |         0.7275 |
| SL        |            621.04 |                  362 |         0.5829 |
| BJ        |            344.33 |                  276 |         0.8016 |
| TG        |            327.55 |                  253 |         0.7724 |
| NE        |            310.03 |                  304 |         0.9805 |
| GM        |              0    |                  106 |       nan      |

## Top 25 load buses — PyPSA native

| case   |   load_id |   bus | country   |   v_nom_kv |     lat |      lon |   load_mw |
|:-------|----------:|------:|:----------|-----------:|--------:|---------:|----------:|
| pypsa  |       129 |   129 | GW        |        225 | 11.9312 | -15.5926 |  1327.34  |
| pypsa  |       236 |   236 | ML        |        150 | 13.4195 |  -6.2331 |  1120.65  |
| pypsa  |       472 |   472 | GN        |        225 |  7.7437 |  -8.7676 |  1021.2   |
| pypsa  |        18 |    18 | LR        |         66 |  6.4922 | -10.6545 |   695.292 |
| pypsa  |       174 |   174 | GN        |        110 | 10.4156 | -12.0875 |   663.725 |
| pypsa  |        23 |    23 | LR        |        225 |  6.6551 |  -9.3858 |   596.822 |
| pypsa  |       352 |   352 | GN        |        225 | 12.0658 | -12.2741 |   559.368 |
| pypsa  |       238 |   238 | ML        |        225 | 12.4004 |  -5.5035 |   555.138 |
| pypsa  |       342 |   342 | GW        |        225 | 12.0511 | -14.846  |   552.168 |
| pypsa  |        10 |    10 | BF        |         90 | 12.34   |  -1.491  |   423.46  |
| pypsa  |       468 |   468 | BF        |         90 | 13.5661 |  -2.391  |   406.464 |
| pypsa  |       244 |   244 | BF        |        225 | 11.1195 |  -4.3275 |   372.484 |
| pypsa  |       130 |   130 | GW        |        225 | 11.6091 | -14.6755 |   368.546 |
| pypsa  |       415 |   415 | GN        |        225 | 11.2813 | -12.3488 |   335.225 |
| pypsa  |       245 |   245 | BF        |        132 | 11.7012 |  -0.3727 |   330.899 |
| pypsa  |       261 |   261 | LR        |        225 |  7.3936 |  -8.6673 |   288.594 |
| pypsa  |       241 |   241 | ML        |        150 | 12.6445 |  -7.961  |   276.953 |
| pypsa  |       128 |   128 | GW        |        225 | 12.0634 | -15.3034 |   271.256 |
| pypsa  |       102 |   102 | NG        |        132 |  7.9665 |   3.6096 |   264.633 |
| pypsa  |       115 |   115 | NG        |        132 |  6.566  |   3.6141 |   247.642 |
| pypsa  |       414 |   414 | GN        |        225 | 10.453  | -13.2735 |   217.098 |
| pypsa  |       467 |   467 | BF        |        132 | 11.0807 |   0.7006 |   211.359 |
| pypsa  |       183 |   183 | GN        |        225 | 10.8929 | -14.298  |   197.418 |
| pypsa  |        22 |    22 | LR        |        225 |  5.9256 |  -9.9926 |   196.743 |
| pypsa  |       514 |   514 | GN        |        110 |  9.6717 | -13.5262 |   193.482 |

## Top 25 load buses — Master Plan scaled

| case       |   load_id |   bus | country   |   v_nom_kv |     lat |     lon |   load_mw |
|:-----------|----------:|------:|:----------|-----------:|--------:|--------:|----------:|
| masterplan |       102 |   102 | NG        |        132 |  7.9665 |  3.6096 |   295.465 |
| masterplan |       115 |   115 | NG        |        132 |  6.566  |  3.6141 |   276.495 |
| masterplan |       236 |   236 | ML        |        150 | 13.4195 | -6.2331 |   207.765 |
| masterplan |       304 |   304 | NG        |        132 |  5.0644 |  6.671  |   175.414 |
| masterplan |       277 |   277 | NG        |        132 |  7.2894 |  8.4877 |   151.137 |
| masterplan |       334 |   334 | NG        |        330 |  6.1852 |  6.9449 |   148.904 |
| masterplan |       324 |   324 | NG        |        132 |  6.3448 |  8.085  |   148.124 |
| masterplan |       321 |   321 | NG        |        330 |  7.407  |  5.0146 |   140.017 |
| masterplan |       127 |   127 | NG        |        132 | 11.4796 |  8.1902 |   138.809 |
| masterplan |       210 |   210 | GH        |        161 |  6.5643 | -0.7825 |   136.024 |
| masterplan |        41 |    41 | NG        |        132 | 11.6899 |  9.3488 |   130.541 |
| masterplan |       326 |   326 | NG        |        330 |  6.7204 |  4.6538 |   123.863 |
| masterplan |       336 |   336 | NG        |        132 |  6.4861 |  3.0579 |   122.959 |
| masterplan |       202 |   202 | GH        |        161 |  9.4572 | -0.0154 |   121.063 |
| masterplan |       280 |   280 | NG        |        132 |  5.8034 |  7.3593 |   115.701 |
| masterplan |       474 |   474 | NG        |        132 |  6.6084 |  7.421  |   115.003 |
| masterplan |       121 |   121 | NG        |        132 |  8.1521 |  5.0955 |   114.473 |
| masterplan |       473 |   473 | NG        |        132 | 12.4721 | 10.0248 |   113.394 |
| masterplan |        55 |    55 | NG        |        132 |  8.9676 | 11.3787 |   112.451 |
| masterplan |       490 |   490 | NG        |        132 |  5.3893 |  6.6641 |   112.228 |
| masterplan |        40 |    40 | NG        |        330 |  5.153  |  7.6804 |   106.065 |
| masterplan |       272 |   272 | NG        |        330 |  5.4851 |  5.784  |   106.012 |
| masterplan |        72 |    72 | NG        |        132 | 12.4371 |  4.197  |   105.271 |
| masterplan |       479 |   479 | NG        |        132 | 11.8561 | 13.1397 |   103.546 |
| masterplan |       238 |   238 | ML        |        225 | 12.4004 | -5.5035 |   102.921 |

Full bus-level tables: `problem_d_bus_loads.csv`, `problem_d_within_country_shares.csv`
