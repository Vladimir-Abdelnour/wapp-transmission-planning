# Problem A — Interconnector capacity validation

Tam asked whether blanket `num_parallel` 3→1 / 6→2 underestimates capacity.
This script compares **model thermal limits** (s_nom × 0.95) to **reported operational transfer MW** from the Power Africa / TBI *West Africa Power Trade Outlook* (Table 1, 2017).

**Important:** reported MW is often an operational/commercial transfer limit, not conductor MVA. Voltage level alone does not determine transfer capability (Tam's point is valid).

## Global correction impact

| metric                    |   before |   after |
|:--------------------------|---------:|--------:|
| total_s_nom_mva           |   711178 |  269977 |
| lines_with_num_parallel_3 |      263 |       0 |
| lines_with_num_parallel_6 |      119 |       0 |

## Per-interconnector summary

| id    | report_name                  |   reported_mw | report_voltage                                        |   n_model_lines |   model_mw_before_sum |   model_mw_after_sum |   ratio_before_to_reported |   ratio_after_to_reported | verdict                         | notes                                                                     |
|:------|:-----------------------------|--------------:|:------------------------------------------------------|----------------:|----------------------:|---------------------:|---------------------------:|--------------------------:|:--------------------------------|:--------------------------------------------------------------------------|
| GH-TG | Ghana – Togo                 |           216 | 161 kV ×2 (Akosombo – Aflao)                          |               2 |                1196.1 |                512.6 |                       5.54 |                      2.37 | CORRECTION_REDUCES_OVERESTIMATE | Operational transfer capacity, not necessarily thermal MVA                |
| CI-GH | Côte d'Ivoire – Ghana        |           280 | 225 kV (Riviera – Prestea)                            |               1 |                1432.8 |                477.6 |                       5.12 |                      1.71 | CORRECTION_REDUCES_OVERESTIMATE |                                                                           |
| CI-BF | Côte d'Ivoire – Burkina Faso |           113 | 225 kV (Ferké – Kodeni)                               |               1 |                1432.8 |                477.6 |                      12.68 |                      4.23 | CORRECTION_REDUCES_OVERESTIMATE |                                                                           |
| CI-ML | Côte d'Ivoire – Mali         |            80 | 225 kV (Ferké – Sikasso)                              |               1 |                1432.8 |                477.6 |                      17.91 |                      5.97 | CORRECTION_REDUCES_OVERESTIMATE |                                                                           |
| ML-SN | Mali – Senegal               |           250 | 225 kV (Manantali – Matam)                            |               2 |                1910.4 |                955.2 |                       7.64 |                      3.82 | CORRECTION_REDUCES_OVERESTIMATE |                                                                           |
| NG-NE | Nigeria – Niger              |            80 | 132 kV zone                                           |               2 |                 560.4 |                280.2 |                       7    |                      3.5  | CORRECTION_REDUCES_OVERESTIMATE |                                                                           |
| NG-BJ | Nigeria – Benin              |           210 | 330 kV (Ikeja West – Sakété)                          |               1 |                3152.1 |               1050.7 |                      15.01 |                      5    | CORRECTION_REDUCES_OVERESTIMATE |                                                                           |
| GH-BF | Ghana – Burkina Faso         |           182 | 150 kV (inaugurated Oct 2018; outlook lists existing) |               1 |                 477.6 |                477.6 |                       2.62 |                      2.62 | CORRECTION_REDUCES_OVERESTIMATE | Outlook table lists 150 kV / 990 km / 182 MW — model may use 225 kV proxy |

## Interpretation guide

- `CORRECTED_NEAR_REPORT` — after correction, model ≈ reported MW (within ~±50%).
- `RAW_NEAR_REPORT` — uncorrected OSM num_parallel already near reported MW.
- `CORRECTION_REDUCES_OVERESTIMATE` — correction moves model closer to reported MW from above.
- `CORRECTED_UNDER_REPORT` — after correction, model thermal limit below reported transfer.

Next step: OSM `circuits`/`cables` spot-check on flagged lines (see `num_parallel_osm_check.csv`).
