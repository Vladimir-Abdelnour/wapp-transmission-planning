# PyPSA-Earth defaults vs study-created parameters

Expanded comparison measured from `wapp_elec.nc` (552 lines · 38,070 route-km · peak load 29,782 MW) against Scenario A stochastic overlays and Scenario B corrections in the WAPP analysis.

| Metric | Value |
|---|---|
| Σ `s_nom` · OSM circuits | **711,178 MVA** |
| Σ `s_nom` · if `N` corrected (intended) | **269,977 MVA** |
| Capacity retained (intended) | **38%** |
| Lines with `N` remapped | **382 / 552** |
| Σ`s_nom` / GEGIS peak (29.8 GW) | **23.9×** |
| Σ`s_nom_B` / Master Plan peak (15.2 GW) | **17.7×** |
| OPF headroom `0.7 · s_nom` OSM | **497,824 MVA** |
| OPF headroom `0.7 · s_nom` intended | **188,984 MVA** |

---

## Overview — three parameter layers

There are **three** layers, not two:

### PyPSA-Earth

Writes lines from OSM + standard conductor types:

\[
s_{\mathrm{nom}} = \sqrt{3} \cdot V \cdot I_{\mathrm{nom}} \cdot N
\qquad
x = x_{\mathrm{per\,km}} \cdot L / N
\]

Network: 552 lines, 38,070 route-km, 525 buses, 95 transformers.

### Scenario A (paper / `main`)

Overwrote those with Athari stochastic impedance and Sadeghian β-ampacity, then cleared `type` so PyPSA would not regenerate from tables.

### Scenario B (corrected)

Drops the stochastic overlay, remaps OSM `num_parallel` **3→1** and **6→2**, and keeps type-based physics. Intended effect: total thermal capacity falls to ~38% of the OSM-inflated total.

### Side-by-side parameter map

| Parameter | PyPSA-Earth default | Scenario A created | Scenario B created |
|---|---|---|---|
| `num_parallel` | `{1:170, 3:263, 6:119}` | OSM as-is | `3→1`, `6→2` → `{1:433, 2:119}` |
| `s_nom` | `√3·V·I·N` from type | `s_nom_max = \|flow\|/β` (Sadeghian) | Type-based; scale with corrected `N`\* |
| `x`, `r` | `x_per_km·L/N` | `x_pu~Exp`; `X/R~Normal` by band | Recalc from type after `N` remap (×3 on remapped) |
| Line `type` | 4 conductor classes | Cleared (`type=""`) | Preserved |
| `s_max_pu` | 0.7 in `elec.nc` | 0.7 | 0.7 constrained OPF; `1e6` free OPF |
| Peak load | 29,782 MW GEGIS | Same snapshot | 15,242 MW Master Plan rescale |
| Generators | 24,102 MW + 6,314 storage | Scale `p_nom` to 30,572 MW + stochastic avail. | Replace with GEM 25,793 MW; €0 / €50 costs |

\*Intended physics. See [Ratings](#3-thermal-ratings-s_nom) for the PyPSA 0.35.2 `s_nom` recalculation quirk.

---

## 1. Circuit counts — the largest network fix

OSM tags produced mostly 3- and 6-circuit lines (**69%** of lines, **67%** of route-km). Scenario B treats those as over-counts and maps them to 1 and 2.

### Line count by circuit count

| Circuits `N` | PyPSA-Earth / A | Scenario B |
|---:|---:|---:|
| 1 | 170 | 433 |
| 2 | 0 | 119 |
| 3 | 263 | 0 |
| 6 | 119 | 0 |

Mapping: **3→1** (263 lines), **6→2** (119 lines); 170 already at 1.

### Route-km by circuit count

| Circuits `N` | PyPSA-Earth / A (km) | Scenario B (km) |
|---:|---:|---:|
| 1 | 12,387 | 33,451 |
| 2 | 0 | 4,619 |
| 3 | 21,064 | 0 |
| 6 | 4,619 | 0 |

Total network length **38,070 km** is unchanged; only parallel count changes.

### Remap intensity by voltage

| Voltage | Remapped / total lines | % of class `s_nom` on remapped lines |
|---|---:|---:|
| 90 kV | 27 / 68 | 69% |
| 110 kV | 10 / 11 | 98% |
| 132 kV | 64 / 120 | 82% |
| 161 kV | 118 / 131 | 98% |
| 225 kV | 63 / 104 | 83% |
| 330 kV | 94 / 104 | 97% |

330 kV: 94/104 lines remapped, carrying **97%** of that class’s thermal capacity under OSM `N`.

### Full OSM circuit audit (`N=6 → 2`)

Source: `num_parallel_osm_check.csv` + `wapp_elec.nc`. All ten audited lines are 330 kV (Nigeria). Overpass spot-check deferred. Values show **intended** `s_nom` and `x` after `N÷3`.

| Line | kV | km | N | `s_nom` (MVA) | `x` (Ω) |
|---|---:|---:|---|---|---|
| 78 | 330 | 49.6 | 6 → 2 | 6636 → 2212 | 2.19 → 6.57 |
| 84 | 330 | 137.2 | 6 → 2 | 6636 → 2212 | 6.06 → 18.18 |
| 85 | 330 | 62.0 | 6 → 2 | 6636 → 2212 | 2.74 → 8.21 |
| 89 | 330 | 16.8 | 6 → 2 | 6636 → 2212 | 0.74 → 2.23 |
| 97 | 330 | 128.9 | 6 → 2 | 6636 → 2212 | 5.69 → 17.08 |
| 98 | 330 | 14.7 | 6 → 2 | 6636 → 2212 | 0.65 → 1.95 |
| 99 | 330 | 17.7 | 6 → 2 | 6636 → 2212 | 0.78 → 2.34 |
| 100 | 330 | 146.3 | 6 → 2 | 6636 → 2212 | 6.46 → 19.38 |
| 102 | 330 | 42.1 | 6 → 2 | 6636 → 2212 | 1.86 → 5.57 |
| 104 | 330 | 49.4 | 6 → 2 | 6636 → 2212 | 2.18 → 6.54 |

---

## 2. Thermal ratings (`s_nom`)

Default ratings scale linearly with circuit count. Remapping `N÷3` therefore cuts `s_nom` by 3× on those lines. System total: **711,178 → 269,977 MVA (−62%)**.

### Median type-based rating by voltage and circuit count (MVA)

| Voltage | N = 1 | N = 3 (OSM common) | N = 6 (OSM inflated) |
|---|---:|---:|---:|
| 161 kV | 180 | 540 | 1,079 |
| 225 kV | 503 | 1,508 | 3,016 |
| 330 kV | 1,106 | 3,318 | 6,636 |

Formula: \(\sqrt{3} \cdot V_{\mathrm{kV}} \cdot I_{\mathrm{nom,kA}} \cdot N\) after `calculate_dependent_values()`.

### Σ `s_nom` by voltage class (MVA)

| Voltage | PyPSA-Earth (OSM N) | Intended after 3→1, 6→2 | Ratio |
|---|---:|---:|---:|
| 66 kV | 1,991 | 664 | 0.33× |
| 90 kV | 13,171 | 7,139 | 0.54× |
| 110 kV | 5,653 | 1,966 | 0.35× |
| 132 kV | 45,420 | 20,645 | 0.45× |
| 161 kV | 94,609 | 33,095 | 0.35× |
| 225 kV | 121,660 | 54,295 | 0.45× |
| 330 kV | 425,810 | 149,310 | 0.35× |

330 kV alone: **426k → 149k MVA (−65%)**.

### Distribution of line ratings (count of lines)

| Rating bin (MVA) | OSM N (default) | Intended B |
|---|---:|---:|
| &lt;200 | 118 | 262 |
| 200–500 | 79 | 81 |
| 500–1k | 134 | 100 |
| 1–2k | 123 | 78 |
| 2–4k | 67 | 31 |
| 4–8k | 31 | 0 |

Mass shifts left: 31 lines at 4–8 GVA disappear; &lt;200 MVA grows 118 → 262.

### Conductor types in `elec.nc`

| Line type | Count | \(I_{\mathrm{nom}}\) (kA) | Used for |
|---|---:|---:|---|
| 243-AL1/39-ST1A 20.0 | 343 | 0.645 | Lower-voltage / default |
| Al/St 240/40 3-bundle 300.0 | 104 | 1.935 | 225 / 330 kV backbone |
| Al/St 240/40 2-bundle 220.0 | 104 | 1.290 | 220-class corridors |
| Al/St 240/40 4-bundle 380.0 | 1 | 2.580 | Extra-high capacity |

### Code quirk on `s_nom` (PyPSA 0.35.2)

> **`correct_num_parallel`** remaps `N` and calls `calculate_dependent_values()`. That updates **`x`, `r`, `b`** from the line type, but leaves pre-set **`s_nom`** unchanged — so ratings stay OSM-inflated while impedance triples.
>
> Tables above show the **intended** physics (also scale `s_nom` by `N_new/N_old`). Fix: multiply `s_nom` by the factor, or clear and recompute from \(\sqrt{3}\cdot V\cdot I\cdot N\).
>
> Verify which path your run actually used before interpreting congestion.

---

## 3. Impedance — default vs Scenario A overlay

### PyPSA-Earth / Scenario B

Deterministic from conductor tables. Per-circuit `x` is fixed by voltage class; parallel circuits divide impedance.

| Voltage | `x` per km (Ω) | After `N÷3` on remapped |
|---|---:|---|
| 132 kV | 0.320 | ×3 on remapped lines |
| 161 kV | 0.320 | ×3 on remapped lines |
| 225 kV | 0.301 | ×3 on remapped lines |
| 330 kV | 0.265 | ×3 on remapped lines |

`r_per_km` example: 330 kV **0.040 Ω/km** — same `1/N` scaling. Source: `line_types` in `wapp_elec.nc`.

### Scenario A stochastic (paper method)

`x_pu ~ Exp(scale)` by voltage band; `X/R ~ Normal(μ,σ)`; convert with \(V^2/S_{\mathrm{base}}\); then clear `type`.

| Band | Lines in nc | `x_pu` Exp scale | X/R ~ N(μ,σ) |
|---|---:|---:|---|
| ≤115 kV | 86 | 0.0295 | 4.47 ± 2.02 |
| ≤138 kV | 120 | 0.0237 | 5.39 ± 2.33 |
| ≤161 kV | 137 | 0.0258 | 6.12 ± 2.02 |
| ≥230 kV | 209 | 0.0153 | 8.69 ± 2.33 |

Ampacity overlay: `s_nom_max = |flow| / β` with \(\beta \in \{0.1,\ldots,0.9\}\) from Sadeghian Fig. 5 conditional PMF — retained only as sensitivity **B′**.

### Power-flow physics

Raising `x` (Scenario B remap) makes corridors electrically longer → less power through that path for a given angle difference. Scenario A’s random `x_pu` draws can make some lines almost short-circuits and others very stiff — a different flow pattern every unseeded run.

---

## 4. Geography — thermal capacity by country

Country attributed via line `bus0`. Nigeria holds **60%** of OSM thermal capacity and takes the largest absolute cut under the circuit remap.

| Country | OSM Σ `s_nom` (MVA) | Intended B (MVA) | Δ (MVA) | Retained |
|---|---:|---:|---:|---:|
| NG · Nigeria | 425,810 | 150,195 | −275,615 | 35% |
| GH · Ghana | 109,745 | 42,755 | −66,990 | 39% |
| CI · Côte d'Ivoire | 69,555 | 28,332 | −41,223 | 41% |
| SN · Senegal | 26,142 | 11,060 | −15,082 | 42% |
| TG · Togo | 21,106 | 7,275 | −13,831 | 34% |
| GN · Guinea | 12,691 | 6,994 | −5,697 | 55% |
| ML · Mali | 9,622 | 4,595 | −5,027 | 48% |
| BJ · Benin | 8,813 | 3,058 | −5,755 | 35% |
| BF · Burkina Faso | 8,064 | 3,157 | −4,907 | 39% |
| SL · Sierra Leone | 6,826 | 3,736 | −3,090 | 55% |
| NE · Niger | 5,383 | 1,991 | −3,392 | 37% |
| LR · Liberia | 4,907 | 4,317 | −590 | 88% |
| GW · Guinea-Bissau | 2,514 | 2,514 | 0 | 100% |

GW unchanged (no inflated circuits). LR keeps 88% — few multi-circuit tags. NG/TG/BJ fall to ~35%. System average retained: **38%**.

---

## 5. Project interventions

Project definitions in `wapp_projects.yaml` create additional parameter changes on top of the Scenario B baseline. Capacities below assume the **intended** `N`-correction has already been applied.

### Corridor thermal capacity under each intervention (MVA)

| Project | OSM `s_nom` on corridor | After N-correct (B baseline) | After project intervention |
|---|---:|---:|---:|
| CI–GH | 1,508 | 503 | 1,106 |
| GH–TG–BJ | 16,590 | 5,530 | 11,060 |
| NG–NE–BF | 1,327 | 442 | 3,318 |
| CLSG | 7,038 | 5,027 | 10,055 |

- **CI–GH & NG–NE–BF** “after project” = 330 kV single-circuit type rating (uprate).
- **GH–TG–BJ & CLSG** = B baseline × `parallel_factor` 2.
- **NG–NE–BF** also adds two new ties not in these totals.

### Project definitions

| Project | Type | Lines / km | OSM N | Parameter change |
|---|---|---|---|---|
| CI–GH | voltage_upgrade | 1 line · 142 km | 3 | 225→330 kV; type 3-bundle 300.0; XFMR `x=0.1` pu, `s_nom=2000` MVA |
| GH–TG–BJ | 2nd circuit (proxy) | 5 lines · 332 km | all 3 | `parallel_factor=2` → `x,r ÷2`, `s_nom ×2` |
| NG–NE–BJ/TG–BF | mixed | 3 uprates · 417 km + 2 ties | all 3 | 132→330 uprate; ties at 330 kV, length = 1.25×haversine |
| CLSG | 2nd circuit (proxy) | 10 lines · 1,266 km | 8×1, 2×3 | `parallel_factor=2` on existing 225 kV CLSG path |

### Placeholder transformers

Every voltage-upgrade step inserts transformers with **`x = 0.1` pu** and **`s_nom = 2,000` MVA** — same values already used for all 95 transformers in `elec.nc`. These are explicitly unsourced placeholders, not measured equipment.

---

## 6. Generation inventory

### Installed capacity — Earth `nc` vs GEM replace

| | PyPSA-Earth `elec.nc` | Scenario B (GEM + kept storage) |
|---|---:|---:|
| Generators | 24,102 MW | 25,793 MW |
| Storage | 6,314 MW | 6,314 MW (kept) |
| **Total** | **30,416 MW** | **32,107 MW** |

Scenario A instead scaled `p_nom` toward the **30,572 MW** WAPP-reported total.

### Earth `nc` fuel mix (`p_nom` &gt; 0)

| Carrier | Capacity (MW) |
|---|---:|
| CCGT | 20,853 |
| Oil | 1,508 |
| Solar | 510 |
| Hydro RoR | 497 |
| Coal | 477 |
| Onwind | 159 |
| Biomass | 97 |

Storage hydro is separate from the generator table above.

### Marginal costs — Earth technology data vs B flat assignment (€/MWh)

| Carrier | PyPSA-Earth median | Scenario B assigned |
|---|---:|---:|
| Hydro / RoR | 0 | 0 |
| Solar | 0.01 | 0 |
| Wind | 0.015 | 0 |
| Biomass | 14.9 | 50 |
| Coal | 28.2 | 50 |
| CCGT / Gas | 38.9 | 50 |
| Oil | 148.9 | 50 |

B zeros hydro/solar/onwind and sets everything else to **50 €/MWh** — collapses the Earth oil–gas spread and raises biomass/coal above their technology-data medians. Plants map to nearest in-country bus within **150 km**.

---

## 7. Operations & objective

### Load & security

| Parameter | PyPSA-Earth / A | Created (B) |
|---|---|---|
| Peak snapshot | 2013-03-16 18:00 | Same hour |
| Peak load | 29,782 MW (GEGIS) | 15,242 MW (Master Plan) |
| `s_max_pu` lines | 0.7 in nc | 0.7 OPF-con; `1e6` OPF-free |
| `s_max_pu` transformers | 1.0 in nc | Forced to 0.7 in OPF-con |
| VOLL | — | 8,000 €/MWh |
| Utilization metric | — | loading / `s_nom`; paper &gt;85% |
| Binding threshold | — | 99.9% of enforced limit |

### Hydro & solver

| Parameter | Default / A | Created (B) |
|---|---|---|
| Hydro units | 20 storage · 6,314 MW | Kept from nc |
| Hydro treatment | as built | `storage_state` · SOC = 50% |
| Hydro sensitivity | — | `opportunity_cost` 25 €/MWh |
| Solver | — | HiGHS |
| Slack tol (Stage B) | — | 1 MW |
| Min reportable Δshed | — | 50 MW |

### Capacity headroom vs demand

| Quantity | Value (MW / MVA) |
|---|---:|
| Σ `s_nom` OSM | 711,178 |
| `0.7 · Σ s_nom` OSM | 497,824 |
| Σ `s_nom` intended B | 269,977 |
| `0.7 · Σ s_nom` B | 188,984 |
| GEGIS peak | 29,782 |
| Master Plan peak | 15,242 |

Even after the intended rating cut, thermal headroom still far exceeds peak demand. Scenario A’s extreme overloads were dominated by OSM `N` inflation (and stochastic tight β ratings), not by a physically short grid relative to Master Plan load.

---

## How to read results

Congestion and overload metrics are dominated by:

1. Whether OSM circuit inflation is removed from **`s_nom`**
2. Whether Scenario A’s stochastic ratings are still applied
3. The demand rescale **29.8 → 15.2 GW**

Impedance changes matter for **flow split**; rating and load changes matter for whether lines look **overloaded**.

---

## Sources

- `model_inputs_bundle/wapp_elec.nc`
- `model_inputs_bundle/num_parallel_osm_check.csv`
- `model_inputs_bundle/wapp_projects.yaml`
- `model_inputs_bundle/custom_powerplants.csv`
- `model_inputs_bundle/study_config.py`
- `model_inputs_bundle/national_peak_mw.yaml`
- WAPP analysis docs: `SCENARIO_AB_PLAN.md`, `DC_POWERFLOW_PLAN.md`
- Measured with **PyPSA 0.35.2**

*Companion interactive view: Cursor canvas `network-params-comparison.canvas.tsx`.*
