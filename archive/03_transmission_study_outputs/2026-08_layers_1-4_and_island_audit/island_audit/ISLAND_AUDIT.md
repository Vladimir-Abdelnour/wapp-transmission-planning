# Island topology audit

**Case:** `gen_gem__load_masterplan__tx_baseline`  
**Study:** `wapp_transmission_planning_study` (does not modify archived factorial outputs)

## Summary

| Metric | Value | Boundary |
|--------|------:|----------|
| Sub-networks | 14 (SN0 main + 13 satellites) | whole_system |
| SN0 (backbone) load | 14080.9 MW | sn0 |
| Satellite load (SN1–13) | 1161.1 MW | whole_system |
| **Total shedding** | **775.4 MW** | whole_system |
| SN0 shedding (this solve) | 0.0 MW | sn0 |
| Shedding islands | 9 | whole_system |
| Self-sufficient satellites | 4 | whole_system |

**Statement:** Island shedding is proven electrical isolation (`cross_SN0 = 0` on every shedding satellite). It is **not** yet proven that every island is a modelling error. Baseline PIDA layers do not auto-merge islands.

## Disposition summary

| SN | Class | Country | Shed (MW) | Internal lines | Cross SN0 | Nearest SN0 (km) | Recommendation |
|----|-------|---------|----------:|----------------:|----------:|----------------:|----------------|
| 1 | zero_line_orphans | LR | 31.9 | 0 | 0 | 105.3 | FIX or REDISTRIBUTE LOAD — orphan bus, zero lines |
| 2 | self_sufficient | NG | 0.0 | 1 | 0 | 61.1 | EXCLUDE — ALSCON captive smelter (NG industrial island) |
| 3 | zero_line_orphans | NG | 295.5 | 0 | 0 | 63.3 | FIX or REDISTRIBUTE LOAD — orphan bus, zero lines |
| 4 | near_backbone_pockets | NG | 93.9 | 2 | 0 | 20.5 | FIX TIE or EXCLUDE — load pocket, no SN0 connection |
| 5 | self_sufficient | NE | 0.0 | 0 | 0 | 99.3 | EXCLUDE — Badaguichiri cement captive plant (NE) |
| 6 | self_sufficient | TG | 0.0 | 0 | 0 | 55.4 | VERIFY/EXCLUDE — Sheikh Mohamed solar mini-grid (TG) |
| 7 | self_sufficient | SL | 0.0 | 4 | 0 | 64.0 | EXCLUDE — Doğan Bey PowerShip (SL floating asset) |
| 8 | remote_local | NG | 33.1 | 4 | 0 | 36.9 | FIX TIE or EXCLUDE — load pocket, no SN0 connection |
| 9 | remote_local | NG | 82.1 | 3 | 0 | 42.0 | FIX TIE or EXCLUDE — load pocket, no SN0 connection |
| 10 | near_backbone_pockets | NG | 168.1 | 3 | 0 | 15.8 | VERIFY TIE — local gen but no link to SN0 |
| 11 | near_backbone_pockets | CI | 42.0 | 3 | 0 | 6.1 | FIX TIE or EXCLUDE — load pocket, no SN0 connection |
| 12 | zero_line_orphans | CI | 3.7 | 0 | 0 | 9.1 | FIX or REDISTRIBUTE LOAD — orphan bus, zero lines |
| 13 | remote_local | NE | 25.2 | 1 | 0 | 442.0 | FIX TIE or EXCLUDE — load pocket, no SN0 connection |

## Shedding islands (detail)

### SN1 — 31.9 MW shed (LR×1)

- **Centroid:** 6.655°N, -9.386°E
- **Handling class:** `zero_line_orphans`
- **Buses:** 23
- **Load / gen / storage:** 31.9 / 0.0 / 0.0 MW
- **Topology:** 0 internal lines, 0 lines to SN0, 0 transformers
- **Nearest SN0 bus:** 22 @ 105.3 km
- **Disposition:** FIX or REDISTRIBUTE LOAD — orphan bus, zero lines

**Loads:**
- `23` @ bus 23: 31.9 MW (6.655N, -9.386E, 225 kV)

**No lines** — single orphan bus.

### SN3 — 295.5 MW shed (NG×1)

- **Centroid:** 7.966°N, 3.610°E
- **Handling class:** `zero_line_orphans`
- **Buses:** 102
- **Load / gen / storage:** 295.5 / 0.0 / 0.0 MW
- **Topology:** 0 internal lines, 0 lines to SN0, 0 transformers
- **Nearest SN0 bus:** 480 @ 63.3 km
- **Disposition:** FIX or REDISTRIBUTE LOAD — orphan bus, zero lines

**Loads:**
- `102` @ bus 102: 295.5 MW (7.966N, 3.610E, 132 kV)

**No lines** — single orphan bus.

### SN4 — 93.9 MW shed (NG×3)

- **Centroid:** 7.602°N, 4.205°E
- **Handling class:** `near_backbone_pockets`
- **Buses:** 120, 331, 492
- **Load / gen / storage:** 93.9 / 0.0 / 0.0 MW
- **Topology:** 2 internal lines, 0 lines to SN0, 0 transformers
- **Nearest SN0 bus:** 291 @ 20.5 km
- **Disposition:** FIX TIE or EXCLUDE — load pocket, no SN0 connection

**Loads:**
- `120` @ bus 120: 38.7 MW (7.628N, 4.155E, 132 kV)
- `331` @ bus 331: 37.8 MW (7.452N, 4.038E, 132 kV)
- `492` @ bus 492: 17.4 MW (7.727N, 4.420E, 132 kV)

**Internal lines:**
- `237`: 120—492, 132 kV, 37.1 km, s_nom=147 MVA
- `239`: 331—120, 132 kV, 24.7 km, s_nom=147 MVA

### SN8 — 33.1 MW shed (NG×5)

- **Centroid:** 9.520°N, 8.809°E
- **Handling class:** `remote_local`
- **Buses:** 300, 301, 302, 303, 483
- **Load / gen / storage:** 33.1 / 0.0 / 0.0 MW
- **Topology:** 4 internal lines, 0 lines to SN0, 0 transformers
- **Nearest SN0 bus:** 290 @ 36.9 km
- **Disposition:** FIX TIE or EXCLUDE — load pocket, no SN0 connection

**Loads:**
- `483` @ bus 483: 10.0 MW (9.388N, 8.681E, 132 kV)
- `300` @ bus 300: 6.0 MW (9.481N, 8.874E, 132 kV)
- `301` @ bus 301: 5.9 MW (9.405N, 8.728E, 132 kV)
- `303` @ bus 303: 5.7 MW (9.783N, 8.864E, 132 kV)
- `302` @ bus 302: 5.6 MW (9.545N, 8.895E, 132 kV)

**Internal lines:**
- `161`: 300—301, 132 kV, 20.3 km, s_nom=147 MVA
- `162`: 301—483, 132 kV, 6.0 km, s_nom=147 MVA
- `163`: 302—300, 132 kV, 7.7 km, s_nom=147 MVA
- `164`: 303—302, 132 kV, 28.7 km, s_nom=147 MVA

### SN9 — 82.1 MW shed (NG×4)

- **Centroid:** 11.251°N, 11.271°E
- **Handling class:** `remote_local`
- **Buses:** 310, 312, 485, 486
- **Load / gen / storage:** 82.1 / 0.0 / 0.0 MW
- **Topology:** 3 internal lines, 0 lines to SN0, 0 transformers
- **Nearest SN0 bus:** 477 @ 42.0 km
- **Disposition:** FIX TIE or EXCLUDE — load pocket, no SN0 connection

**Loads:**
- `486` @ bus 486: 37.2 MW (11.703N, 11.072E, 132 kV)
- `310` @ bus 310: 20.1 MW (10.947N, 11.358E, 132 kV)
- `312` @ bus 312: 14.8 MW (11.483N, 11.227E, 132 kV)
- `485` @ bus 485: 10.0 MW (10.872N, 11.427E, 132 kV)

**Internal lines:**
- `176`: 310—312, 132 kV, 66.2 km, s_nom=147 MVA
- `181`: 310—485, 132 kV, 11.6 km, s_nom=147 MVA
- `182`: 312—486, 132 kV, 31.1 km, s_nom=147 MVA

### SN10 — 168.1 MW shed (NG×4)

- **Centroid:** 6.454°N, 3.237°E
- **Handling class:** `near_backbone_pockets`
- **Buses:** 336, 337, 338, 339
- **Load / gen / storage:** 188.1 / 20.0 / 0.0 MW
- **Topology:** 3 internal lines, 0 lines to SN0, 0 transformers
- **Nearest SN0 bus:** 51 @ 15.8 km
- **Disposition:** VERIFY TIE — local gen but no link to SN0

**GEM on island:**
- `gem_168_Snake_Island_Integrated_Free_Zone_solar_` — 20.0 MW (solar)

**Loads:**
- `336` @ bus 336: 123.0 MW (6.486N, 3.058E, 132 kV)
- `338` @ bus 338: 31.8 MW (6.460N, 3.211E, 132 kV)
- `339` @ bus 339: 22.1 MW (6.456N, 3.290E, 132 kV)
- `337` @ bus 337: 11.3 MW (6.412N, 3.388E, 132 kV)

**Internal lines:**
- `251`: 336—338, 132 kV, 19.5 km, s_nom=295 MVA
- `252`: 337—339, 132 kV, 17.6 km, s_nom=147 MVA
- `253`: 338—339, 132 kV, 7.1 km, s_nom=295 MVA

### SN11 — 42.0 MW shed (CI×4)

- **Centroid:** 5.353°N, -3.430°E
- **Handling class:** `near_backbone_pockets`
- **Buses:** 369, 380, 381, 503
- **Load / gen / storage:** 42.0 / 0.0 / 0.0 MW
- **Topology:** 3 internal lines, 0 lines to SN0, 0 transformers
- **Nearest SN0 bus:** 505 @ 6.1 km
- **Disposition:** FIX TIE or EXCLUDE — load pocket, no SN0 connection

**Loads:**
- `369` @ bus 369: 32.8 MW (5.574N, -3.169E, 90 kV)
- `503` @ bus 503: 4.5 MW (5.274N, -3.573E, 90 kV)
- `380` @ bus 380: 3.8 MW (5.284N, -3.466E, 90 kV)
- `381` @ bus 381: 0.9 MW (5.280N, -3.513E, 90 kV)

**Internal lines:**
- `314`: 369—503, 90 kV, 64.2 km, s_nom=101 MVA
- `331`: 380—381, 90 kV, 5.3 km, s_nom=101 MVA
- `332`: 381—503, 90 kV, 5.4 km, s_nom=101 MVA

### SN12 — 3.7 MW shed (CI×1)

- **Centroid:** 6.229°N, -5.203°E
- **Handling class:** `zero_line_orphans`
- **Buses:** 386
- **Load / gen / storage:** 3.7 / 0.0 / 0.0 MW
- **Topology:** 0 internal lines, 0 lines to SN0, 0 transformers
- **Nearest SN0 bus:** 400 @ 9.1 km
- **Disposition:** FIX or REDISTRIBUTE LOAD — orphan bus, zero lines

**Loads:**
- `386` @ bus 386: 3.7 MW (6.229N, -5.203E, 90 kV)

**No lines** — single orphan bus.

### SN13 — 25.2 MW shed (NE×2)

- **Centroid:** 18.001°N, 7.598°E
- **Handling class:** `remote_local`
- **Buses:** 407, 412
- **Load / gen / storage:** 25.2 / 0.0 / 0.0 MW
- **Topology:** 1 internal lines, 0 lines to SN0, 0 transformers
- **Nearest SN0 bus:** 173 @ 442.0 km
- **Disposition:** FIX TIE or EXCLUDE — load pocket, no SN0 connection

**Loads:**
- `407` @ bus 407: 15.3 MW (17.290N, 7.839E, 132 kV)
- `412` @ bus 412: 9.9 MW (18.711N, 7.356E, 132 kV)

**Internal lines:**
- `385`: 407—412, 132 kV, 187.2 km, s_nom=147 MVA

## Self-sufficient satellites

### SN2 (NG) — 148.9 MW load, 369.0 MW gen

- `gem_65_ALSCON_Smelter_power_plant` — 90.0 MW (gas)
- `gem_66_ALSCON_Smelter_power_plant` — 90.0 MW (gas)
- `gem_93_Ibom_power_station` — 63.0 MW (gas)
- `gem_94_Ibom_power_station` — 63.0 MW (gas)
- `gem_95_Ibom_power_station` — 63.0 MW (gas)
- **Disposition:** EXCLUDE — ALSCON captive smelter (NG industrial island)

### SN5 (NE) — 31.7 MW load, 38.5 MW gen

- `gem_134_Badaguichiri_Cement_Plant_power_station` — 30.0 MW (other)
- `gem_198_Kéita_solar_project` — 2.5 MW (solar)
- `gem_199_Malbaza_solar_project` — 6.0 MW (solar)
- **Disposition:** EXCLUDE — Badaguichiri cement captive plant (NE)

### SN6 (TG) — 28.6 MW load, 50.0 MW gen

- `gem_178_Sheikh_Mohamed_Bin_Zayed_solar_farm` — 30.0 MW (solar)
- `gem_179_Sheikh_Mohamed_Bin_Zayed_solar_farm` — 20.0 MW (solar)
- **Disposition:** VERIFY/EXCLUDE — Sheikh Mohamed solar mini-grid (TG)

### SN7 (SL) — 156.4 MW load, 214.8 MW gen

- `gem_17_Makeni_Bioethanol_Plant_power_station` — 32.0 MW (biomass)
- `gem_131_Doğan_Bey_PowerShip_power_station` — 162.0 MW (gas)
- `gem_210_Bo-Kenema_solar_farm` — 5.0 MW (solar)
- `gem_211_Bonthe_District_solar_project` — 8.8 MW (solar)
- `gem_212_Newton_SL_solar_project` — 6.0 MW (solar)
- `gem_213_Port_Loko_District_solar_project` — 1.0 MW (solar)
- **Disposition:** EXCLUDE — Doğan Bey PowerShip (SL floating asset)

## Implications for backbone analysis

- Shedding islands in this audit have **zero lines to SN0** — the island floor is topological, not an SN0 thermal bottleneck.
- PIDA projects cannot reduce this floor without evidenced ties or in-country load redistribution (see `docs/ISLAND_HANDLING.md`).
- Layers 2–4 use **SN0** as the PIDA analysis boundary. Satellites remain in whole-system accounting only.
- Baseline runs apply **no** topology corrections.
