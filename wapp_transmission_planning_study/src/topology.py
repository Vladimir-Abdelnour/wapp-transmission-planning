"""Evidence-based topology corrections. Disabled unless YAML entries exist."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pypsa
import yaml

from .backbone import sn0_bus_index
from .constants import ISLAND_CLASSES
from .projects import _line_params_from_type, _next_numeric_id


def load_topology_evidence(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"ties": [], "notes": "missing YAML"}
    with open(path) as f:
        data = yaml.safe_load(f) or {}
    data.setdefault("ties", [])
    return data


def redistribute_orphan_load(n: pypsa.Network, sn_ids: list[str]) -> dict[str, Any]:
    """
    Move orphan-island load onto connected in-country SN0 buses, weighted by
    existing SN0 PyPSA load shares in that country. Never dumps onto a single
    nearest SN0 bus.
    """
    sn = n.snapshots[0]
    n.determine_network_topology()
    sn0 = sn0_bus_index(n)
    report: dict[str, Any] = {"sn_ids": list(sn_ids), "moved": []}

    sn0_loads = n.loads[n.loads.bus.astype(str).isin(sn0.astype(str))]
    sn0_load_p = n.loads_t.p_set.loc[sn, sn0_loads.index]
    sn0_bus_load = sn0_load_p.groupby(sn0_loads.bus.astype(str)).sum()

    for sn_id in sn_ids:
        buses = n.buses.index[n.buses.sub_network.astype(str) == str(sn_id)]
        if buses.empty:
            continue
        countries = set(n.buses.loc[buses, "country"].astype(str))
        island_loads = n.loads[n.loads.bus.astype(str).isin(buses.astype(str))]
        if island_loads.empty:
            continue
        island_p = n.loads_t.p_set.loc[sn, island_loads.index]
        total = float(island_p.sum())
        if total <= 1e-9:
            continue

        # Connected in-country SN0 buses that already have load
        targets = []
        weights = []
        for cc in countries:
            sn0_cc = [
                b
                for b in sn0.astype(str)
                if str(n.buses.at[b, "country"]) == cc and float(sn0_bus_load.get(b, 0.0)) > 1e-9
            ]
            for b in sn0_cc:
                targets.append(b)
                weights.append(float(sn0_bus_load.get(b, 0.0)))
        if not targets:
            # Fallback: all in-country SN0 buses equally — still not "nearest bus"
            for cc in countries:
                sn0_cc = [b for b in sn0.astype(str) if str(n.buses.at[b, "country"]) == cc]
                for b in sn0_cc:
                    targets.append(b)
                    weights.append(1.0)
        if not targets:
            report["moved"].append(
                {
                    "sn": sn_id,
                    "mw": total,
                    "status": "skipped_no_in_country_sn0",
                }
            )
            continue

        w = np.array(weights, dtype=float)
        w = w / w.sum()
        # Zero island load
        n.loads_t.p_set.loc[sn, island_loads.index] = 0.0
        # Add to existing loads at target buses, or create a redistribution load
        for bus, frac in zip(targets, w):
            add_mw = total * float(frac)
            existing = n.loads.index[n.loads.bus.astype(str) == str(bus)]
            if len(existing):
                tgt = existing[0]
                n.loads_t.p_set.at[sn, tgt] = float(n.loads_t.p_set.at[sn, tgt]) + add_mw
            else:
                name = f"redistributed_sn{sn_id}_{bus}"
                n.add("Load", name, bus=str(bus), p_set=add_mw)
        report["moved"].append(
            {
                "sn": sn_id,
                "mw": total,
                "n_targets": len(targets),
                "countries": sorted(countries),
                "status": "redistributed_in_country_load_shares",
            }
        )
    return report


def apply_evidence_ties(n: pypsa.Network, evidence: dict[str, Any]) -> dict[str, Any]:
    """Add lines listed in TOPOLOGY_EVIDENCE.yaml. Requires source_url on each tie."""
    added = []
    skipped = []
    for tie in evidence.get("ties") or []:
        url = (tie or {}).get("source_url") or ""
        if not str(url).strip() or str(url).strip().startswith("REPLACE"):
            skipped.append({"tie": tie, "reason": "missing_source_url"})
            continue
        bus0 = str(tie["bus0"])
        bus1 = str(tie["bus1"])
        if bus0 not in n.buses.index or bus1 not in n.buses.index:
            skipped.append({"tie": tie.get("id"), "reason": "missing_bus"})
            continue
        v_nom = float(tie.get("v_nom", n.buses.at[bus0, "v_nom"]))
        line_type = str(tie.get("line_type", "Al/St 240/40 3-bundle 300.0"))
        # haversine * 1.25 like PyPSA-Earth length_factor
        from math import asin, cos, radians, sin, sqrt

        lat0, lon0 = float(n.buses.at[bus0, "y"]), float(n.buses.at[bus0, "x"])
        lat1, lon1 = float(n.buses.at[bus1, "y"]), float(n.buses.at[bus1, "x"])
        p0, p1 = radians(lat0), radians(lat1)
        dp, dl = radians(lat1 - lat0), radians(lon1 - lon0)
        a = sin(dp / 2) ** 2 + cos(p0) * cos(p1) * sin(dl / 2) ** 2
        length = 1.25 * 2 * 6371.0 * asin(sqrt(min(1.0, a)))
        num_parallel = float(tie.get("num_parallel", 1))
        r, x, s_nom = _line_params_from_type(n, line_type, length, num_parallel, v_nom)
        name = str(tie.get("id") or f"evidence_tie_{_next_numeric_id(n.lines.index)}")
        n.add(
            "Line",
            name,
            bus0=bus0,
            bus1=bus1,
            x=x,
            r=r,
            s_nom=s_nom,
            length=length,
            v_nom=v_nom,
            type=line_type,
            num_parallel=num_parallel,
        )
        added.append({"id": name, "bus0": bus0, "bus1": bus1, "length_km": length, "source_url": url})
    n.calculate_dependent_values()
    return {"added": added, "skipped": skipped}


def apply_topology_corrections(n: pypsa.Network, cfg: dict[str, Any], evidence: dict[str, Any]) -> dict[str, Any]:
    flags = cfg.get("topology_corrections", {})
    report: dict[str, Any] = {"enabled": bool(flags.get("enabled", False)), "steps": []}
    if not flags.get("enabled", False):
        report["note"] = "Corrections disabled (baseline). Islands kept separate."
        return report
    if flags.get("redistribute_orphans", False):
        r = redistribute_orphan_load(n, ISLAND_CLASSES["zero_line_orphans"])
        report["steps"].append({"type": "redistribute_orphans", **r})
    if flags.get("apply_evidence_ties", False):
        r = apply_evidence_ties(n, evidence)
        report["steps"].append({"type": "evidence_ties", **r})
    n.determine_network_topology()
    report["n_sub_networks_after"] = int(n.sub_networks.shape[0])
    return report
