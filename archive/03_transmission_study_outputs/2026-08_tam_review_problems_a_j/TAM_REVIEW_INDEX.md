# Tam review — analysis index (Aug 2026)

Read-only diagnostics responding to Tam's validation email. **Main study code unchanged.**

Reference: *West Africa Power Trade Outlook* (Power Africa + Tony Blair Institute) — transfer capacities in Table 1 (2017).

**Status:** ~~B~~, ~~C~~, ~~F~~, ~~G~~, ~~H~~, ~~I~~ resolved (analysis complete). **A**, **D**, **E** documented with research + hydration; follow-up **sensitivity cases** pending Tam sign-off (main pipeline unchanged).

Run all scripts:

```bash
cd wapp_transmission_planning_study
source ../.venv/bin/activate
python scripts/analysis_tam_review/run_all.py
```

The review correspondence is not included. Findings are in the problem notes below.

---

## Problem → findings → recommended action

### A. `num_parallel` correction vs reported interconnector MW

**Tam's question:** Is blanket 3→1 / 6→2 too aggressive? Compare to Outlook transfer capacities.

**Findings** (`problem_a_interconnector_summary.csv`):

| Interconnector | Reported MW | Model MW (after correction) | Ratio | Verdict |
|----------------|------------:|----------------------------:|------:|---------|
| Ghana–Togo | 216 | 513 | 2.4× | Still high; correction helps from 5.5× |
| Côte d'Ivoire–Ghana (line 325) | 280 | 478 | 1.7× | Closest match |
| Côte d'Ivoire–Burkina | 113 | 478 | 4.2× | Same 225 kV corridor over-counted if duplicated |
| Côte d'Ivoire–Mali | 80 | 478 | 6.0× | Thermal >> operational limit |
| Mali–Senegal | 250 | 955 | 3.8× | Two parallel 225 kV paths in model |
| Nigeria–Niger | 80 | 280 | 3.5× | Two 132 kV lines |
| Nigeria–Benin | 210 | 1,051 | 5.0× | 330 kV thermal rating |
| Ghana–Burkina | 182 | 478 | 2.6× | Model 225 kV; Outlook cites 150 kV |

Global Σ `s_nom`: **711k → 270k MVA** (−62%). Uncorrected interconnectors are **5–36×** reported transfer MW; corrected **1.7–6×**.

**Interpretation:** Tam is right that voltage alone does not set transfer capability, and reported MW is **operational/commercial**, not conductor MVA. The correction moves in the right direction but does **not** prove line-by-line OSM `circuits` semantics. Neither extreme (full raw OSM nor blanket ÷3) is fully validated.

**OSM Overpass hydration** (`problem_a_osm_spotcheck.csv`, `PROBLEM_A_OSM_HYDRATE.md`): 13 cross-border ways fetched. Most tagged `cables=3` → **1 circuit** (matches post-blanket model). ML–SN way 1165379044 has `circuits=2`. GH–BF `cables=6` → **2 circuits**. Full operational research: `PROBLEM_A_OSM_AND_OPERATIONS_RESEARCH.md`.

**Recommended actions:**
1. ~~OSM Overpass spot-check on Table 1 corridors~~ — **done** (`problem_a_osm_hydrate.py`).
2. Consider **interconnector-specific** ratings: cap `s_nom` at reported transfer MW where documented (`A_reported_cap_2017` sensitivity, ~1,411 MW aggregate).
3. Keep blanket correction as **interim default** but document as **hypothesis** — do **not** promote as final physics without path-specific audit.
4. Do **not** revert to 711k MVA aggregate without evidence.

---

### ~~B. 14 sub-networks / 775 MW satellite shedding~~ ✓

**Tam's question:** Real WAPP is interconnected; why 13 satellites and 775 MW shed?

**Resolution:** Field validation + Problem I. **775 MW is ~97% OSM false islands**, not real WAPP unserved energy. Case 1 → **25 MW** (SN13 Agadez only); Case 2 → **0 MW**. See **I** for tie manifest and before/after tables.

<details>
<summary>Original findings (Problem B inventory)</summary>

**Findings** (`problem_b_satellite_summary.csv`):

| SN | Country | Load MW | Gen MW | Shed MW | Internal lines | Cross SN0 | Nearest SN0 |
|----|---------|--------:|-------:|--------:|---------------:|----------:|------------:|
| 3 | NG | 295 | 0 | 295 | 0 | 0 | 63 km |
| 10 | NG | 188 | 20 | 168 | 3 | 0 | 16 km |
| 4 | NG | 94 | 0 | 94 | 2 | 0 | 21 km |
| 9 | NG | 82 | 0 | 82 | 3 | 0 | 42 km |
| 11 | CI | 42 | 0 | 42 | 3 | 0 | **6 km** |
| 8 | NG | 33 | 0 | 33 | 4 | 0 | 37 km |
| 1 | LR | 32 | 0 | 32 | 0 | 0 | 105 km |
| 13 | NE | 25 | 0 | 25 | 1 | 0 | 442 km |
| 12 | CI | 4 | 0 | 4 | 0 | 0 | 9 km |

Four satellites are **self-sufficient** (SN2,5,6,7 — industrial/captive/floating).

**Interpretation:** WAPP **synchronous operation** (2023/2025) ≠ PyPSA **graph connectivity**. SN11 (CI, 6 km from backbone) and SN10 (16 km) are strong **OSM/topology gap** candidates. SN3/SN1/SN12 are **orphan buses** (zero lines).

**Recommended actions:**
1. Map each shedding satellite against CLSG / Coastal Backbone / North Core GIS — manual review using `problem_f_spatial_map.png`.
2. Prioritize evidenced tie-lines for SN4, 10, 11 (near-backbone policy).
3. Orphan loads (SN1, 3, 12): redistribute or remove — **sensitivity only** until sourced.
4. Do **not** treat 775 MW as immutable without this review.

</details>

---

### ~~C. 150 kV voltage cutoff~~ ✓

**Tam's question:** Did notebook 150 kV filtering create artificial islands?

**Findings** (`problem_c_network_meta.csv`):

- Embedded build used `threshold_voltage: **51000** (51 kV)`, **not** 150 kV.
- Delivered network has lines at 63–330 kV; **206 lines** are below 150 kV.
- All **cross-border ties are ≥150 kV** in the saved `elec.nc`.
- Cluster config `[17, 50, 100, 150, 236]` refers to **cluster counts**, not kV cutoff.

**Interpretation:** The saved PyPSA-Earth network was **not** built with a 150 kV cut. If Tam's notebook applied 150 kV **post hoc**, that could remove sub-transmission paths and create extra components — but that is **not** what `elec.nc` contains.

**Recommended actions:**
1. ~~Confirm Tam's notebook step: filter lines vs filter buses vs re-export network.~~
2. ~~Compare `elec.nc` to any `final_wapp_network.nc` voltage distributions side-by-side.~~ (Done in Problem G.)
3. No change to main pipeline until notebook filter is documented (optional Tam follow-up only).

---

### D. Load spatial allocation

**Tam's question:** How is ~15 GW Master Plan / ~30 GW PyPSA distributed spatially?

**Findings** (`problem_d_masterplan_scale_factors.csv`):

- **Master Plan:** uniform country scale factor on PyPSA bus shares (`demand.py`).
- **PyPSA native:** GEGIS 2030 SSP2 country totals × GDP+population within country (`build_demand_profiles.py`).
- Worst scale-downs: GW **0.03×**, LR **0.05×**, GN **0.10×**, BF **0.11×**, ML **0.19×**.
- PyPSA **over-allocates** low-electrification countries by up to **32×** (Guinea-Bissau).

Tam's **~16 GW current peak** sits between Master Plan (15.2 GW) and PyPSA (29.8 GW). WAPP press release (June 2026) now anchors D2 as a **served operational benchmark**, not a 2030 forecast.

**Hydrated outputs:** `problem_d_country_sanity_check.csv`, `problem_d_focus_bus_load_cases.csv`, `problem_d_load_case_comparison.csv`, `PROBLEM_D_LOAD_CASE_RESEARCH.md`, `PROBLEM_D_LOAD_CASE_HYDRATE.md`.

**Three load cases (decision):**

| Case | Total MW | Definition |
|------|----------|------------|
| D0 | ~29.8 GW | PyPSA native GEGIS 2030 — stress/planning upper bound |
| D1 | ~15.2 GW | Master Plan country totals × PyPSA bus shares |
| D2 | ~16.0 GW | D1 × 1.052632 (16.0/15.2) — operational-aligned sensitivity |

Focus buses: Iseyin (102) and Amuwo (336) remain spatial QA flags; topology Case 2 redistributes some of this load.

**Recommended actions:**
1. Present **D0 / D1 / D2** in appendix — **tables ready**; await Tam's preferred primary case for the study year.
2. Document that spatial shares come from GEGIS GDP/pop — **not** grid access or utility data.
3. Country-specific spatial keys — future work; do **not** use D1/D2 scalar as a substitute for spatial QA.
4. Do **not** pick Master Plan solely because it is lower.

---

### E. GEM generation spatial allocation

**Tam's question:** Are plants on reasonable buses?

**Findings** (`problem_e_gem_by_country.csv`):

- Method: nearest in-country bus ≤ **150 km**.
- **17 plants on satellite SNs** (NG: 6, NE: 3, TG: 2, SL: 6) — mostly small.
- ML median distance **72 km**; several plants **>100 km** from assigned bus.
- SL plants up to **134 km** from bus.

**Visual complement — Problem J:** `problem_j_gem_assignment_map.png`, `problem_j_gem_satellite_and_mislocation.png`, GeoJSON layers. See `PROBLEM_J_GEM_VISUAL.md`.

**Recommended actions:**
1. Review far assignments in `problem_e_gem_assignments.csv` (>50 km) — use Problem J maps.
2. Consider substation snapping using `all_clean_substations.geojson` (`problem_j_gem_substation_snap_hypothesis.png`).
3. Flag SL/GW satellite gen/load co-location in map review.

---

### ~~F. Spatial map~~ ✓

**Outputs:**
- `problem_f_spatial_map.png`
- `problem_f_lines.geojson`, `problem_f_loads.geojson`, `problem_f_generators.geojson`

Use for Tam's requested visual sanity check before settling baseline.

---

### ~~G. Tam notebook topology vs study (51 kV `elec.nc`)~~ ✓

**Tam's question:** Did the 51 kV notebook network avoid the satellite/sub-network issue we see?

**Findings** (`PROBLEM_G_TOPOLOGY_COMPARE.md`):

- Tam `networks/elec.nc` and our `wapp_elec.nc` are **byte-identical** (same SHA256).
- `final_wapp_network.nc` has **identical** bus/line topology and sub-network assignments — only line params/dispatch differ.
- **All three have 14 PyPSA sub-networks** (SN0 + SN1–13) — same as our study.
- Graph connectivity: **67 components** (lines only) → **14 components** (lines + transformers). Transformers merge low-voltage pockets into SN0; satellites still have **zero lines/transformers** to SN0.
- Tam native peak load: **28,004 MW on SN0**, **1,778 MW on satellites** — satellites exist in Tam's network too.
- Tam notebook prints **"interconnected load"** = loads where `sub_network == '0'` — satellites excluded from headline metrics.
- Tam uses **slack generators** per sub-network; our study uses **explicit load shedding** — that's why we surface 775 MW unserved.

**Optional contrast:** `elec_s_150.nc` (150-bus clustered export) has only **6 sub-networks** — not the same as the 51 kV build.

**Implication:** The satellite issue is **inherited from PyPSA-Earth**, not introduced by our pipeline. Tam did not "face" it because of accounting (SN0 filter + slack), not because the topology differs.

---

### ~~H. Generation vs load bus map~~ ✓

**Outputs:**
- `problem_h_gen_load_bus_map.png` — full WAPP, buses coloured by role
- `problem_h_gen_load_bus_map_split.png` — SN0 backbone vs satellites side-by-side
- `problem_h_bus_roles.csv`, `problem_h_bus_roles.geojson`

**Bus role counts (primary case: GEM + Master Plan):**

| Role | Buses |
|------|------:|
| Load only | 348 |
| Load + generation | 82 |
| Transmission-only | 71 |
| Generation only | 24 |

**Legend:** red circle = load bus; green triangle = generation bus; purple square = both; grey dot = transmission-only. Marker size ∝ √(MW).

Satellites are mostly **load-only** red dots with no tie to SN0; SN0 carries the bulk of purple (load+gen) hubs along coastal corridors.

---

### ~~I. Topology-corrected cases (field-validated OSM false islands)~~ ✓

**Tam's question:** Real WAPP is interconnected; is 775 MW satellite shedding real unserved energy?

**Action (this study, analysis layer only):** three diagnostic cases on GEM + Master Plan. Default `config.yaml` is **unchanged**.

| Case | Name | Purpose |
|------|------|---------|
| 0 | `as_built` | Current `elec.nc` + GEM + Master Plan — documents the bug; matches Tam topology |
| 1 | `topology_corrected` | Field-validated synthetic ties for SN1,3,4,6,7,8,9,10,11,12; SN2/SN5 excluded from interconnected stats; SN13 isolated |
| 2 | `topology_spatial_qa` | Case 1 + SN3/SN10 load redistribution + SN6/SN11/SN10 generator QA + optional NESCO (SN8) + optional SONICHAR on SN13 only |

**Findings** (`PROBLEM_I_TOPOLOGY_CORRECTION.md`, GEM + Master Plan island-floor dispatch):

| Case | PyPSA sub-networks | Satellite shed MW |
|------|-------------------:|------------------:|
| 0 as_built | 14 | **775.4** |
| 1 topology_corrected | 4 (backbone + SN13 + SN2 + SN5) | **25.2** (SN13 only) |
| 2 topology_spatial_qa | 4 | **0.0** (SONICHAR on SN13) |

All ten field-validated ties merged. SN6 bus 223 and SN7 buses 254/471 are on the backbone. SN13 remains isolated (never tied). SN2/SN5 loads zeroed from interconnected stats (149 + 32 MW) but buses kept.

**Method:** one same-voltage synthetic line per satellite on the **shortest bus-pair gap**, not Problem B’s centroid→nearest SN0. SN7 is tied at **470–13 (~6 km, 161 kV)** — there is no SN0 bus within 5 km of Kingtom. SN3 uses 132 kV bus 295 rather than 330 kV bus 480.

**Interpretation for Tam:** 11 of 13 satellites are OSM-disconnected transmission nodes. Case 1 removes **750 MW** of artificial shedding. Only Agadez (SN13) is a real non-WAPP island. SN6 (Sokodé CEB) and SN7 (Kingtom Powership) stay interconnected. SN2 (ALSCON) and SN5 (Badaguichiri) remain captive exclusions. Default `config.yaml` is unchanged.

**Outputs:** `PROBLEM_I_TOPOLOGY_CORRECTION.md`, `problem_i_tie_line_manifest.csv`, `problem_i_subnetwork_before_after.csv`, `problem_i_shedding_delta.csv`, optional `problem_i_topology_corrected.nc`.

Run: `python scripts/analysis_tam_review/problem_i_topology_correction.py`

---

## Suggested order of work

1. ~~**Review map + satellite table** with Tam (Problem B/F) — 1 meeting.~~
2. ~~**OSM circuit audit** on 8 interconnectors (Problem A) — Overpass hydration complete; operational-cap sensitivity next.~~
3. **Agree load case** (D0 vs D1 vs D2) with Tam — tables ready (`problem_d_load_case_comparison.csv`).
4. ~~**Topology evidence** for near-backbone islands (Problem B) — **Problem I implements field-validated ties as an analysis-layer case, not the default pipeline.**~~
5. **Then** revisit whether to modify `correct_num_parallel` logic or add interconnector caps.
6. Optional: run `problem_i_topology_correction.py --run-opf` on Case 1; promote Case 1 to study primary only with explicit sign-off.

---

## File inventory

| Problem | Markdown | Key CSV | Status |
|---------|----------|---------|--------|
| A | `PROBLEM_A_INTERCONNECTOR_CAPACITY.md`, `PROBLEM_A_OSM_AND_OPERATIONS_RESEARCH.md`, `PROBLEM_A_OSM_HYDRATE.md` | `problem_a_interconnector_summary.csv`, `problem_a_osm_spotcheck.csv` | Documented + OSM hydrated |
| ~~B~~ | ~~`PROBLEM_B_SATELLITE_INVENTORY.md`~~ | ~~`problem_b_satellite_summary.csv`~~ | ✓ |
| ~~C~~ | ~~`PROBLEM_C_VOLTAGE_THRESHOLD.md`~~ | ~~`problem_c_network_meta.csv`~~ | ✓ |
| D | `PROBLEM_D_LOAD_SPATIAL.md`, `PROBLEM_D_LOAD_CASE_RESEARCH.md`, `PROBLEM_D_LOAD_CASE_HYDRATE.md` | `problem_d_load_case_comparison.csv`, `problem_d_country_sanity_check.csv`, `problem_d_focus_bus_load_cases.csv` | Documented + hydrated |
| E | `PROBLEM_E_GEM_SPATIAL.md` | `problem_e_gem_assignments.csv` | Open |
| J | `PROBLEM_J_GEM_VISUAL.md` | `problem_j_gem_assignment_map.png`, GeoJSON | Open (visual complement to E) |
| ~~F~~ | ~~`PROBLEM_F_SPATIAL_MAP.md`~~ | ~~`problem_f_spatial_map.png`~~ | ✓ |
| ~~G~~ | ~~`PROBLEM_G_TOPOLOGY_COMPARE.md`~~ | ~~`problem_g_subnetwork_by_network.csv`~~ | ✓ |
| ~~H~~ | ~~`PROBLEM_H_GEN_LOAD_BUS_MAP.md`~~ | ~~`problem_h_gen_load_bus_map.png`~~ | ✓ |
| ~~I~~ | ~~`PROBLEM_I_TOPOLOGY_CORRECTION.md`~~ | ~~`problem_i_tie_line_manifest.csv`~~ | ✓ |

The Power Africa outlook PDF and its text extract are not in this repository. Cite *West African Power Trade Outlook* (Power Africa Senior Advisors Group Programme Report).
