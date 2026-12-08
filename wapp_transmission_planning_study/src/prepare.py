"""Base-network preparation and pre-PF validation."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pypsa

from .util import evidence


def load_base_network(path, peak_snapshot: str) -> pypsa.Network:
    n = pypsa.Network(str(path))
    n.calculate_dependent_values()
    ts = pd.Timestamp(peak_snapshot)
    if ts not in n.snapshots:
        # nearest
        idx = n.snapshots.get_indexer([ts], method="nearest")[0]
        ts = n.snapshots[idx]
    n.set_snapshots([ts])
    # Ensure string bus ids on branches (avoids silent mismatches)
    for col in ("bus0", "bus1"):
        if col in n.lines.columns:
            n.lines[col] = n.lines[col].astype(str)
        if col in n.transformers.columns:
            n.transformers[col] = n.transformers[col].astype(str)
    if "bus" in n.generators.columns:
        n.generators["bus"] = n.generators["bus"].astype(str)
    if "bus" in n.loads.columns:
        n.loads["bus"] = n.loads["bus"].astype(str)
    if "bus" in n.storage_units.columns:
        n.storage_units["bus"] = n.storage_units["bus"].astype(str)
    return n


def _circuit_count_key(value) -> str:
    f = float(value)
    if f == int(f):
        return str(int(f))
    return str(f)


def correct_network_physics(n: pypsa.Network) -> dict[str, Any]:
    """
    Fix OSM circuit-count inflation: num_parallel 3→1, 6→2.
    Recompute x,r via calculate_dependent_values(); scale s_nom by N_new/N_old
    because PyPSA leaves pre-set s_nom unchanged after N remap.
    """
    if "num_parallel" not in n.lines.columns:
        raise RuntimeError("lines.num_parallel missing")

    before = n.lines["num_parallel"].astype(float).copy()
    s_nom_before = float(n.lines["s_nom"].sum())
    mapping = {3.0: 1.0, 6.0: 2.0}
    after = before.replace(mapping)
    n.lines["num_parallel"] = after

    unique = sorted({float(x) for x in n.lines["num_parallel"].unique()})
    bad = [v for v in unique if v not in (1.0, 2.0)]
    if bad:
        raise RuntimeError(f"num_parallel not in {{1, 2}} after remap: {bad}")

    n_old = before.to_numpy(dtype=float)
    n_new = after.to_numpy(dtype=float)
    factor = np.ones(len(n_old), dtype=float)
    ok = n_old != 0.0
    factor[ok] = n_new[ok] / n_old[ok]

    n.calculate_dependent_values()
    n.lines["s_nom"] = n.lines["s_nom"].astype(float) * factor
    s_nom_after = float(n.lines["s_nom"].sum())

    remapped = before != after
    counts_before = before.value_counts().to_dict()
    counts_after = after.value_counts().to_dict()
    evidence_path = "model_inputs_bundle/network_params_comparison.md"
    return {
        "correct_num_parallel": True,
        "remap": ["3->1", "6->2"],
        "counts_before": {_circuit_count_key(k): int(v) for k, v in counts_before.items()},
        "counts_after": {_circuit_count_key(k): int(v) for k, v in counts_after.items()},
        "unique_after": unique,
        "s_nom_total_mva_before": s_nom_before,
        "s_nom_total_mva_after": s_nom_after,
        "n_lines_remapped": int(remapped.sum()),
        "n_lines": int(len(n.lines)),
        "evidence": [
            evidence(
                "fact_from_source",
                (
                    "OSM num_parallel remapped 3→1, 6→2; s_nom scaled by N_new/N_old "
                    "because PyPSA 0.35.2 calculate_dependent_values() updates x,r but "
                    "leaves pre-set s_nom unchanged. Stochastic s_nom_max = |flow|/β "
                    "is not applied."
                ),
                source=evidence_path,
            )
        ],
    }


def disable_extendability(n: pypsa.Network) -> None:
    """Freeze installed capacities for fixed-injection power flow (no investment)."""
    for attr, table in (
        ("p_nom_extendable", n.generators),
        ("p_nom_extendable", n.storage_units),
        ("s_nom_extendable", n.lines),
        ("s_nom_extendable", n.transformers),
        ("p_nom_extendable", n.links),
    ):
        if not table.empty and attr in table.columns:
            table[attr] = False


def apply_hydro_treatment(n: pypsa.Network, cfg: dict[str, Any]) -> dict[str, Any]:
    """
    Hydro treatment for a single-snapshot study.

    storage_state (paper primary): keep storage_units; SOC is inert in LPF.
    dispatch_generators (sensitivity): replace each storage_unit with a
    hydro_disp_* generator at the same bus so hydro actually injects.
    """
    hydro_cfg = cfg.get("hydro", {})
    treatment = hydro_cfg.get("treatment", "storage_state")
    soc_frac = float(hydro_cfg.get("soc_initial_frac", 0.5))
    meta: dict[str, Any] = {"treatment": treatment}

    if n.storage_units.empty:
        raise RuntimeError("storage_units empty — hydro was dropped")

    su = n.storage_units
    meta["n_units"] = int(len(su))
    meta["p_nom_mw"] = float(su.p_nom.sum())

    if treatment == "storage_state":
        n.storage_units["cyclic_state_of_charge"] = False
        energy_max = n.storage_units.p_nom * n.storage_units.max_hours
        n.storage_units["state_of_charge_initial"] = soc_frac * energy_max
        meta["soc_initial_frac"] = soc_frac
        meta["soc_initial_mwh"] = float(n.storage_units["state_of_charge_initial"].sum())
        meta["energy_constraint_note"] = (
            "On a single-snapshot LPF the reservoir energy limit is non-binding; "
            f"soc_initial_frac={soc_frac} is inert. Hydro storage_units are kept "
            "and count as available island capacity; they are not auto-dispatched."
        )
        meta["evidence"] = [
            evidence(
                cfg.get("evidence_tags", {}).get("assumption", "assumption_missing_data"),
                (
                    "Hydro kept as storage_units with cyclic_state_of_charge=False and "
                    f"SOC_initial={soc_frac}·p_nom·max_hours. Single-snapshot DC LPF "
                    "does not enforce energy; storage p_nom is capacity reserve only."
                ),
            )
        ]
        return meta

    if treatment == "reservoir_inflow":
        opp = float(hydro_cfg.get("opportunity_cost_eur_per_mwh", 0.0))
        n.storage_units["cyclic_state_of_charge"] = False
        energy_max = n.storage_units.p_nom.astype(float) * n.storage_units.max_hours.astype(float)
        n.storage_units["state_of_charge_initial"] = soc_frac * energy_max
        n.storage_units["marginal_cost"] = opp
        inflow_t = getattr(n.storage_units_t, "inflow", pd.DataFrame())
        missing_inflow = [
            str(name)
            for name in su.index
            if inflow_t.empty or name not in inflow_t.columns
        ]
        snap_inflow = {}
        if not inflow_t.empty:
            present = [name for name in su.index if name in inflow_t.columns]
            if present:
                snap = inflow_t.loc[n.snapshots[0], present]
                snap_inflow = {str(k): float(v) for k, v in snap.items()}
        meta["soc_initial_frac"] = soc_frac
        meta["opportunity_cost_eur_per_mwh"] = opp
        meta["soc_initial_mwh"] = float(n.storage_units["state_of_charge_initial"].sum())
        meta["snapshot_inflow_mw"] = snap_inflow
        meta["storage_units_missing_inflow_series"] = missing_inflow
        meta["energy_constraint_note"] = (
            "Hydro stays as StorageUnits. cyclic_state_of_charge is turned off for "
            f"this single snapshot and state_of_charge_initial is {soc_frac}·p_nom·max_hours. "
            "Inflow time series from elec.nc are kept. Reservoir energy is far larger than "
            "one hour at p_nom, so the hourly inflow does not set the power limit; p_nom does. "
            f"marginal_cost={opp} €/MWh on the storage units."
        )
        meta["evidence"] = [
            evidence(
                cfg.get("evidence_tags", {}).get("source_data", "fact_from_source"),
                (
                    "Duplicate GEM hydro generators are not used. Each hydro StorageUnit "
                    "keeps its elec.nc p_nom, max_hours, and inflow series. "
                    f"SOC_initial={soc_frac}·p_nom·max_hours, cyclic_state_of_charge=False, "
                    f"marginal_cost={opp}."
                ),
            )
        ]
        return meta

    if treatment == "dispatch_generators":
        opp = float(hydro_cfg.get("opportunity_cost_eur_per_mwh", 0.0))
        added: list[str] = []
        for name, row in su.iterrows():
            gname = f"hydro_disp_{name}"
            while gname in n.generators.index:
                gname = gname + "_x"
            n.add(
                "Generator",
                gname,
                bus=str(row.bus),
                p_nom=float(row.p_nom),
                carrier="hydro",
                marginal_cost=opp,
                p_nom_extendable=False,
                control="PQ",
            )
            added.append(gname)
        names = su.index.tolist()
        n.remove("StorageUnit", names)
        meta["opportunity_cost_eur_per_mwh"] = opp
        meta["n_dispatch_generators"] = len(added)
        meta["dispatch_generators"] = added
        meta["energy_constraint_note"] = (
            "Hydro converted to dispatchable generators (storage_units removed). "
            f"marginal_cost={opp} €/MWh (matches VRE). No reservoir energy limit; "
            "units join proportional p_set dispatch and DC OPF."
        )
        meta["evidence"] = [
            evidence(
                cfg.get("evidence_tags", {}).get("assumption", "assumption_missing_data"),
                (
                    f"Hydro storage_units replaced by {len(added)} hydro_disp_* generators "
                    f"at opportunity_cost={opp} €/MWh. Storage is inactive in LPF; this "
                    "mode removes the slack-artifact of undelivered hydro capacity."
                ),
            )
        ]
        return meta

    raise ValueError(
        f"hydro.treatment={treatment!r} is not implemented; "
        "supported: 'storage_state', 'dispatch_generators', 'reservoir_inflow'"
    )


def ensure_reactive_defaults(n: pypsa.Network, cfg: dict[str, Any]) -> list[dict]:
    """Fill missing Q setpoints / limits with documented assumptions."""
    notes = []
    pf = float(cfg["power_flow"].get("default_load_pf", 0.95))
    qfrac = float(cfg["power_flow"].get("generator_q_fraction_of_p_nom", 0.3))
    sn = n.snapshots[0]

    if not hasattr(n.loads_t, "q_set") or n.loads_t.q_set.empty:
        # Q = P * tan(acos(pf))
        tan_phi = float(np.tan(np.arccos(pf)))
        q = n.loads_t.p_set.loc[sn] * tan_phi
        # initialize q_set frame
        n.loads_t.q_set = n.loads_t.p_set.copy() * 0.0
        n.loads_t.q_set.loc[sn] = q
        notes.append(
            evidence(
                cfg["evidence_tags"]["assumption"],
                f"Load q_set synthesized at pf={pf} because elec.nc q_set was empty.",
            )
        )

    # Generator Q limits
    if "p_nom" in n.generators.columns:
        if "q_max" not in n.generators.columns or n.generators.q_max.isna().all():
            n.generators["q_max"] = n.generators.p_nom * qfrac
            n.generators["q_min"] = -n.generators.p_nom * qfrac
            notes.append(
                evidence(
                    cfg["evidence_tags"]["assumption"],
                    f"Generator q_min/q_max set to ±{qfrac}·p_nom (missing in source).",
                )
            )
    return notes


def add_load_shedding(n: pypsa.Network, voll: float) -> None:
    """Add per-bus load-shedding generators capped at that bus's demand.

    The cap is the snapshot demand already on the network. ``run_min_shed_opf``
    tightens it again after later load scaling so a shedding generator cannot
    inject more than the local load.
    """
    sn = n.snapshots[0]
    load_by_bus = n.loads_t.p_set.loc[sn].groupby(n.loads.bus).sum()
    for bus, p in load_by_bus.items():
        demand = float(p)
        if demand <= 0.0:
            continue
        name = f"load_shedding_{bus}"
        if name in n.generators.index:
            continue
        n.add(
            "Generator",
            name,
            bus=str(bus),
            p_nom=demand,
            p_min_pu=0.0,
            p_max_pu=1.0,
            marginal_cost=float(voll),
            carrier="load_shedding",
            control="PQ",
        )


def distribute_dispatch_for_pf(n: pypsa.Network) -> dict[str, Any]:
    """
    Set generator p_set proportional to p_nom to meet load (per sub-network after topology).
    Island capacity includes non-shedding generators plus storage_units.p_nom.
    Hydro converted via dispatch_generators (`hydro_disp_*`) is treated as an
    ordinary non-shedding generator and takes a proportional p_set share.
    Remaining storage (storage_state) is capacity reserve only.
    Reports imbalance; does not silently rescale demand.
    """
    sn = n.snapshots[0]
    n.determine_network_topology()
    report: dict[str, Any] = {"subnetworks": [], "total_load_mw": float(n.loads_t.p_set.loc[sn].sum())}

    # Zero all p_set first
    if n.generators_t.p_set.empty:
        n.generators_t.p_set = pd.DataFrame(
            0.0, index=n.snapshots, columns=n.generators.index
        )
    else:
        n.generators_t.p_set.loc[sn] = 0.0

    for sn_id in n.sub_networks.index:
        buses = n.buses.index[n.buses.sub_network == sn_id]
        loads = n.loads[n.loads.bus.isin(buses)]
        gens = n.generators[
            n.generators.bus.isin(buses)
            & ~n.generators.index.str.startswith("load_shedding")
        ]
        if len(n.storage_units):
            storage_on_island = n.storage_units[n.storage_units.bus.isin(buses)]
        else:
            storage_on_island = n.storage_units
        load_mw = float(n.loads_t.p_set.loc[sn, loads.index].sum()) if len(loads) else 0.0
        gen_only = float(gens.p_nom.sum()) if len(gens) else 0.0
        storage_cap = float(storage_on_island.p_nom.sum()) if len(storage_on_island) else 0.0
        gen_cap = gen_only + storage_cap
        entry = {
            "sub_network": str(sn_id),
            "n_buses": int(len(buses)),
            "load_mw": load_mw,
            "gen_cap_mw": gen_cap,
            "storage_cap_mw": storage_cap,
            "imbalance_mw": load_mw - gen_cap,
        }
        if gen_cap > 0 and load_mw > 0:
            # Proportional dispatch is generator-only; storage is capacity reserve.
            if gen_only > 0:
                gen_target = min(load_mw, gen_only)
                share = gens.p_nom / gen_only
                for g in gens.index:
                    n.generators_t.p_set.at[sn, g] = float(share.loc[g] * gen_target)
            short = load_mw - min(load_mw, gen_cap)
            if short > 1e-3:
                shed = n.generators[
                    n.generators.bus.isin(buses)
                    & n.generators.index.str.startswith("load_shedding")
                ]
                if len(shed):
                    g0 = shed.p_nom.idxmax()
                    n.generators_t.p_set.at[sn, g0] = short
                entry["shedding_mw"] = short
            else:
                entry["shedding_mw"] = 0.0
        elif load_mw > 0:
            shed = n.generators[
                n.generators.bus.isin(buses)
                & n.generators.index.str.startswith("load_shedding")
            ]
            if len(shed):
                g0 = shed.p_nom.idxmax()
                n.generators_t.p_set.at[sn, g0] = load_mw
            entry["shedding_mw"] = load_mw
        else:
            entry["shedding_mw"] = 0.0
        report["subnetworks"].append(entry)

    report["total_dispatch_mw"] = float(
        n.generators_t.p_set.loc[sn, ~n.generators.index.str.startswith("load_shedding")].sum()
    )
    report["total_shedding_mw"] = float(
        n.generators_t.p_set.loc[sn, n.generators.index.str.startswith("load_shedding")].sum()
        if n.generators.index.str.startswith("load_shedding").any()
        else 0.0
    )
    report["total_storage_cap_mw"] = float(
        n.storage_units.p_nom.sum() if len(n.storage_units) else 0.0
    )
    hydro_disp = n.generators.index[n.generators.index.str.startswith("hydro_disp_")]
    report["n_hydro_disp"] = int(len(hydro_disp))
    report["hydro_disp_p_nom_mw"] = float(n.generators.loc[hydro_disp, "p_nom"].sum()) if len(hydro_disp) else 0.0
    return report


def assign_slack_and_pv(n: pypsa.Network) -> dict[str, Any]:
    """One Slack per energized AC sub-network; other dispatchable gens → PV."""
    n.determine_network_topology()
    sn = n.snapshots[0]
    info = {"slacks": [], "pv": []}
    n.generators["control"] = "PQ"
    for sn_id in n.sub_networks.index:
        buses = n.buses.index[n.buses.sub_network == sn_id]
        gens = n.generators[
            n.generators.bus.isin(buses)
            & ~n.generators.index.str.startswith("load_shedding")
            & (n.generators.p_nom > 0)
        ]
        if gens.empty:
            # try any generator including shedding
            gens = n.generators[n.generators.bus.isin(buses) & (n.generators.p_nom > 0)]
        if gens.empty:
            continue
        # Prefer largest p_set, else p_nom
        pset = n.generators_t.p_set.loc[sn, gens.index] if not n.generators_t.p_set.empty else gens.p_nom * 0
        slack = pset.idxmax() if pset.sum() > 0 else gens.p_nom.idxmax()
        n.generators.at[slack, "control"] = "Slack"
        info["slacks"].append({"sub_network": str(sn_id), "generator": str(slack)})
        for g in gens.index:
            if g == slack:
                continue
            if float(n.generators_t.p_set.at[sn, g]) > 1e-6 or float(n.generators.at[g, "p_nom"]) > 0:
                n.generators.at[g, "control"] = "PV"
                info["pv"].append(str(g))
    return info


def validate_network(n: pypsa.Network) -> dict[str, Any]:
    """Component / topology checks before power flow."""
    issues = []
    n.determine_network_topology()
    # dangling buses on lines
    for lid, row in n.lines.iterrows():
        if str(row.bus0) not in n.buses.index or str(row.bus1) not in n.buses.index:
            issues.append(f"line {lid} references missing bus")
        elif float(n.buses.at[str(row.bus0), "v_nom"]) != float(n.buses.at[str(row.bus1), "v_nom"]):
            # same-voltage lines only; transformers handle steps
            if abs(float(n.buses.at[str(row.bus0), "v_nom"]) - float(row.v_nom)) > 1e-6:
                issues.append(
                    f"line {lid} v_nom={row.v_nom} inconsistent with bus0 "
                    f"{n.buses.at[str(row.bus0), 'v_nom']}"
                )
    for tid, row in n.transformers.iterrows():
        if str(row.bus0) not in n.buses.index or str(row.bus1) not in n.buses.index:
            issues.append(f"transformer {tid} references missing bus")
        else:
            v0 = float(n.buses.at[str(row.bus0), "v_nom"])
            v1 = float(n.buses.at[str(row.bus1), "v_nom"])
            if abs(v0 - v1) < 1e-9:
                issues.append(f"transformer {tid} connects equal voltages {v0}")

    bad_x = n.lines.index[n.lines.x.abs() < 1e-12]
    if len(bad_x):
        issues.append(f"{len(bad_x)} lines have ~zero x")

    return {
        "n_buses": len(n.buses),
        "n_lines": len(n.lines),
        "n_transformers": len(n.transformers),
        "n_generators": len(n.generators),
        "n_loads": len(n.loads),
        "n_sub_networks": len(n.sub_networks),
        "issues": issues,
        "ok": len(issues) == 0,
    }
