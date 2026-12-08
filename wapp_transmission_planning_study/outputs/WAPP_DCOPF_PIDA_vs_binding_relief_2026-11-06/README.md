# PIDA coded projects versus binding-cut relief

This archive compares two scenario sets on the **same** minimum-shedding DC OPF:
coded AUDA-NEPAD PIDA transmission projects (`01_pida_coded_projects`) and a
model-identified **binding-cut relief** package (`02_binding_cutset_relief`).
Snapshot: `2013-03-16 18:00`. Topology: `topology_corrected` (synthetic ties
into SN0; Agadez remains isolated). All shedding numbers are **instantaneous MW
at that hour**, not annual unserved energy.

```
WAPP_DCOPF_PIDA_vs_binding_relief_2026-11-06/
├── README.md
├── 01_pida_coded_projects/
└── 02_binding_cutset_relief/
```

Each numbered folder contains `wapp_peak_load/` (primary, ~16 GW scaled Master
Plan peak) and `pypsa_load/` (~30 GW PyPSA-Earth demand-only sensitivity), each
with `csv/`, `maps/dual_panel/`, `maps/line_loading/`, and
`maps/topology_upgrade/`. Maps have **no titles or footers**; legend (line
loading bands and magenta project lines) and a north arrow only.

---

## Optimization model

### Scope

- **Network:** PyPSA sub-network 0 (interconnected WAPP backbone after topology
  repair), ~560 AC lines with both endpoints in SN0.
- **Generation:** Global Energy Monitor fleet mapped to nearest in-country buses;
  no technology derating, outage rate, or hydro energy limit in this run.
- **Hydraulic units:** Treated as ordinary dispatchable generators
  (`dispatch_generators`), not storage-state reservoirs.
- **Solver:** HiGHS. **Formulation:** linear DC OPF (`s_max_pu = 1.0` on lines
  and transformers unless noted). **Not** security-constrained (N-0 only).

### Stage 1 — primary objective (defines shedding and duals)

**Minimize** the sum of load-shedding generator dispatch over all shedding
generators on SN0 (min Σ p_g over LS generators).

Implementation: every non-shedding generator has `marginal_cost = 0`; each
load-shedding (LS) generator has `marginal_cost = 1`. This is **not** a VOLL
economic dispatch (no €/MWh value of lost load).

**Headline output:** `sn0_min_shed_mw` / `primary_shed_mw` in
`*__dcopf_summary_meta.csv`. **Shed avoided (MW)** for a scenario is baseline
primary shedding minus scenario primary shedding.

### Stage 1 — constraints

1. **DC nodal power balance** at every bus (lossless DC).
2. **Generator limits:** 0 ≤ p_g ≤ p_nom for all generators; no capacity expansion.
3. **Local shedding caps:** for each bus with LS, 0 ≤ LS_b ≤ D_b, where D_b is
   that bus's snapshot demand after load scaling and topology edits. Shedding
   cannot exceed local demand (prevents LS from acting as fictitious export).
4. **Thermal limits:** |f_l| ≤ s_nom on every line and transformer (`s_max_pu =
   1.0` in the constrained case study).

**Sanity check:** unconstrained thermal limits (`s_max_pu` very large) give
**0 MW** SN0 shedding at both load cases — regional nameplate capacity is not
the binding problem; **transfer limits** are.

### Stage 2 — tie-break dispatch (maps and line CSVs only)

After stage 1, a **second** OPF minimizes approximate GEM operating cost while
holding **total** shedding within **0.05 MW** of the stage-1 minimum
(`tie_break = gem_cost_total`). Shedding may shift between buses within that
cap. **Line flows, loading colours, and `p0` in line CSVs come from this second
solve.** **Thermal-limit duals and binding-branch identification come from stage
1** (`*__limiting_branches.csv`).

Dual interpretation: with LS cost = 1, the absolute thermal dual is **MW of
shedding avoided per MW of rating added** on that branch (not a currency
congestion price). Line 183 at WAPP peak has the largest dual (~1.72).

### Supporting metrics (not the objective)

- **Mean / median / P90 loading:** unweighted `|p0|/s_nom` over SN0 lines from
  the second solve. A shift in mean loading without a change in min-shed does
  **not** prove congestion relief.
- **Lines at thermal cap:** count of branches at ~100% loading in the displayed
  dispatch.
- **Congested (>85%):** screen only; binding status is dual-based.

---

## Load cases

| Key | Role | Interconnected load (approx.) |
|-----|------|------------------------------:|
| `wapp_peak` | Primary paper / WAPP synchronized peak | ~15,828 MW |
| `pypsa` | Demand-only sensitivity (same GEM fleet) | ~29,590 MW |

WAPP peak scales 2018 Master Plan country peaks by 16.0/15.2. Pypsa replaces
demand with the PyPSA-Earth / GEGIS 2030 spatial snapshot. See
`OPERATING_CASE.md` in each subfolder.

---

## Scenario definitions

### PIDA coded projects (`01_pida_coded_projects`)

Incremental reinforcement on corridors **already present** in OpenStreetMap:
CI–Ghana 330 kV uprate, coastal GTB second 330 kV circuit, North Core mixed
330 kV, and those three together. CLSG is already in the baseline and is not
an intervention. Details in `SCENARIO_DEFINITIONS.md`.

### Binding-cut relief (`02_binding_cutset_relief`)

**Not PIDA.** Second circuit (`parallel_factor = 2`: rating ×2, impedance ÷2)
on branches whose **stage-1 dual is nonzero** at WAPP-peak baseline:

- Pocket scenarios: north NG 132 kV (183+120), east (192+113), south (193),
  Birnin Kebbi (199), CI 90 kV (333).
- `surveyed_binding`: all seven **OSM** binding lines (excludes synthetic ties).
- `all_binding_relief`: surveyed set plus doubled ratings on
  `tie_sn3_102_295` and `tie_sn10_337_51` after topology repair.

Definitions: `02_binding_cutset_relief/SCENARIO_DEFINITIONS.md`.

---

## Analysis: why PIDA shows zero relief at WAPP peak

At `wapp_peak`, constrained baseline shedding is **1,111.7 MW**
on ~15.8 GW interconnected load (~94% of that shedding is in Nigeria). **Every
PIDA scenario leaves shedding at 1,111.7 MW** (shed avoided = 0). Coastal 330 kV
and the CI–Ghana uprate add capacity **off** the cuts that the OPF prices.
CLSG is already in the baseline and is not part of this scenario set.

Nine branches have nonzero stage-1 duals at WAPP peak:

| Line | Where | Rating (MVA) | Dual (MW/MW) |
|------|-------|-------------:|-------------:|
| 183 | NG 132 kV, buses 42–313 | 147.5 | 1.72 |
| 120 | NG 132 kV, buses 61–42 | 147.5 | 1.00 |
| 192 | NG 132 kV, buses 275–316 | 147.5 | 1.00 |
| 113 | NG 132 kV, buses 275–279 | 147.5 | 1.00 |
| 193 | NG 132 kV, buses 309–481 | 147.5 | 1.00 |
| 199 | NG 132 kV, buses 72–97 (Birnin Kebbi) | 147.5 | 1.00 |
| tie_sn3_102_295 | Synthetic NG 132 kV (topology repair) | 147.5 | 1.00 |
| tie_sn10_337_51 | Synthetic NG 132 kV (topology repair) | 147.5 | 1.00 |
| 333 | CI 90 kV, buses 363–382 | 100.5 | 1.00 |

Source: `01_pida_coded_projects/wapp_peak_load/csv/wapp_peak__baseline__limiting_branches.csv`.
A controlled **+10 MVA** on line 183 alone lowered shedding by **16.9 MW**
(`wapp_peak__rating_and_counterfactual.csv`).

**Integrated Evaluation Framework (IEF) implication:** keep PIDA in the
socio-technical ranking as regional / AfSEM transfer candidates. Use this
amendment to answer a **different** question: *if the goal is minimum served
load at the WAPP synchronized peak, what reinforcements does the same OPF
prioritize?*

---

## Analysis: binding-cut relief results

### WAPP peak — pocket scenarios (each is a separate OPF)

| Amendment scenario | Shed (MW) | Shed avoided (MW) | Notes |
|--------------------|----------:|------------------:|-------|
| NG north 132 kV (183+120) | 900.1 MW | 211.7 MW | Highest leverage; dual ~1.72 on 183. |
| NG Birnin Kebbi (199) | 1,012.1 MW | 99.7 MW | Near North Core geography but existing 132 kV binds, not the coded 330 kV. |
| NG south (193) | 1,036.5 MW | 75.3 MW | Southern pocket. |
| NG east (192+113) | 1,056.2 MW | 55.6 MW | Smaller alone because cuts overlap the northern cluster. |
| CI 90 kV (333) | 1,074.3 MW | 37.4 MW | Only non-Nigerian WAPP-peak binder. |
| All OSM binding (`surveyed_binding`) | 632.1 MW | 479.6 MW | Seven surveyed lines; **preferred** engineering shortlist. |
| All nine (`all_binding_relief`) | 486.7 MW | 625.0 MW | Adds ~145.4 MW avoided vs surveyed set from doubling two **assumed** synthetic ties. |

**Non-additivity:** pocket avoided MW **do not sum** to the combined scenarios.
Each row fixes a different subset while other lines may still bind; relieving the
north pocket changes which eastern lines matter.

**Residual shedding** after all nine: **486.7 MW**. Remaining unserved load
is behind constraints this package does not open (other 132 kV, transformers,
topology not in the nine, or pockets that need in-zone generation). The model
does not claim 625 MW on top of PIDA — it claims that **second-circuiting the
priced cuts** delivers this relief at this hour.

**Synthetic ties:** `tie_sn3_102_295` and `tie_sn10_337_51` are island-repair
links with **representative** ratings. Halving all synthetic tie ratings raised
WAPP-peak shedding by ~185 MW in sensitivity. Treat `surveyed_binding` as the
defensible shortlist unless field data confirm those ties.

### PyPSA sensitivity — two different binding stories

Baseline shedding **12,129.5 MW**. Largest bus-level sheds are in **Guinea,
Guinea-Bissau, Liberia, Mali, Burkina Faso** (`pypsa__baseline__shedding_by_bus.csv`),
not the Nigerian 132 kV pockets that dominate WAPP peak.

- **PIDA North Core** avoids **985.8 MW** — the Sahel **330 kV**
  corridor binds at high demand even though it does nothing at 16 GW peak.
- **Binding-cut relief (all nine)** avoids **528.6 MW** — mostly the
  same NG/CI 132–90 kV cuts as at peak. Residual: **11,600.9 MW**.

North Core and Nigerian 132 kV relief are **complementary at PyPSA load** but
**orthogonal at WAPP peak** (PIDA 0 MW vs amendment up to ~625 MW).

---

## Results tables (full scenario lists)

## WAPP synchronized peak (~16 GW) (`wapp_peak`)

| Package | Scenario | Served (MW) | Shed (MW) | Shed avoided (MW) | Lines at cap | Mean loading |
|---|---|---|---|---|---|---|
| PIDA coded projects | Baseline (no project) | 14,715.8 | 1,111.7 | 0.0 | 20 | 0.293 |
| PIDA coded projects | CI–Ghana | 14,715.8 | 1,111.7 | 0.0 | 24 | 0.301 |
| PIDA coded projects | Ghana–Togo–Benin | 14,715.8 | 1,111.7 | 0.0 | 20 | 0.298 |
| PIDA coded projects | Niger–Benin–Togo–Burkina Faso | 14,715.8 | 1,111.7 | 0.0 | 22 | 0.288 |
| PIDA coded projects | All upgrades | 14,715.8 | 1,111.7 | 0.0 | 22 | 0.295 |
| Binding-cut relief | Baseline (no project) | 14,715.8 | 1,111.7 | 0.0 | 21 | 0.310 |
| Binding-cut relief | NG north 132 kV (183+120) | 14,927.5 | 900.1 | 211.7 | 20 | 0.296 |
| Binding-cut relief | NG east 132 kV (192+113) | 14,771.4 | 1,056.2 | 55.6 | 19 | 0.309 |
| Binding-cut relief | NG south 132 kV (193) | 14,791.0 | 1,036.5 | 75.3 | 21 | 0.311 |
| Binding-cut relief | NG Birnin Kebbi 132 kV (199) | 14,815.5 | 1,012.1 | 99.7 | 21 | 0.299 |
| Binding-cut relief | CI 90 kV (333) | 14,753.2 | 1,074.3 | 37.4 | 21 | 0.303 |
| Binding-cut relief | All OSM binding branches | 15,195.4 | 632.1 | 479.6 | 19 | 0.296 |
| Binding-cut relief | All nine binding branches | 15,340.8 | 486.7 | 625.0 | 19 | 0.297 |

## PyPSA-Earth / GEGIS 2030 (`pypsa`)

| Package | Scenario | Served (MW) | Shed (MW) | Shed avoided (MW) | Lines at cap | Mean loading |
|---|---|---|---|---|---|---|
| PIDA coded projects | Baseline (no project) | 17,460.6 | 12,129.5 | 0.0 | 43 | 0.352 |
| PIDA coded projects | CI–Ghana | 17,460.6 | 12,129.5 | 0.0 | 41 | 0.349 |
| PIDA coded projects | Ghana–Togo–Benin | 17,460.5 | 12,129.6 | -0.1 | 43 | 0.340 |
| PIDA coded projects | Niger–Benin–Togo–Burkina Faso | 18,446.4 | 11,143.7 | 985.8 | 49 | 0.364 |
| PIDA coded projects | All upgrades | 18,422.7 | 11,167.4 | 962.1 | 50 | 0.366 |
| Binding-cut relief | Baseline (no project) | 17,460.6 | 12,129.5 | 0.0 | 41 | 0.357 |
| Binding-cut relief | NG north 132 kV (183+120) | 17,627.5 | 11,962.6 | 166.9 | 38 | 0.350 |
| Binding-cut relief | NG east 132 kV (192+113) | 17,505.6 | 12,084.5 | 45.0 | 41 | 0.356 |
| Binding-cut relief | NG south 132 kV (193) | 17,524.6 | 12,065.5 | 64.0 | 41 | 0.357 |
| Binding-cut relief | NG Birnin Kebbi 132 kV (199) | 17,545.0 | 12,045.1 | 84.4 | 38 | 0.354 |
| Binding-cut relief | CI 90 kV (333) | 17,510.6 | 12,079.4 | 50.1 | 42 | 0.357 |
| Binding-cut relief | All OSM binding branches | 17,871.0 | 11,719.1 | 410.4 | 42 | 0.360 |
| Binding-cut relief | All nine binding branches | 17,989.2 | 11,600.9 | 528.6 | 39 | 0.348 |


---

## Key CSVs

| File | Content |
|------|---------|
| `*__dcopf_summary_meta.csv` | Served, shed, shed avoided, loading screens per scenario |
| `*__baseline__limiting_branches.csv` | Stage-1 duals and loadings (binding identification) |
| `*__baseline__energy_balance.csv` | SN0 load, gen capacity, unconstrained shed check |
| `*__*__shedding_by_bus.csv` | Bus-level shed with `demand_mw` for LS ≤ D audit |
| `*__*__lines.csv` | Geographic line table (`loading` from stage-2 dispatch) |
| `TAM_UTILIZATION_TABLES.md` | Publication-style tables per subfolder |

---

## Operating-case limits

Single hour. N-0 DC. GEM not derated. Hydro not energy-limited. Synthetic-tie
ratings not from utility nameplates. Second-circuit relief is a **modeling
device** (parallel factor 2), not a PIDA scope document. Maps omit titles so
captions live in this README and in manuscript text.

---

## Reproduce

From `wapp_transmission_planning_study/` with `.venv` active:

```bash
../.venv/bin/python scripts/run_dcopf_dual_load_case_study.py \
  --load both --topology-case topology_corrected --basemap none \
  --output-root outputs/dcopf_topology_corrected

../.venv/bin/python scripts/run_dcopf_binding_relief_package.py \
  --load both --basemap none
```

To rebuild this zip without re-solving OPF:

```bash
../.venv/bin/python scripts/run_dcopf_binding_relief_package.py --skip-opf
```
