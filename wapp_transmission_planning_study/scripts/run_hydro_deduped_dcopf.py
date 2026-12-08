#!/usr/bin/env python3
"""Hydro-deduped WAPP peak DC OPF. Writes a new folder; does not touch older outputs."""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import numpy as np
import pandas as pd

STUDY_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = STUDY_ROOT.parent
if str(STUDY_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDY_ROOT))

from src.accounting import load_mw, shedding_mw
from src.backbone import extract_backbone_network, sn0_bus_index
from src.min_shed import power_balance_residual_mw, run_min_shed_opf
from src.projects import apply_reconductor, load_projects
from src.scenarios import build_case
from src.study import default_logger, load_study_config, prepare_base
from src.topology_corrections import (
    apply_topology_case,
    current_backbone_buses,
    original_sn_of_bus,
)

OUTPUT_DIR = STUDY_ROOT / "outputs" / "hydro_deduped_dcopf_2026-11-27"
EARTH_PLANTS = REPO_ROOT / "model_inputs_bundle" / "pypsa_earth_powerplants.csv"
RELIEF_YAML = STUDY_ROOT / "data" / "wapp_binding_relief_projects.yaml"
BINDING_TIES = ["tie_sn3_102_295", "tie_sn10_337_51"]
BINDING_SHADOW_MW = 1e-4


def opf_cfg(cfg: dict) -> dict:
    out = copy.deepcopy(cfg)
    hydro = dict(out.get("hydro_opf") or {})
    out["hydro"] = {**out.get("hydro", {}), **hydro}
    out["power_flow"] = dict(out["power_flow"])
    out["power_flow"]["method"] = "dc_opf"
    return out


def installed_rows(n, buses: set[str] | None) -> pd.DataFrame:
    rows: list[dict] = []
    gens = n.generators.loc[~n.generators.index.astype(str).str.startswith("load_shedding")]
    if buses is not None and len(gens):
        gens = gens[gens.bus.astype(str).isin(buses)]
    for name, row in gens.iterrows():
        bus = str(row.bus)
        rows.append(
            {
                "component": "Generator",
                "unit": str(name),
                "bus": bus,
                "country": str(n.buses.at[bus, "country"]),
                "carrier": str(row.carrier),
                "mw": float(row.p_nom),
            }
        )
    stores = n.storage_units
    if buses is not None and len(stores):
        stores = stores[stores.bus.astype(str).isin(buses)]
    for name, row in stores.iterrows():
        bus = str(row.bus)
        rows.append(
            {
                "component": "StorageUnit",
                "unit": str(name),
                "bus": bus,
                "country": str(n.buses.at[bus, "country"]),
                "carrier": str(row.carrier),
                "mw": float(row.p_nom),
            }
        )
    return pd.DataFrame(rows)


def aggregate_capacity(rows: pd.DataFrame, boundary: str, stage: str) -> pd.DataFrame:
    if rows.empty:
        return pd.DataFrame(columns=["boundary", "stage", "country", "carrier", "mw", "n_units"])
    grouped = rows.groupby(["country", "carrier"], as_index=False).agg(
        mw=("mw", "sum"),
        n_units=("mw", "size"),
    )
    grouped.insert(0, "stage", stage)
    grouped.insert(0, "boundary", boundary)
    return grouped


def bus_set(index) -> set[str]:
    return {str(b) for b in index}


def sn_counts(buses: set[str]) -> pd.DataFrame:
    rows = []
    for bus in sorted(buses, key=lambda b: (len(b), b)):
        rows.append({"bus": bus, "original_subnetwork": original_sn_of_bus(bus)})
    detail = pd.DataFrame(rows)
    if detail.empty:
        return detail
    summary = (
        detail.groupby("original_subnetwork", as_index=False)
        .agg(n_buses=("bus", "size"))
        .sort_values("original_subnetwork")
    )
    summary["buses"] = summary["original_subnetwork"].map(
        lambda sn: ",".join(sorted(detail.loc[detail.original_subnetwork == sn, "bus"], key=lambda b: int(b)))
    )
    return summary


def prepare_network(base_nc, cfg, projects, load_key: str, tx: str, *, reinforce_binding_ties: bool):
    n, manifest = build_case(base_nc, cfg, "gem", load_key, tx, projects)
    paper_buses = bus_set(sn0_bus_index(n))
    n = apply_topology_case(n, "topology_corrected")
    reinforced: list[str] = []
    if reinforce_binding_ties:
        missing = [lid for lid in BINDING_TIES if lid not in n.lines.index]
        if missing:
            raise RuntimeError(f"Binding tie lines missing after topology repair: {missing}")
        apply_reconductor(n, BINDING_TIES, 2.0)
        reinforced = list(BINDING_TIES)
    n.determine_network_topology()
    solved, bb_meta = extract_backbone_network(n)
    run_buses = bus_set(solved.buses.index)
    return {
        "whole": n,
        "solved": solved,
        "manifest": manifest,
        "paper_buses": paper_buses,
        "run_buses": run_buses,
        "backbone_meta": bb_meta,
        "reinforced_ties": reinforced,
    }


def line_loading_frame(n) -> pd.DataFrame:
    snap = n.snapshots[0]
    if n.lines.empty or n.lines_t.p0.empty:
        return pd.DataFrame(columns=["line_id", "loading", "p0_mw", "s_nom_mva", "country_a", "country_b"])
    p0 = n.lines_t.p0.loc[snap].reindex(n.lines.index).astype(float)
    s_nom = n.lines.s_nom.astype(float).replace(0, np.nan)
    loading = p0.abs() / s_nom
    bus0 = n.lines.bus0.astype(str)
    bus1 = n.lines.bus1.astype(str)
    buses = n.buses.copy()
    buses.index = buses.index.astype(str)
    frame = pd.DataFrame(
        {
            "line_id": n.lines.index.astype(str),
            "bus0": bus0.to_numpy(),
            "bus1": bus1.to_numpy(),
            "s_nom_mva": n.lines.s_nom.to_numpy(dtype=float),
            "p0_mw": p0.to_numpy(dtype=float),
            "loading": loading.to_numpy(dtype=float),
            "country_a": buses.reindex(bus0)["country"].astype(str).to_numpy(),
            "country_b": buses.reindex(bus1)["country"].astype(str).to_numpy(),
            "v_nom_kv": n.lines.v_nom.to_numpy(dtype=float),
        }
    )
    return frame.sort_values("loading", ascending=False, na_position="last").reset_index(drop=True)


def dispatch_by_country_carrier(n) -> pd.DataFrame:
    snap = n.snapshots[0]
    rows = []
    if not n.generators_t.p.empty:
        p = n.generators_t.p.loc[snap]
        for name, mw in p.items():
            if str(name).startswith("load_shedding"):
                continue
            val = float(mw)
            if abs(val) < 1e-6:
                continue
            bus = str(n.generators.at[name, "bus"])
            rows.append(
                {
                    "component": "Generator",
                    "country": str(n.buses.at[bus, "country"]),
                    "carrier": str(n.generators.at[name, "carrier"]),
                    "mw": val,
                }
            )
    if not n.storage_units.empty and not n.storage_units_t.p.empty:
        sp = n.storage_units_t.p.loc[snap]
        for name, mw in sp.items():
            val = float(mw)
            if abs(val) < 1e-6:
                continue
            bus = str(n.storage_units.at[name, "bus"])
            rows.append(
                {
                    "component": "StorageUnit",
                    "country": str(n.buses.at[bus, "country"]),
                    "carrier": str(n.storage_units.at[name, "carrier"]),
                    "mw": val,
                }
            )
    if not rows:
        return pd.DataFrame(columns=["component", "country", "carrier", "mw"])
    return pd.DataFrame(rows)


def shedding_by_country(n, shedding_map: dict) -> dict[str, float]:
    out: dict[str, float] = {}
    for name, mw in shedding_map.items():
        val = float(mw)
        if val < 1e-4:
            continue
        if name not in n.generators.index:
            continue
        bus = str(n.generators.at[name, "bus"])
        country = str(n.buses.at[bus, "country"])
        out[country] = out.get(country, 0.0) + val
    return out


def cost_table(n) -> pd.DataFrame:
    rows = []
    if not n.generators.empty:
        for (carrier, mc), grp in n.generators.groupby(
            [n.generators.carrier.astype(str), n.generators.marginal_cost.astype(float)]
        ):
            rows.append(
                {
                    "component": "Generator",
                    "carrier": carrier,
                    "marginal_cost_eur_per_mwh": float(mc),
                    "n_units": int(len(grp)),
                    "p_nom_mw": float(grp.p_nom.sum()),
                }
            )
    if not n.storage_units.empty:
        for (carrier, mc), grp in n.storage_units.groupby(
            [n.storage_units.carrier.astype(str), n.storage_units.marginal_cost.astype(float)]
        ):
            rows.append(
                {
                    "component": "StorageUnit",
                    "carrier": carrier,
                    "marginal_cost_eur_per_mwh": float(mc),
                    "n_units": int(len(grp)),
                    "p_nom_mw": float(grp.p_nom.sum()),
                }
            )
    return pd.DataFrame(rows).sort_values(["component", "marginal_cost_eur_per_mwh", "carrier"])


def nearest_earth_name(bus_country: str, lat: float, lon: float, p_nom: float, earth: pd.DataFrame) -> dict:
    same = earth[earth["Country"].astype(str) == str(bus_country)].copy()
    if same.empty:
        return {"earth_name": "", "earth_distance_km": np.nan, "earth_capacity_mw": np.nan}
    dlat = np.radians(same["lat"].astype(float) - lat)
    dlon = np.radians(same["lon"].astype(float) - lon)
    lat0 = np.radians(lat)
    lat1 = np.radians(same["lat"].astype(float))
    a = np.sin(dlat / 2) ** 2 + np.cos(lat0) * np.cos(lat1) * np.sin(dlon / 2) ** 2
    dist = 6371.0 * 2 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))
    same = same.assign(_km=dist, _cap_gap=(same["Capacity"].astype(float) - p_nom).abs())
    same = same.sort_values(["_km", "_cap_gap"])
    best = same.iloc[0]
    second_km = float(same.iloc[1]["_km"]) if len(same) > 1 else np.nan
    accept = float(best["_km"]) <= 30.0 and float(best["_cap_gap"]) <= 1.0
    ambiguous = accept and np.isfinite(second_km) and (second_km - float(best["_km"])) < 5.0 and float(same.iloc[1]["_cap_gap"]) <= 1.0
    return {
        "earth_name": "" if (not accept or ambiguous) else str(best["Name"]),
        "earth_distance_km": round(float(best["_km"]), 3),
        "earth_capacity_mw": float(best["Capacity"]),
        "earth_name_ambiguous": bool(ambiguous),
    }


def reservoir_inventory(n, removed: pd.DataFrame, earth: pd.DataFrame, inflow_meta: dict) -> pd.DataFrame:
    snap_inflow = inflow_meta.get("snapshot_inflow_mw") or {}
    missing = set(inflow_meta.get("storage_units_missing_inflow_series") or [])
    removed_by_su = removed.set_index("storage_unit") if len(removed) else pd.DataFrame()
    rows = []
    for name, row in n.storage_units.iterrows():
        bus = str(row.bus)
        p_nom = float(row.p_nom)
        lat = float(n.buses.at[bus, "y"])
        lon = float(n.buses.at[bus, "x"])
        country = str(n.buses.at[bus, "country"])
        earth_hit = nearest_earth_name(country, lat, lon, p_nom, earth)
        gem_name = ""
        removed_mw = np.nan
        if len(removed_by_su) and str(name) in removed_by_su.index:
            gem_name = str(removed_by_su.at[str(name), "gem_name"])
            removed_mw = float(removed_by_su.at[str(name), "removed_mw"])
        max_hours = float(row.max_hours)
        soc = float(row.state_of_charge_initial)
        rows.append(
            {
                "storage_unit": str(name),
                "plant_name": gem_name or earth_hit["earth_name"],
                "name_source": "gem_match" if gem_name else ("pypsa_earth_powerplants.csv" if earth_hit["earth_name"] else ""),
                "country": country,
                "bus": bus,
                "lat": lat,
                "lon": lon,
                "kept_mw": p_nom,
                "gem_duplicate_removed_mw": removed_mw,
                "duplicate_removed": bool(gem_name),
                "max_hours": max_hours,
                "state_of_charge_initial_mwh": soc,
                "efficiency_dispatch": float(row.efficiency_dispatch),
                "snapshot_inflow_mw": snap_inflow.get(str(name), np.nan),
                "inflow_series_in_elec_nc": str(name) not in missing,
                "marginal_cost_eur_per_mwh": float(row.marginal_cost),
                "earth_distance_km": earth_hit["earth_distance_km"],
                "earth_name_ambiguous": earth_hit.get("earth_name_ambiguous", False),
            }
        )
    return pd.DataFrame(rows).sort_values(["duplicate_removed", "country", "plant_name"], ascending=[False, True, True])


def write_readme(
    path: Path,
    removed: pd.DataFrame,
    reservoirs: pd.DataFrame,
    capacity: pd.DataFrame,
    cases: pd.DataFrame,
    membership: pd.DataFrame,
    costs: pd.DataFrame,
    cfg: dict,
) -> None:
    named = reservoirs[reservoirs["duplicate_removed"]].copy()
    kept_mw = float(named["kept_mw"].sum()) if len(named) else 0.0
    removed_mw = float(removed["removed_mw"].sum()) if len(removed) else 0.0
    other = reservoirs[~reservoirs["duplicate_removed"]]
    other_mw = float(other["kept_mw"].sum()) if len(other) else 0.0
    min_hours = np.nan
    if len(reservoirs):
        eff = reservoirs["efficiency_dispatch"].replace(0, np.nan)
        hours_at_pnom = reservoirs["state_of_charge_initial_mwh"] / (reservoirs["kept_mw"] / eff)
        min_hours = float(hours_at_pnom.min())
    run_members = membership[membership["boundary"] == "run_boundary"]
    paper_members = membership[membership["boundary"] == "paper_sn0"]
    outside = membership[membership["boundary"] == "outside_run_boundary"]

    def _sns(frame: pd.DataFrame) -> str:
        if frame.empty:
            return "(none)"
        parts = [f"SN{row.original_subnetwork} ({int(row.n_buses)} buses)" for row in frame.itertuples()]
        return ", ".join(parts)

    cap_lines = []
    totals = capacity[capacity["country"] == "TOTAL"]
    for _, row in totals.sort_values(["boundary", "carrier"]).iterrows():
        cap_lines.append(
            f"| {row.boundary} | {row.carrier} | {row.before_mw:,.1f} | {row.after_mw:,.1f} | {row.delta_mw:,.1f} |"
        )

    case_lines = []
    for _, row in cases.iterrows():
        case_lines.append(
            "| {case} | {load:,.1f} | {unmet:,.1f} | {n85} | {mean:.3f} | {gas:,.1f} | {bind} |".format(
                case=row["case"],
                load=row["solved_load_mw"],
                unmet=row["unmet_mw"],
                n85=int(row["n_lines_above_85pct"]) if pd.notna(row["n_lines_above_85pct"]) else "",
                mean=row["mean_line_loading"] if pd.notna(row["mean_line_loading"]) else float("nan"),
                gas=row["gas_dispatch_mw"] if pd.notna(row["gas_dispatch_mw"]) else float("nan"),
                bind=int(row["n_binding_lines"]) if pd.notna(row["n_binding_lines"]) else "",
            )
        )

    removed_lines = []
    for _, row in removed.sort_values("gem_name").iterrows():
        removed_lines.append(
            f"| {row.gem_name} | {row.country} | {row.removed_mw:,.1f} | {row.storage_unit} | {row.bus} | {row.site_distance_km:.2f} |"
        )

    gem = cfg.get("gem", {})
    hydro = cfg.get("hydro", {})
    pf = cfg.get("power_flow", {})
    cost_rows = []
    for _, row in costs.iterrows():
        cost_rows.append(
            f"| {row.component} | {row.carrier} | {row.marginal_cost_eur_per_mwh:.1f} | {int(row.n_units)} | {row.p_nom_mw:,.1f} |"
        )

    text = f"""# Hydro-deduped DC OPF

This folder is a new run. Older packages under `outputs/` were not rewritten.

## Hydro fix

GEM hydro plants that also exist as PyPSA-Earth hydro `StorageUnit`s were counted twice: once from `data/custom_powerplants.csv` and once from `model_inputs_bundle/wapp_elec.nc`. The GEM generator is removed. The storage unit is kept, with its `p_nom`, `max_hours`, and inflow series.

Match rule, in `src/generation.py`: fuel maps to carrier `hydro`, and exactly one storage unit in the same country has capacity within {cfg.get("hydro_dedupe", {}).get("capacity_tolerance_mw", 0.05)} MW. Distance from the GEM coordinates to that bus is stored on the row. The {cfg.get("hydro_dedupe", {}).get("max_site_distance_km", 50)} km figure is used only if several storage units share the capacity. Gouina is the far site: the GEM coordinate and the storage bus differ by about 51 km, and the 140 MW Mali unit is unique.

Removed **{len(removed)}** GEM generators, **{removed_mw:,.1f} MW**. The kept storage units for those plants total **{kept_mw:,.1f} MW**.

| Plant removed | Country | MW removed | Storage unit kept | Bus | Site distance (km) |
|---|---|---:|---|---|---:|
{chr(10).join(removed_lines)}

Six other hydro storage units in `wapp_elec.nc` have no GEM conventional-storage twin, so nothing was removed for them. They stay in the model at **{other_mw:,.1f} MW**. Names in `reservoirs_kept.csv` for those units come from the nearest same-country hydro row in `model_inputs_bundle/pypsa_earth_powerplants.csv` when that row is within 30 km and 1 MW. Otherwise the name is blank.

Kainji is the storage unit at 760 MW. The GEM Kainji generator (760 MW) is the row removed above.

## What the OPF does with the reservoir

`config.yaml` `hydro_opf.treatment` is `reservoir_inflow`. `src/prepare.py` leaves the storage units in the network. For this one snapshot it sets `cyclic_state_of_charge` to false and `state_of_charge_initial` to {hydro.get("soc_initial_frac", 0.5)} times `p_nom * max_hours` (the fraction already in config). Inflow for the snapshot `{cfg.get("peak_snapshot")}` stays on the unit.

That initial energy covers at least **{min_hours:,.1f} hours** at `p_nom` on the smallest reservoir in this fleet (`state_of_charge_initial / (p_nom / efficiency_dispatch)`). The hourly inflow is in the energy balance and does not set the power limit. The power limit is `p_nom`. `efficiency_dispatch`, `efficiency_store`, `p_min_pu`, and `max_hours` are the values stored in `wapp_elec.nc` (dispatch efficiency 0.9, store efficiency 0, `p_min_pu` 0). One storage unit has no inflow time series; its static inflow is 0. See `reservoirs_kept.csv`.

## Network boundary

The solve is the same one used for the topology-corrected package: build the GEM / WAPP-peak case, tie the field-validated OSM islands (`topology_corrected`), then keep the connected component extracted by `extract_backbone_network` (PyPSA sub-network `"0"` after that repair). Agadez is not tied. Captive SN2 and SN5 stay off this component; their loads are zeroed by the existing topology routine and are not OPF demand.

- Paper SN0, before ties: { _sns(paper_members) }
- Boundary solved: { _sns(run_members) }
- Original sub-networks not in the solve: { _sns(outside) }

Bus lists are in `boundary_membership.csv`. Capacity below uses these same bus sets. The paper SN0 set is `sn0_bus_index` before the ties. The solved boundary is the bus set of the network passed to `n.optimize`.

## Installed capacity (MW)

Load-shedding generators are excluded. Hydro storage counts as carrier `hydro`. `delta_mw` is after minus before.

| Boundary | Carrier | Before | After | Delta |
|---|---|---:|---:|---:|
{chr(10).join(cap_lines)}

Country and carrier detail: `capacity_by_country.csv`.

## Cases

All rows use the deduped fleet. The first seven are the WAPP peak load (`wapp_peak`: Master Plan 2018 peaks times 16/15.2). The last row keeps that fleet and replaces demand with the PyPSA-Earth snapshot in `wapp_elec.nc`. Thermal limits are `|flow| <= s_nom` except the unconstrained row, which sets `s_max_pu` to {pf.get("opf_unconstrained_s_max_pu")}.

Each solve has two stages (`src/min_shed.py`):

1. Minimum sum of load shedding. Shedding at a bus cannot exceed that bus's demand.
2. GEM operating cost, with total shedding held within 0.05 MW of stage 1.

Unmet demand in the table is stage 1, in MW at the snapshot, on the solved boundary. Lines above 85% and mean loading are unweighted `|p0| / s_nom` on AC lines in the stage-2 dispatch. Mean loading does not include transformers. Binding lines are stage-1 thermal duals with absolute shadow price above {BINDING_SHADOW_MW}. Gas dispatch is stage-2 generator output whose carrier is `gas`.

| Case | Solved load (MW) | Unmet (MW) | Lines > 85% | Mean loading | Gas (MW) | Binding lines |
|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(case_lines)}

Country splits: `unmet_by_country.csv`, `gas_by_country.csv`. Line list: `lines_above_85.csv`.

## Marginal costs

Two different cost vectors are used. Neither is a fuel-price forecast.

**Stage 1, minimum shedding.** `run_min_shed_opf` calls `apply_min_shed_costs(n, ls_cost=1.0)`. Every generator and every storage unit gets `marginal_cost = 0`. Each load-shedding generator gets `marginal_cost = 1.0`. `config.yaml` `min_shed_opf.ls_marginal_cost` is also 1.0; this call passes the literal 1.0 and does not read that key. `config.yaml` `power_flow.voll_eur_per_mwh` is {pf.get("voll_eur_per_mwh")}. `add_load_shedding` in `src/prepare.py` writes that number onto the shedding generators, and stage 1 replaces it with 1.0 before the solve. The 1.0 weight is a penalty for unserved energy, not a value of lost load.

**Stage 2, dispatch given that shedding total.** `restore_gem_costs` in `src/min_shed.py` reads `config.yaml`:

- `gem.marginal_cost_vre` = {gem.get("marginal_cost_vre")} €/MWh for carriers `solar`, `onwind`, `offwind`, `hydro`, `ror`, and for hydro storage units
- `gem.marginal_cost_thermal` = {gem.get("marginal_cost_thermal")} €/MWh for every other carrier

Those two numbers are placeholders in the study config. They are not PyPSA technology-data medians. PyPSA's default generator `marginal_cost` is 0; the GEM step in `src/generation.py` writes the placeholders; stage 1 clears them; stage 2 writes them again. Hydro storage in `wapp_elec.nc` already has `marginal_cost` 0. `reservoir_inflow` sets it to `hydro_opf.opportunity_cost_eur_per_mwh` = {cfg.get("hydro_opf", {}).get("opportunity_cost_eur_per_mwh")} before stage 1 sets it to 0.

Load-shedding `marginal_cost` is set to 0 in stage 2. The shedding total is capped by a constraint, not by price.

Fuel strings are mapped in `src/generation.py` `_carrier_from_fuel`. The key `gas` is tested before `oil`. A GEM fuel string that contains both gas and oil is carrier `gas`.

Costs on the baseline network after stage 2 (what the cost-minimising dispatch saw):

| Component | Carrier | €/MWh | Units | Capacity (MW) |
|---|---|---:|---:|---:|
{chr(10).join(cost_rows)}

## What depends on these costs

Stage 1 does not use the 0 / 50 €/MWh split. **Total unmet demand** and **which lines have a nonzero thermal dual** come from stage 1. They move when capacity, demand, or line ratings change. They do not move because gas is priced at 50 rather than some other positive number, as long as shedding stays more expensive than every supply unit (here, 1 versus 0).

**Gas output** and the split among oil, coal, biomass, and `other` come from stage 2. Every one of those carriers has the same 50 €/MWh placeholder, so the solver has no fuel-price reason to prefer gas. The gas MW in the table is the stage-2 solution, not a unique merit order. Hydro, solar, and wind are priced at 0, so they are used before that thermal block when the network can carry them.

**Lines above 85% and mean line loading** are measured on the stage-2 flows. They can change when the equal-cost thermal split changes which side of a corridor the power comes from. They are not the binding-line list. The binding list is the stage-1 duals in `binding_lines.csv`.

## Caveats

- One hour, snapshot `{cfg.get("peak_snapshot")}`. Unmet demand is MW at that hour, not annual energy.
- No forced-outage rate and no renewable availability profile. Reservoir energy does not bind in this single hour because the initial state of charge is half of `p_nom * max_hours`.
- The ~30 GW row is the PyPSA-Earth demand already stored on that snapshot. Generation is the same deduped GEM-plus-reservoir fleet, not a 2030 build plan.
- Synthetic ties use the ratings already coded in `src/topology_corrections.py`. This run does not refit them.
- The nine-line case is the seven OSM circuits in `data/wapp_binding_relief_projects.yaml` (`surveyed_binding`) plus a second circuit on `{BINDING_TIES[0]}` and `{BINDING_TIES[1]}`, which is the same set as the earlier binding-relief package.
"""
    path.write_text(text, encoding="utf-8")


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    cfg = opf_cfg(load_study_config(STUDY_ROOT / "config.yaml"))
    if cfg.get("hydro", {}).get("treatment") != "reservoir_inflow":
        raise RuntimeError(
            "Expected hydro.treatment reservoir_inflow after merging hydro_opf, "
            f"got {cfg.get('hydro', {}).get('treatment')!r}"
        )
    logger = default_logger(cfg, "hydro_deduped_dcopf")
    base_nc, projects, prov = prepare_base(cfg, logger)
    relief_projects = load_projects(RELIEF_YAML)
    logger.info("Base network %s (%s)", base_nc, prov.get("source") if isinstance(prov, dict) else prov)

    cfg_before = copy.deepcopy(cfg)
    cfg_before["hydro_dedupe"] = dict(cfg_before.get("hydro_dedupe") or {})
    cfg_before["hydro_dedupe"]["enabled"] = False

    logger.info("Building capacity networks")
    before = prepare_network(base_nc, cfg_before, projects, "wapp_peak", "baseline", reinforce_binding_ties=False)
    after = prepare_network(base_nc, cfg, projects, "wapp_peak", "baseline", reinforce_binding_ties=False)

    paper_code = bus_set(
        b for b in before["whole"].buses.index if original_sn_of_bus(str(b)) == "0"
    )
    if paper_code != before["paper_buses"]:
        raise RuntimeError("Paper SN0 from sub-network 0 does not match buses outside SATELLITE_BUSES")
    if before["run_buses"] != after["run_buses"] or before["paper_buses"] != after["paper_buses"]:
        raise RuntimeError("Topology bus sets changed when hydro dedupe changed")
    backbone_now = bus_set(current_backbone_buses(after["whole"]))
    if backbone_now != after["run_buses"]:
        raise RuntimeError(
            "extract_backbone_network buses differ from the component that contains original SN0: "
            f"only in extract {sorted(after['run_buses'] - backbone_now)[:12]}, "
            f"only in backbone {sorted(backbone_now - after['run_buses'])[:12]}"
        )

    dedupe = after["manifest"]["generation"]["hydro_dedupe"]
    removed = pd.DataFrame(dedupe["removed"])
    if removed.empty or len(removed) != 14:
        raise RuntimeError(f"Expected 14 removed GEM hydro plants, got {0 if removed.empty else len(removed)}")
    removed_mw = float(removed["removed_mw"].sum())
    if abs(removed_mw - 5786.0) > 0.1:
        raise RuntimeError(f"Removed hydro MW {removed_mw} is not 5786")
    kainji = removed[removed["gem_name"].str.contains("Kainji", case=False)]
    if len(kainji) != 1 or abs(float(kainji.iloc[0]["removed_mw"]) - 760.0) > 0.1:
        raise RuntimeError(f"Kainji removal was not a single 760 MW generator: {kainji.to_dict('records')}")
    stores = after["whole"].storage_units
    kainji_store = stores[np.isclose(stores.p_nom.astype(float), 760.0)]
    if len(kainji_store) != 1:
        raise RuntimeError("Expected one 760 MW storage unit for Kainji")
    if any("Kainji" in str(g) for g in after["whole"].generators.index):
        raise RuntimeError("GEM Kainji generator is still on the network")

    earth = pd.read_csv(EARTH_PLANTS)
    earth = earth[earth["Fueltype"].astype(str).str.contains("Hydro", case=False)]
    inflow_meta = after["manifest"].get("hydro") or {}
    reservoirs = reservoir_inventory(after["whole"], removed, earth, inflow_meta)
    named = reservoirs[reservoirs["duplicate_removed"]]
    if abs(float(named["kept_mw"].sum()) - 5786.0) > 0.1:
        raise RuntimeError("Kept duplicate-plant storage is not 5786 MW")

    boundaries = {
        "whole_system": None,
        "paper_sn0": after["paper_buses"],
        "run_boundary": after["run_buses"],
    }
    cap_parts = []
    for boundary, buses in boundaries.items():
        cap_parts.append(aggregate_capacity(installed_rows(before["whole"], buses), boundary, "before"))
        cap_parts.append(aggregate_capacity(installed_rows(after["whole"], buses), boundary, "after"))
    cap_long = pd.concat(cap_parts, ignore_index=True)
    cap = cap_long.pivot_table(
        index=["boundary", "country", "carrier"],
        columns="stage",
        values="mw",
        aggfunc="sum",
        fill_value=0.0,
    ).reset_index()
    cap["delta_mw"] = cap["after"] - cap["before"]
    cap = cap.rename(columns={"before": "before_mw", "after": "after_mw"})
    total_rows = []
    for boundary, grp in cap.groupby("boundary"):
        total_rows.append(
            {
                "boundary": boundary,
                "country": "TOTAL",
                "carrier": "ALL",
                "before_mw": float(grp["before_mw"].sum()),
                "after_mw": float(grp["after_mw"].sum()),
                "delta_mw": float(grp["delta_mw"].sum()),
            }
        )
        for carrier, sub in grp.groupby("carrier"):
            total_rows.append(
                {
                    "boundary": boundary,
                    "country": "TOTAL",
                    "carrier": carrier,
                    "before_mw": float(sub["before_mw"].sum()),
                    "after_mw": float(sub["after_mw"].sum()),
                    "delta_mw": float(sub["delta_mw"].sum()),
                }
            )
    capacity = pd.concat([cap, pd.DataFrame(total_rows)], ignore_index=True)
    capacity = capacity.sort_values(["boundary", "country", "carrier"]).reset_index(drop=True)

    whole_buses = bus_set(after["whole"].buses.index)
    membership_parts = []
    for label, buses in (
        ("paper_sn0", after["paper_buses"]),
        ("run_boundary", after["run_buses"]),
        ("outside_run_boundary", whole_buses - after["run_buses"]),
        ("whole_system", whole_buses),
    ):
        summary = sn_counts(buses)
        summary.insert(0, "boundary", label)
        membership_parts.append(summary)
    membership = pd.concat(membership_parts, ignore_index=True)

    cases_spec = [
        ("baseline", "wapp_peak", "baseline", projects, False, 1.0, "Baseline, WAPP peak, thermal limits on"),
        (
            "unconstrained",
            "wapp_peak",
            "baseline",
            projects,
            False,
            float(cfg["power_flow"]["opf_unconstrained_s_max_pu"]),
            "Baseline, WAPP peak, thermal limits off",
        ),
        ("ghana_togo_benin", "wapp_peak", "ghana_togo_benin", projects, False, 1.0, projects["ghana_togo_benin"]["name"]),
        ("ci_ghana", "wapp_peak", "ci_ghana", projects, False, 1.0, projects["ci_ghana"]["name"]),
        (
            "north_core",
            "wapp_peak",
            "nigeria_niger_benin_togo_burkina",
            projects,
            False,
            1.0,
            projects["nigeria_niger_benin_togo_burkina"]["name"],
        ),
        ("all_upgrades", "wapp_peak", "all_upgrades", projects, False, 1.0, projects["all_upgrades"]["name"]),
        (
            "all_nine_binding",
            "wapp_peak",
            "all_binding_relief",
            relief_projects,
            True,
            1.0,
            relief_projects["all_binding_relief"]["name"],
        ),
        (
            "pypsa_30gw",
            "pypsa",
            "baseline",
            projects,
            False,
            1.0,
            "PyPSA-Earth snapshot demand, baseline, thermal limits on",
        ),
    ]

    case_rows = []
    unmet_rows = []
    gas_rows = []
    line_rows = []
    binding_rows = []
    cost_snapshot = pd.DataFrame()

    for case, load_key, tx, proj, reinforce, s_max, label in cases_spec:
        logger.info("Solving %s", case)
        built = prepare_network(
            base_nc,
            cfg,
            proj,
            load_key,
            tx,
            reinforce_binding_ties=reinforce,
        )
        solved = built["solved"]
        whole_load = load_mw(built["whole"])
        solved_load = load_mw(solved)
        meta = run_min_shed_opf(solved, cfg, s_max_pu=s_max, tie_break="gem_cost_total")
        converged = bool(meta.get("converged"))
        primary = meta.get("primary_shedding_by_generator") or {}
        by_country = shedding_by_country(solved, primary) if converged else {}
        unmet = float(meta.get("primary_shed_mw")) if converged and meta.get("primary_shed_mw") is not None else np.nan
        dispatch_unmet = shedding_mw(solved) if converged else np.nan
        lines = line_loading_frame(solved) if converged else pd.DataFrame()
        if converged and len(lines):
            finite = lines["loading"].dropna()
            mean_loading = float(finite.mean()) if len(finite) else np.nan
            above = lines[lines["loading"] > 0.85].copy()
            n85 = int(len(above))
            above.insert(0, "case", case)
            line_rows.append(above)
        else:
            mean_loading = np.nan
            n85 = 0
        dispatch = dispatch_by_country_carrier(solved) if converged else pd.DataFrame()
        gas_mw = 0.0
        hydro_mw = 0.0
        if converged and len(dispatch):
            gas_mw = float(dispatch.loc[dispatch["carrier"] == "gas", "mw"].sum())
            hydro_mw = float(
                dispatch.loc[
                    (dispatch["component"] == "StorageUnit") & (dispatch["carrier"] == "hydro"),
                    "mw",
                ].sum()
            )
            gas_only = dispatch[dispatch["carrier"] == "gas"].groupby("country", as_index=False)["mw"].sum()
            gas_only.insert(0, "case", case)
            gas_rows.append(gas_only)
        duals = meta.get("line_duals")
        n_bind = 0
        if isinstance(duals, pd.DataFrame) and not duals.empty and converged:
            keep = duals[duals["abs_shadow"].abs() > BINDING_SHADOW_MW].copy()
            n_bind = int(keep["line"].nunique()) if "line" in keep.columns else int(len(keep))
            if len(keep):
                keep.insert(0, "case", case)
                binding_rows.append(keep)
        if case == "baseline" and converged:
            cost_snapshot = cost_table(solved)
        residual = power_balance_residual_mw(solved) if converged else np.nan
        for country, mw in sorted(by_country.items()):
            unmet_rows.append({"case": case, "country": country, "unmet_mw": mw, "stage": "primary_min_shed"})
        case_rows.append(
            {
                "case": case,
                "label": label,
                "load_dataset": load_key,
                "transmission": tx,
                "s_max_pu": s_max,
                "thermal_limits_enforced": s_max == 1.0,
                "whole_system_load_mw": whole_load,
                "solved_load_mw": solved_load,
                "load_outside_solve_mw": whole_load - solved_load,
                "unmet_mw": unmet,
                "dispatch_unmet_mw": dispatch_unmet,
                "n_lines": int(len(lines)) if converged else 0,
                "n_lines_above_85pct": n85,
                "mean_line_loading": mean_loading,
                "gas_dispatch_mw": gas_mw if converged else np.nan,
                "hydro_storage_dispatch_mw": hydro_mw if converged else np.nan,
                "n_binding_lines": n_bind if converged else np.nan,
                "balance_residual_mw": residual,
                "opf_converged": converged,
                "solver_status": meta.get("solver_status"),
                "tie_break_status": meta.get("tie_break_status"),
                "error": meta.get("error"),
                "n_solved_buses": int(len(solved.buses)),
                "reinforced_ties": ",".join(built["reinforced_ties"]),
            }
        )
        logger.info(
            "%s converged=%s unmet=%s gas=%s lines>85=%s mean=%s",
            case,
            converged,
            unmet,
            gas_mw if converged else None,
            n85,
            mean_loading,
        )
        del built

    cases = pd.DataFrame(case_rows)
    unmet = pd.DataFrame(unmet_rows)
    gas = pd.concat(gas_rows, ignore_index=True) if gas_rows else pd.DataFrame(columns=["case", "country", "mw"])
    lines_above = pd.concat(line_rows, ignore_index=True) if line_rows else pd.DataFrame()
    binding = pd.concat(binding_rows, ignore_index=True) if binding_rows else pd.DataFrame()

    removed_out = removed[
        [
            "gem_name",
            "country",
            "removed_mw",
            "gem_generator",
            "storage_unit",
            "storage_mw",
            "bus",
            "site_distance_km",
            "fueltype",
            "kept",
        ]
    ].sort_values("gem_name")

    removed_out.to_csv(OUTPUT_DIR / "hydro_before_after.csv", index=False)
    cases.to_csv(OUTPUT_DIR / "cases.csv", index=False)
    capacity.to_csv(OUTPUT_DIR / "capacity_by_country.csv", index=False)
    reservoirs.to_csv(OUTPUT_DIR / "reservoirs_kept.csv", index=False)
    membership.to_csv(OUTPUT_DIR / "boundary_membership.csv", index=False)
    unmet.to_csv(OUTPUT_DIR / "unmet_by_country.csv", index=False)
    gas.to_csv(OUTPUT_DIR / "gas_by_country.csv", index=False)
    lines_above.to_csv(OUTPUT_DIR / "lines_above_85.csv", index=False)
    binding.to_csv(OUTPUT_DIR / "binding_lines.csv", index=False)
    cost_snapshot.to_csv(OUTPUT_DIR / "marginal_costs_stage2.csv", index=False)

    write_readme(
        OUTPUT_DIR / "README.md",
        removed_out,
        reservoirs,
        capacity,
        cases,
        membership,
        cost_snapshot,
        cfg,
    )

    xlsx = OUTPUT_DIR / "RESULTS_FOR_TAM.xlsx"
    with pd.ExcelWriter(xlsx, engine="openpyxl") as writer:
        removed_out.to_excel(writer, sheet_name="hydro_before_after", index=False)
        reservoirs.to_excel(writer, sheet_name="reservoirs_kept", index=False)
        capacity.to_excel(writer, sheet_name="capacity_by_country", index=False)
        cases.to_excel(writer, sheet_name="cases", index=False)
        unmet.to_excel(writer, sheet_name="unmet_by_country", index=False)
        gas.to_excel(writer, sheet_name="gas_by_country", index=False)
        lines_above.to_excel(writer, sheet_name="lines_above_85", index=False)
        binding.to_excel(writer, sheet_name="binding_lines", index=False)
        cost_snapshot.to_excel(writer, sheet_name="marginal_costs_stage2", index=False)
        membership.to_excel(writer, sheet_name="boundary_membership", index=False)

    if not cases["opf_converged"].all():
        failed = cases.loc[~cases["opf_converged"], "case"].tolist()
        logger.error("OPF failed for %s", failed)
        return 1
    logger.info("Wrote %s", OUTPUT_DIR)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
