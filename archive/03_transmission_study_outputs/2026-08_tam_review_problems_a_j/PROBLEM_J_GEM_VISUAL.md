# Problem J — GEM assignment visual diagnostics

## Purpose

Visual complement to **Problem E** (`PROBLEM_E_GEM_SPATIAL.md`). Shows GEM plant true coordinates vs PyPSA bus assignments so weak mappings are obvious on a map.

## Figures

### Figure 1 — `problem_j_gem_assignment_map.png`

Full WAPP map: grey SN0 lines, all buses as faint dots, green triangles at assigned buses (size ∝ gen MW), orange/red circles at GEM plant sites, dashed plant→bus links coloured by distance (<25 / 25–50 / >50 km). Top 15 flagged plants (distance >50 km or satellite SN) labelled.

### Figure 2 — `problem_j_gem_satellite_and_mislocation.png`

**Left:** 17 plants on satellite sub-networks (692 MW) — SL (6), NG (6), NE (3), TG (2).
**Right:** Mislocated assignments (>50 km or Problem I callouts): Bonthe→254, Sheikh Mohamed→223, Badaguichiri→165, Fekola/Loulo→232.

### Figure 3 — `problem_j_gem_substation_snap_hypothesis.png`

Flagged plants overlaid with `all_clean_substations.geojson`. Blue squares = nearest transmission substation within 50 km; tests whether bus snapping vs coarse bus clustering is the bottleneck.

## Distance bands

| distance_band   |   n_plants |   capacity_mw |
|:----------------|-----------:|--------------:|
| <10 km          |        170 |       23685.3 |
| 10–25 km        |         14 |        1031.6 |
| 25–50 km        |         11 |         564.4 |
| 50–100 km       |         10 |         328   |
| >100 km         |          5 |         107.3 |

**Total assigned:** 210 plants, 25717 MW

## Top 10 worst assignments

| plant_name                          | country   |   capacity_mw |   distance_km |   assigned_bus |   sub_network | flag_satellite_sn   | review_priority   |
|:------------------------------------|:----------|--------------:|--------------:|---------------:|--------------:|:--------------------|:------------------|
| Bonthe District solar project       | SL        |           8.8 |        134.02 |            254 |             7 | True                | high              |
| Fekola Mine power station           | ML        |          64   |        125.87 |            232 |             0 | False               | high              |
| Kéita solar project                 | NE        |           2.5 |        124.11 |            165 |             5 | True                | high              |
| Fekola Gold Mine solar farm         | ML        |          30   |        105.22 |            232 |             0 | False               | high              |
| Dogondoutchi solar project          | NE        |           2   |        101.17 |            172 |             0 | False               | high              |
| Kéniéba solar project               | ML        |           1.1 |         93.93 |            232 |             0 | False               | high              |
| Loulo-Gounkoto complex solar farm   | ML        |          20   |         93.01 |            232 |             0 | False               | high              |
| Loulo-Gounkoto complex solar farm   | ML        |          40   |         93.01 |            232 |             0 | False               | high              |
| Sheikh Mohamed Bin Zayed solar farm | TG        |          30   |         81.9  |            223 |             6 | True                | high              |
| Sheikh Mohamed Bin Zayed solar farm | TG        |          20   |         81.9  |            223 |             6 | True                | high              |

## Country callouts for Tam

- **Sierra Leone:** 6 plants on satellite SN7 (215 MW). Doğan Bey PowerShip and Bonthe solar are far from their assigned Kingtom bus.
- **Nigeria:** 6 plants on satellites SN2/SN10 (ALSCON, Ibom, Snake Island).
- **Togo:** Sheikh Mohamed Blitta solar at (8.3078, 1.0103) snapped to Sokodé bus 223 (82 km) — Problem I Case 2 relocates to bus 460.

## Recommended review order

1. **Bonthe District solar project** (SL, 134 km, bus 254, SN7) — Plant at Bonthe snapped to Kingtom bus 254 (~134 km)
2. **Fekola Mine power station** (ML, 126 km, bus 232, SN0) — Fekola cluster snapped to Manantali bus 232 (~126 km)
3. **Kéita solar project** (NE, 124 km, bus 165, SN5)
4. **Fekola Gold Mine solar farm** (ML, 105 km, bus 232, SN0) — Fekola cluster snapped to Manantali bus 232 (~105 km)
5. **Dogondoutchi solar project** (NE, 101 km, bus 172, SN0)
6. **Kéniéba solar project** (ML, 94 km, bus 232, SN0)
7. **Loulo-Gounkoto complex solar farm** (ML, 93 km, bus 232, SN0) — Loulo cluster snapped to Manantali bus 232 (~93 km)
8. **Sheikh Mohamed Bin Zayed solar farm** (TG, 82 km, bus 223, SN6) — GEM snapped Sheikh Mohamed (Blitta (8.3078, 1.0103)) onto Sokodé bus 223; nearest_original_sn0_tg_bus_no_bus_within_15km
9. **Bo-Kenema solar farm** (SL, 76 km, bus 471, SN7)
10. **Badaguichiri Cement Plant power station** (NE, 62 km, bus 165, SN5) — Cement plant snapped to captive SN5 bus 165 (~62 km)
11. **Senegal solar project** (SN, 51 km, bus 343, SN0)
12. **Gboko Cement power station** (NG, 51 km, bus 84, SN0)

## GeoJSON exports

| File | Content |
|------|---------|
| `problem_j_gem_plants.geojson` | Plant points with assignment metadata |
| `problem_j_gem_assignment_links.geojson` | LineString plant→bus for each assignment |
| `problem_j_gem_review_queue.geojson` | Subset: >50 km, satellite SN, or >75 km |

## CSV

- `problem_j_gem_map_summary.csv` — augmented assignments with `review_priority` and Problem I notes

Open GeoJSON in QGIS or [geojson.io](https://geojson.io).
