# Problem H — Generation vs load bus map

## Bus role counts

| bus_role          |   n_buses |
|:------------------|----------:|
| load_only         |       348 |
| load_and_gen      |        82 |
| transmission_only |        71 |
| gen_only          |        24 |

## Outputs

- `problem_h_gen_load_bus_map.png` — full WAPP, buses coloured by role
- `problem_h_gen_load_bus_map_split.png` — SN0 vs satellites side-by-side
- `problem_h_bus_roles.csv` — per-bus load MW, gen MW, role
- `problem_h_bus_roles.geojson` — for QGIS / geojson.io

**Legend:** red circle = load bus; green triangle = generation bus; purple square = both; grey dot = transmission-only.
