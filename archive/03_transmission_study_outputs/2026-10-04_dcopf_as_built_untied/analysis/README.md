# DC OPF analysis for Tam's review

These files explain the dual-load min-shed results. The paper primary load is
`wapp_peak` (~16 GW). `pypsa` (~30 GW) is the sensitivity. Mean utilization is the
average of `|p0| / s_nom`. A line is congested when that fraction is above 0.85.

## How to read the shedding memos

`SHEDDING_DECOMPOSITION.md` separates SN0 optimal shedding from island fixed-dispatch
shedding. The megawatt totals are similar. Agadez is part of the island total,
not the SN0 total. Satellites never enter the SN0 OPF.

`PYPSA_SHED_EXPLAINER.md` is the high-load case. Capacity on SN0 exceeds load, and
unconstrained shedding is about zero, so the constrained shed is a delivery limit.

## How to read the congestion tables

For each project, `*__congestion_delta__*.csv` classifies every line as alleviated,
newly congested, still congested, or below 85% in both solves. The summary CSV rolls
that up and joins min-shed from the package meta table. Top-15 files keep the lines
with the largest loading change in each direction. Niger–Benin–Togo–Burkina Faso on
the PyPSA load is the case where min-shed falls and the congested count rises.

## Files

- [SHEDDING_DECOMPOSITION.md](SHEDDING_DECOMPOSITION.md)
- [shedding_decomposition_wapp_peak_baseline.csv](shedding_decomposition_wapp_peak_baseline.csv)
- [PYPSA_SHED_EXPLAINER.md](PYPSA_SHED_EXPLAINER.md)
- [pypsa_baseline_shedding_by_bus.csv](pypsa_baseline_shedding_by_bus.csv)
- [pypsa_baseline_energy_balance.csv](pypsa_baseline_energy_balance.csv)
- [wapp_peak__project_congestion_summary.csv](wapp_peak__project_congestion_summary.csv)
- [wapp_peak__congestion_delta__ci_ghana.csv](wapp_peak__congestion_delta__ci_ghana.csv)
- [wapp_peak__ci_ghana__top_congestion_changes.csv](wapp_peak__ci_ghana__top_congestion_changes.csv)
- [wapp_peak__congestion_delta__ghana_togo_benin.csv](wapp_peak__congestion_delta__ghana_togo_benin.csv)
- [wapp_peak__ghana_togo_benin__top_congestion_changes.csv](wapp_peak__ghana_togo_benin__top_congestion_changes.csv)
- [wapp_peak__congestion_delta__nigeria_niger_benin_togo_burkina.csv](wapp_peak__congestion_delta__nigeria_niger_benin_togo_burkina.csv)
- [wapp_peak__nigeria_niger_benin_togo_burkina__top_congestion_changes.csv](wapp_peak__nigeria_niger_benin_togo_burkina__top_congestion_changes.csv)
- [wapp_peak__congestion_delta__clsg.csv](wapp_peak__congestion_delta__clsg.csv)
- [wapp_peak__clsg__top_congestion_changes.csv](wapp_peak__clsg__top_congestion_changes.csv)
- [wapp_peak__congestion_delta__all_upgrades.csv](wapp_peak__congestion_delta__all_upgrades.csv)
- [wapp_peak__all_upgrades__top_congestion_changes.csv](wapp_peak__all_upgrades__top_congestion_changes.csv)
- [pypsa__project_congestion_summary.csv](pypsa__project_congestion_summary.csv)
- [pypsa__congestion_delta__ci_ghana.csv](pypsa__congestion_delta__ci_ghana.csv)
- [pypsa__ci_ghana__top_congestion_changes.csv](pypsa__ci_ghana__top_congestion_changes.csv)
- [pypsa__congestion_delta__ghana_togo_benin.csv](pypsa__congestion_delta__ghana_togo_benin.csv)
- [pypsa__ghana_togo_benin__top_congestion_changes.csv](pypsa__ghana_togo_benin__top_congestion_changes.csv)
- [pypsa__congestion_delta__nigeria_niger_benin_togo_burkina.csv](pypsa__congestion_delta__nigeria_niger_benin_togo_burkina.csv)
- [pypsa__nigeria_niger_benin_togo_burkina__top_congestion_changes.csv](pypsa__nigeria_niger_benin_togo_burkina__top_congestion_changes.csv)
- [pypsa__congestion_delta__clsg.csv](pypsa__congestion_delta__clsg.csv)
- [pypsa__clsg__top_congestion_changes.csv](pypsa__clsg__top_congestion_changes.csv)
- [pypsa__congestion_delta__all_upgrades.csv](pypsa__congestion_delta__all_upgrades.csv)
- [pypsa__all_upgrades__top_congestion_changes.csv](pypsa__all_upgrades__top_congestion_changes.csv)

## Check against Tam's numeric examples

| Load | Project | Δ min-shed (MW) | Lines >85% | Example |
|------|---------|----------------:|------------|---------|
| pypsa | Niger–Benin–Togo–Burkina Faso | -1,050.8 | 98 → 106 | -1,050 MW, 98 → 106 (matches) |
| pypsa | All upgrades | -1,043.6 | 98 → 100 | -1,044 MW, 98 → 100 (matches) |
| wapp_peak | Niger–Benin–Togo–Burkina Faso | -6.2 | 38 → 37 | 0 MW, 33 → 35 (differs) |
| wapp_peak | All upgrades | -6.2 | 38 → 37 | 0 MW, 33 → 36 (differs) |

PyPSA reproduces the review examples: Niger–Benin–Togo–Burkina Faso
cuts about 1,050 MW of shedding while lines above 85% rise from 98 to 106,
and all-upgrades cuts about 1,044 MW while the count goes from 98 to 100.

The 33 → 35 and 33 → 36 counts are the Master Plan audit package at ~15.2 GW
(`archive/2025-09-07_masterplan_pre_wapp_peak/masterplan_load/`), where min-shed is flat at
777.7 MW. At `wapp_peak` (~16.0 GW) the same projects are solved on a higher
load, so the baseline congested count and the megawatt deltas above are the
new results. The shed change stays within about 6 MW.
