# Problem E — GEM spatial allocation

## GEM assignment method (current code)

- Remove ordinary PyPSA-Earth generators; keep storage.
- For each GEM plant: assign to **nearest in-country bus** within **150 km** (haversine).
- Skip plant if no bus within 150 km.

**Assigned:** 210 plants, 25717 MW
**Skipped:** 5 plants
**On satellite SN (not SN0):** 17 plants, 692 MW

## By country

| country   |   n_plants |   capacity_mw |   median_dist_km |   max_dist_km |   n_on_satellite |
|:----------|-----------:|--------------:|-----------------:|--------------:|-----------------:|
| NG        |         94 |       13989.1 |            1.11  |         50.59 |                6 |
| GH        |         33 |        5371.3 |            1.45  |         30.9  |                0 |
| CI        |         12 |        2160.7 |            2.65  |          5.8  |                0 |
| SN        |         25 |        1336.8 |            3.1   |         50.9  |                0 |
| GN        |          5 |         874   |            3.89  |          6.85 |                0 |
| ML        |         10 |         735.1 |           71.75  |        125.87 |                0 |
| BF        |          9 |         307.5 |            9.93  |         48.76 |                0 |
| NE        |          7 |         259.5 |            3.4   |        124.11 |                3 |
| TG        |          5 |         217.4 |            6.77  |         81.9  |                2 |
| SL        |          6 |         214.8 |           24.615 |        134.02 |                6 |
| BJ        |          2 |         152.4 |            2.845 |          4.92 |                0 |
| LR        |          1 |          88   |            1.51  |          1.51 |                0 |
| GW        |          1 |          10   |           13.49  |         13.49 |                0 |

## Plants assigned >50 km from nearest bus (review substation proximity)

|   plant_index | plant_name                              | country   | fuel                                                   |   capacity_mw |   plant_lat |   plant_lon |   assigned_bus |   bus_lat |   bus_lon |   bus_v_nom_kv |   distance_km |   sub_network | flag_gt_50km   | flag_gt_100km   | flag_satellite_sn   |
|--------------:|:----------------------------------------|:----------|:-------------------------------------------------------|--------------:|------------:|------------:|---------------:|----------:|----------:|---------------:|--------------:|--------------:|:---------------|:----------------|:--------------------|
|           211 | Bonthe District solar project           | SL        | Assumed PV                                             |           8.8 |      7.5238 |   -12.5215  |            254 |    8.4899 |  -13.2492 |            161 |        134.02 |             7 | True           | True            | True                |
|            45 | Fekola Mine power station               | ML        | fossil liquids: heavy fuel oil, fossil liquids: diesel |          64   |     12.5376 |   -11.3734  |            232 |   13.1993 |  -10.4313 |            225 |        125.87 |             0 | True           | True            | False               |
|           198 | Kéita solar project                     | NE        | Assumed PV                                             |           2.5 |     15.0545 |     5.7637  |            165 |   13.9634 |    5.5208 |            132 |        124.11 |             5 | True           | True            | True                |
|           164 | Fekola Gold Mine solar farm             | ML        | PV                                                     |          30   |     13.078  |   -11.395   |            232 |   13.1993 |  -10.4313 |            225 |        105.22 |             0 | True           | True            | False               |
|           197 | Dogondoutchi solar project              | NE        | Assumed PV                                             |           2   |     13.2408 |     4.0966  |            172 |   13.044  |    3.1844 |            132 |        101.17 |             0 | True           | True            | False               |
|           194 | Kéniéba solar project                   | ML        | Assumed PV                                             |           1.1 |     12.8713 |   -11.2303  |            232 |   13.1993 |  -10.4313 |            225 |         93.93 |             0 | True           | False           | False               |
|           165 | Loulo-Gounkoto complex solar farm       | ML        | PV                                                     |          20   |     12.8244 |   -11.1987  |            232 |   13.1993 |  -10.4313 |            225 |         93.01 |             0 | True           | False           | False               |
|           166 | Loulo-Gounkoto complex solar farm       | ML        | PV                                                     |          40   |     12.8244 |   -11.1987  |            232 |   13.1993 |  -10.4313 |            225 |         93.01 |             0 | True           | False           | False               |
|           178 | Sheikh Mohamed Bin Zayed solar farm     | TG        | PV                                                     |          30   |      8.3078 |     1.0103  |            223 |    9.0334 |    1.1384 |            161 |         81.9  |             6 | True           | False           | True                |
|           179 | Sheikh Mohamed Bin Zayed solar farm     | TG        | PV                                                     |          20   |      8.3078 |     1.0103  |            223 |    9.0334 |    1.1384 |            161 |         81.9  |             6 | True           | False           | True                |
|           210 | Bo-Kenema solar farm                    | SL        | PV                                                     |           5   |      8.1869 |   -11.797   |            471 |    8.7136 |  -12.2339 |            161 |         75.76 |             7 | True           | False           | True                |
|           134 | Badaguichiri Cement Plant power station | NE        | unknown                                                |          30   |     14.5059 |     5.40887 |            165 |   13.9634 |    5.5208 |            132 |         61.52 |             5 | True           | False           | True                |
|           209 | Senegal solar project                   | SN        | Assumed PV                                             |           3.4 |     16.1743 |   -15.7894  |            343 |   16.5112 |  -15.4664 |            225 |         50.9  |             0 | True           | False           | False               |
|           135 | Gboko Cement power station              | NG        | unknown                                                |          38.5 |      7.411  |     8.974   |             84 |    7.6279 |    8.5706 |            330 |         50.59 |             0 | True           | False           | False               |
|            11 | Gouina hydroelectric plant              | ML        | conventional storage                                   |         140   |     14.013  |   -11.099   |              7 |   14.3776 |  -11.3781 |            225 |         50.49 |             0 | True           | False           | False               |

## Plants on satellite sub-networks

|   plant_index | plant_name                                   | country   | fuel                                                                            |   capacity_mw |   plant_lat |   plant_lon |   assigned_bus |   bus_lat |   bus_lon |   bus_v_nom_kv |   distance_km |   sub_network | flag_gt_50km   | flag_gt_100km   | flag_satellite_sn   |
|--------------:|:---------------------------------------------|:----------|:--------------------------------------------------------------------------------|--------------:|------------:|------------:|---------------:|----------:|----------:|---------------:|--------------:|--------------:|:---------------|:----------------|:--------------------|
|            17 | Makeni Bioethanol Plant power station        | SL        | bioenergy: agricultural waste (solids)                                          |          32   |     8.7123  |   -12.2359  |            471 |    8.7136 |  -12.2339 |            161 |          0.26 |             7 | False          | False           | True                |
|            65 | ALSCON Smelter power plant                   | NG        | fossil gas: natural gas                                                         |          90   |     4.56873 |     7.57349 |             81 |    4.5637 |    7.5691 |            132 |          0.74 |             2 | False          | False           | True                |
|            66 | ALSCON Smelter power plant                   | NG        | fossil gas: natural gas                                                         |          90   |     4.56873 |     7.57349 |             81 |    4.5637 |    7.5691 |            132 |          0.74 |             2 | False          | False           | True                |
|            93 | Ibom power station                           | NG        | fossil gas: natural gas                                                         |          63   |     4.56463 |     7.56741 |             81 |    4.5637 |    7.5691 |            132 |          0.21 |             2 | False          | False           | True                |
|            94 | Ibom power station                           | NG        | fossil gas: natural gas                                                         |          63   |     4.56463 |     7.56741 |             81 |    4.5637 |    7.5691 |            132 |          0.21 |             2 | False          | False           | True                |
|            95 | Ibom power station                           | NG        | fossil gas: natural gas                                                         |          63   |     4.56463 |     7.56741 |             81 |    4.5637 |    7.5691 |            132 |          0.21 |             2 | False          | False           | True                |
|           131 | Doğan Bey PowerShip power station            | SL        | fossil liquids: diesel, fossil liquids: heavy fuel oil, fossil gas: natural gas |         162   |     8.49123 |   -13.2045  |            254 |    8.4899 |  -13.2492 |            161 |          4.92 |             7 | False          | False           | True                |
|           134 | Badaguichiri Cement Plant power station      | NE        | unknown                                                                         |          30   |    14.5059  |     5.40887 |            165 |   13.9634 |    5.5208 |            132 |         61.52 |             5 | True           | False           | True                |
|           168 | Snake Island Integrated Free Zone solar farm | NG        | PV                                                                              |          20   |     6.4246  |     3.3344  |            339 |    6.4563 |    3.29   |            132 |          6.04 |            10 | False          | False           | True                |
|           178 | Sheikh Mohamed Bin Zayed solar farm          | TG        | PV                                                                              |          30   |     8.3078  |     1.0103  |            223 |    9.0334 |    1.1384 |            161 |         81.9  |             6 | True           | False           | True                |
|           179 | Sheikh Mohamed Bin Zayed solar farm          | TG        | PV                                                                              |          20   |     8.3078  |     1.0103  |            223 |    9.0334 |    1.1384 |            161 |         81.9  |             6 | True           | False           | True                |
|           198 | Kéita solar project                          | NE        | Assumed PV                                                                      |           2.5 |    15.0545  |     5.7637  |            165 |   13.9634 |    5.5208 |            132 |        124.11 |             5 | True           | True            | True                |
|           199 | Malbaza solar project                        | NE        | Assumed PV                                                                      |           6   |    13.9551  |     5.5106  |            164 |   13.9624 |    5.5198 |             66 |          1.28 |             5 | False          | False           | True                |
|           210 | Bo-Kenema solar farm                         | SL        | PV                                                                              |           5   |     8.1869  |   -11.797   |            471 |    8.7136 |  -12.2339 |            161 |         75.76 |             7 | True           | False           | True                |
|           211 | Bonthe District solar project                | SL        | Assumed PV                                                                      |           8.8 |     7.5238  |   -12.5215  |            254 |    8.4899 |  -13.2492 |            161 |        134.02 |             7 | True           | True            | True                |
|           212 | Newton SL solar project                      | SL        | Assumed PV                                                                      |           6   |     8.3248  |   -12.9962  |            254 |    8.4899 |  -13.2492 |            161 |         33.34 |             7 | False          | False           | True                |
|           213 | Port Loko District solar project             | SL        | Assumed PV                                                                      |           1   |     8.6198  |   -13.1889  |            254 |    8.4899 |  -13.2492 |            161 |         15.89 |             7 | False          | False           | True                |
