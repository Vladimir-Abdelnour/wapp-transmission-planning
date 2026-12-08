"""SN0 backbone extraction and satellite freeze helpers."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pypsa

SN0_ID = "0"


def ensure_topology(n: pypsa.Network) -> None:
    n.determine_network_topology()


def sn0_bus_index(n: pypsa.Network) -> pd.Index:
    ensure_topology(n)
    return n.buses.index[n.buses.sub_network.astype(str) == SN0_ID]


def satellite_bus_index(n: pypsa.Network) -> pd.Index:
    ensure_topology(n)
    return n.buses.index[n.buses.sub_network.astype(str) != SN0_ID]


def sn0_branch_mask(table: pd.DataFrame, sn0: pd.Index) -> pd.Series:
    if table.empty:
        return pd.Series(dtype=bool)
    return table.bus0.astype(str).isin(sn0.astype(str)) & table.bus1.astype(
        str
    ).isin(sn0.astype(str))


def _remove_if_present(n: pypsa.Network, component: str, names) -> list[str]:
    names = [str(x) for x in list(names) if str(x) in n.df(component).index]
    if names:
        n.remove(component, names)
    return names


def extract_backbone_network(n: pypsa.Network) -> tuple[pypsa.Network, dict[str, Any]]:
    """
    Option A: subgraph containing only SN0 buses and branches whose both
    endpoints lie in SN0. Satellites are dropped from this object; keep the
    original network for whole-system accounting.
    """
    sn0 = sn0_bus_index(n)
    sat = n.buses.index.difference(sn0)
    n_bb = n.copy()

    drop_lines = n_bb.lines.index[~sn0_branch_mask(n_bb.lines, sn0)]
    drop_trafos = n_bb.transformers.index[~sn0_branch_mask(n_bb.transformers, sn0)]
    if not n_bb.links.empty:
        drop_links = n_bb.links.index[~sn0_branch_mask(n_bb.links, sn0)]
    else:
        drop_links = []

    removed = {
        "lines": _remove_if_present(n_bb, "Line", drop_lines),
        "transformers": _remove_if_present(n_bb, "Transformer", drop_trafos),
        "links": _remove_if_present(n_bb, "Link", drop_links),
    }

    for component, bus_col in (
        ("Generator", "bus"),
        ("Load", "bus"),
        ("StorageUnit", "bus"),
        ("Store", "bus"),
        ("ShuntImpedance", "bus"),
    ):
        try:
            table = n_bb.df(component)
        except Exception:
            removed[component.lower() + "s"] = []
            continue
        if table.empty:
            removed[component.lower() + "s"] = []
            continue
        drop = table.index[~table[bus_col].astype(str).isin(sn0.astype(str))]
        removed[component.lower() + "s"] = _remove_if_present(n_bb, component, drop)

    removed["buses"] = _remove_if_present(n_bb, "Bus", sat)

    n_bb.determine_network_topology()
    meta = {
        "method": "subgraph_both_endpoints_in_sn0",
        "analysis_boundary": "sn0",
        "n_buses_sn0": int(len(sn0)),
        "n_buses_dropped": int(len(sat)),
        "n_lines_sn0": int(len(n_bb.lines)),
        "n_transformers_sn0": int(len(n_bb.transformers)),
        "n_sub_networks_after": int(n_bb.sub_networks.shape[0]),
        "removed_counts": {k: len(v) for k, v in removed.items()},
    }
    return n_bb, meta
