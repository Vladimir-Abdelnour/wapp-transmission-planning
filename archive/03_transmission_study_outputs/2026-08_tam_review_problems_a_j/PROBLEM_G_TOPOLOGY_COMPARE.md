# Problem G — Tam vs study topology

## Headline

- **Tam `networks/elec.nc` vs our `wapp_elec.nc`:** **byte-identical**
- **`final_wapp_network.nc`:** same bus/line topology as elec.nc; only line params / dispatch changed
- **PyPSA sub-networks:** 14 on all Tam exports (SN0 + SN1–13) — **same as our study**
- **Tam did not see shedding** because the notebook:
  1. Reports **interconnected load = loads on `sub_network == '0'`** (satellites excluded)
  2. Uses **slack generators** per sub-network instead of explicit load shedding

## Connectivity (why lines-only looks more fragmented)

| network         |   n_buses |   n_lines |   n_transformers |   pypsa_sub_networks |   components_lines_only |   components_lines_plus_xfmr |
|:----------------|----------:|----------:|-----------------:|---------------------:|------------------------:|-----------------------------:|
| tam_elec_nc     |       525 |       552 |               95 |                   14 |                      67 |                           14 |
| tam_final_wapp  |       525 |       552 |               95 |                   14 |                      67 |                           14 |
| study_wapp_elec |       525 |       552 |               95 |                   14 |                      67 |                           14 |
| tam_elec_s150   |       150 |       183 |                0 |                    6 |                       6 |                            6 |

With **lines only**, the graph has ~67 components. **Transformers merge** pockets into 14 PyPSA sub-networks.
Satellites still have **zero lines and zero transformers** to SN0 — true electrical isolation.

## Tam interconnected load accounting (native PyPSA peak)

| network         |   total_load_mw |   tam_sn0_interconnected_mw |   tam_satellite_load_mw |
|:----------------|----------------:|----------------------------:|------------------------:|
| tam_elec_nc     |         29781.5 |                     28004   |                  1777.5 |
| tam_final_wapp  |         29781.5 |                     28004   |                  1777.5 |
| study_wapp_elec |         29781.5 |                     28004   |                  1777.5 |
| tam_elec_s150   |         29750.8 |                     28062.4 |                  1688.4 |

## Sub-network load by network (first 20 rows)

| network        |   sn |   n_buses |   load_mw |   gen_mw |
|:---------------|-----:|----------:|----------:|---------:|
| tam_elec_nc    |    0 |       490 |  28004    | 23090.9  |
| tam_elec_nc    |    1 |         1 |    596.82 |     0.21 |
| tam_elec_nc    |    2 |         2 |    133.4  |   729    |
| tam_elec_nc    |    3 |         1 |    264.63 |     0.42 |
| tam_elec_nc    |    4 |         3 |     84.07 |     0    |
| tam_elec_nc    |    5 |         2 |     32.36 |     1.98 |
| tam_elec_nc    |    6 |         1 |     36.98 |     0.82 |
| tam_elec_nc    |    7 |         5 |    268.4  |   146.54 |
| tam_elec_nc    |    8 |         5 |     29.67 |     0    |
| tam_elec_nc    |    9 |         4 |     73.56 |     2.36 |
| tam_elec_nc    |   10 |         4 |    168.48 |     0    |
| tam_elec_nc    |   11 |         4 |     58.33 |    50.22 |
| tam_elec_nc    |   12 |         1 |      5.09 |     0    |
| tam_elec_nc    |   13 |         2 |     25.68 |    79.03 |
| tam_final_wapp |    0 |       490 |  28004    | 23090.9  |
| tam_final_wapp |    1 |         1 |    596.82 |     0.21 |
| tam_final_wapp |    2 |         2 |    133.4  |   729    |
| tam_final_wapp |    3 |         1 |    264.63 |     0.42 |
| tam_final_wapp |    4 |         3 |     84.07 |     0    |
| tam_final_wapp |    5 |         2 |     32.36 |     1.98 |

_Full table: `problem_g_subnetwork_by_network.csv`_

## Implication

The satellite issue is **not introduced by our study code**. It is inherited unchanged from PyPSA-Earth.
Our pipeline surfaces it via explicit load shedding; Tam's notebook hid it via SN0 filtering + slack.
