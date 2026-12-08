# Study timeline

- **28 Jul 2026** — An unpublished draft described a DC model that dispatches generation to raise network utilization. That formulation was not the model solved here. The draft is not in this repository.

- **Aug 2026 — Layer 3** — Minimum load shedding on the interconnected network. Supply marginal cost 0, shedding marginal cost 1. Value of lost load 8000 €/MWh is recorded when shedding generators are created; it is not the objective. Config tie-break `none`. Constrained shedding about 778 MW on the untied backbone; about 775 MW more on electrically isolated satellites.

- **24 Aug 2026** — Archived economic OPF in [`archive/02_legacy_pf_studies/wapp_dc_pf_study/OPF_DECOMPOSITION.md`](../../archive/02_legacy_pf_studies/wapp_dc_pf_study/OPF_DECOMPOSITION.md): 8000 €/MWh value of lost load and the same 0 / 50 €/MWh placeholders in the objective. Not used for the published maps.

- **7 Sep 2026** — First dual-load package, Master Plan load about 15.2 GW ([`archive/03_transmission_study_outputs/2026-09-07_dcopf_masterplan/`](../../archive/03_transmission_study_outputs/2026-09-07_dcopf_masterplan/)).

- **4 Oct 2026** — 16 GW package without island ties. OPF on about 14.82 GW; about 1.22 GW outside the solve ([`archive/03_transmission_study_outputs/2026-10-04_dcopf_as_built_untied/`](../../archive/03_transmission_study_outputs/2026-10-04_dcopf_as_built_untied/)).

- **6 Nov 2026 — Topology-corrected PIDA package** (`outputs/dcopf_topology_corrected/`): false OSM islands tied; Agadez stays out; OPF load 15,828 MW; baseline shedding 1,111.7 MW. Two-stage solve (`gem_cost_total`). PIDA scenarios avoid 0 MW at the WAPP peak.

- **6 Nov 2026 — Binding-cut package** (`outputs/dcopf_binding_relief/`): no PIDA projects. A second circuit edits the existing branch (`s_nom` × 2, `r` and `x` ÷ 2); no new geometry. Five cuts, seven OSM branches: Nigeria north 183+120 (211.7 MW avoided), Nigeria east 192+113 (55.6 MW), Nigeria south 193 (75.3 MW), Birnin Kebbi 199 (99.7 MW), Côte d'Ivoire 333 (37.4 MW). All seven: 479.6 MW. Those seven plus two synthetic repair ties: 625.0 MW. Reinforced branches are drawn in red on the topology and dual-panel maps (loading colors stay blue ≤85% and amber 85–100%).

- **27 Nov 2026 — Hydro dedupe** (`outputs/hydro_deduped_dcopf_2026-11-27/`): 14 double-counted GEM hydro plants removed (5,786 MW); storage units kept. Same two-stage costs. Baseline unmet demand 1,121.1 MW.