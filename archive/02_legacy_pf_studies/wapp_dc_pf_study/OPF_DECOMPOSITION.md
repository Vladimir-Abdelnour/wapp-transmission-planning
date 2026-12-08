# OPF shedding decomposition

**Setup:** GEM + ECOWAS Master Plan peak (`2013-03-16 18:00`), hydro as `dispatch_generators`, DC OPF (HiGHS), VOLL = 8000 €/MWh.

**Run:**

```bash
cd wapp_dc_pf_study
source .venv/bin/activate
python ../wapp_ac_pf_study/scripts/run_opf_decomposition.py config_opf_decomposition.yaml
```

Outputs: `outputs_opf_decomposition/tables/shedding_decomposition.csv`

Generated: 2026-08-24

---

## The three-way logic

| Case | Network limits | Unmet demand (MW) | Meaning |
|------|----------------|------------------:|---------|
| **1. Unconstrained** | `s_max_pu = 10 000` (effectively infinite) | **775.4** | Topology / island floor — load on electrically isolated sub-networks |
| **2. Constrained baseline** | Corrected `s_nom`, `s_max_pu = 1` | **1554.3** | Island floor + congestion on main WAPP grid |
| **3. Constrained + project** | Same as (2) with PIDA upgrades | **1554.3** (all projects) | No project in this set reduces VOLL shedding |

**Decomposition:**

```
1554.3 − 775.4 ≈ 778.9 MW  →  congestion-constrained shedding on the main island (SN 0)
```

Under **fixed-injection DC PF** (paper primary), unmet demand is also **775 MW** — proportional dispatch never tries to serve congestion-limited load. OPF reveals an additional **~779 MW** that the interconnected network *could* serve with unlimited transfer capacity but *chooses* to shed at VOLL because serving it through congested corridors costs more than 8000 €/MWh (given GEM marginal costs 0/50 €/MWh).

---

## Where shedding occurs

### Island floor (775 MW) — identical in cases 1 and 2

Nine isolated sub-networks (same as fixed PF): Nigeria pockets (673 MW), Côte d’Ivoire (46 MW), Liberia (32 MW), Niger (25 MW). **Main island SN 0: 0 MW** in both unconstrained and constrained cases for this component.

### Congestion component (779 MW) — only when constrained

All **778.9 MW** sits on **main island SN 0**, at **12 load buses**:

| Bus | Country | Shedding (MW) | Location (approx.) |
|-----|---------|--------------:|--------------------|
| 280 | NG | 173.6 | South Nigeria (~5.8°N, 7.4°E) |
| 104 | NG | 153.2 | North-central Nigeria (~11.5°N, 7.3°E) |
| 97 | NG | 94.6 | Northwest Nigeria (~13.0°N, 5.2°E) |
| 340 | NG | 92.9 | North Nigeria (~12.5°N, 8.0°E) |
| 127 | NG | 66.0 | Northeast Nigeria (~11.5°N, 8.2°E) |
| 493 | NG | 60.5 | South Nigeria (~6.4°N, 8.0°E) |
| 313 | NG | 45.6 | North Nigeria (~12.6°N, 7.9°E) |
| 308 | NG | 30.8 | South Nigeria (~5.7°N, 7.5°E) |
| 324 | NG | 30.7 | South Nigeria (~6.3°N, 8.1°E) |
| 113 | NG | 19.9 | North Nigeria (~12.6°N, 6.0°E) |
| 505 | CI | 9.3 | Western CI (~5.4°N, 3.4°W) |
| 382 | CI | 1.9 | Western CI (~5.9°N, 4.2°W) |

These are **load pockets on the connected grid** that OPF finds cheaper to shed than to supply through existing (or project-upgraded) transfer paths at the assumed costs.

---

## Projects: why no restoration (yet)

| Mode | Project | Unmet (MW) | Restored (MW) | Mean loading | >100% lines |
|------|---------|----------:|--------------:|-------------:|------------:|
| unconstrained | Baseline | 775.4 | — | 0.452 | 55† |
| constrained | Baseline | 1554.3 | 0 | 0.278 | 5 |
| constrained | CI–Ghana | 1554.3 | 0 | 0.282 | 6 |
| constrained | Ghana–Togo–Benin | 1554.3 | 0 | 0.282 | 6 |
| constrained | **North Core** | 1554.3 | **0** | 0.274 | 5 |
| constrained | CLSG | 1554.3 | 0 | 0.276 | 7 |
| constrained | All upgrades | 1554.3 | 0 | 0.281 | 7 |

† Unconstrained: flows exceed nominal ratings; loading metrics are not meaningful for congestion reporting.

**North Core** and other PIDA proxies **do** reduce mean loading and overload counts under fixed PF, but **none** lowers OPF VOLL shedding in this implementation. Likely reasons:

1. **Binding constraints** for the 12 shedding buses are not on the corridors these YAML projects upgrade (or upgrades are too small vs. the bottleneck).
2. Several projects are **second-circuit proxies** on corridors already in the baseline — they change ratings slightly but not the economic path to those load pockets.
3. At **VOLL = 8000 €/MWh**, serving remote load may still require routing through other congested paths that projects do not relieve.

**Paper implication:** Line-loading deltas remain useful under fixed PF. For **operational load-serving interpretation**, report the decomposition table above; do not claim MW restored until a project actually moves `unmet_demand_mw` in the constrained OPF column.

---

## Suggested paper framing

> At the representative WAPP peak, **775 MW** of unmet demand is structural (topological islands). Under economic re-dispatch with unlimited transfer capacity, no additional shedding occurs on the main grid. With corrected thermal limits, OPF adds **~779 MW** of voluntary load shedding on the interconnected network — load that is uneconomic to serve through congested paths at documented marginal costs and VOLL = 8000 €/MWh. PIDA transmission proxies in this model reduce line overload metrics under fixed dispatch but **do not** increase load served in OPF at this snapshot; the congestion shedding locates primarily at twelve Nigerian and Ivorian load buses on the main island.

Line loading still reports **how** corridors are used; this decomposition gives **whom** fails to be served and **why** (island vs. congestion).
