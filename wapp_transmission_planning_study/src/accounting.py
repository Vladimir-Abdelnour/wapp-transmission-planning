"""Whole-system vs SN0 backbone accounting."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pypsa

from .backbone import SN0_ID, ensure_topology, sn0_branch_mask, sn0_bus_index


def _snap(n: pypsa.Network):
    return n.snapshots[0]


def _p_series(n: pypsa.Network, names: pd.Index) -> pd.Series:
    sn = _snap(n)
    if names.empty:
        return pd.Series(dtype=float)
    if hasattr(n.generators_t, "p") and not n.generators_t.p.empty:
        s = n.generators_t.p.loc[sn].reindex(names).fillna(0.0)
        if float(s.abs().sum()) > 1e-9:
            return s
    if hasattr(n.generators_t, "p_set") and not n.generators_t.p_set.empty:
        return n.generators_t.p_set.loc[sn].reindex(names).fillna(0.0)
    return pd.Series(0.0, index=names)


def shedding_generators(n: pypsa.Network) -> pd.Index:
    return n.generators.index[n.generators.index.str.startswith("load_shedding")]


def non_shedding_generators(n: pypsa.Network) -> pd.Index:
    return n.generators.index[~n.generators.index.str.startswith("load_shedding")]


def load_mw(n: pypsa.Network, buses: pd.Index | None = None) -> float:
    sn = _snap(n)
    if n.loads.empty or n.loads_t.p_set.empty:
        return 0.0
    loads = n.loads
    if buses is not None:
        loads = loads[loads.bus.astype(str).isin(pd.Index(buses).astype(str))]
    if loads.empty:
        return 0.0
    return float(n.loads_t.p_set.loc[sn, loads.index].sum())


def shedding_mw(n: pypsa.Network, buses: pd.Index | None = None) -> float:
    shed = shedding_generators(n)
    if buses is not None:
        shed = shed[n.generators.loc[shed, "bus"].astype(str).isin(pd.Index(buses).astype(str))]
    return float(_p_series(n, shed).sum())


def gen_capacity_mw(n: pypsa.Network, buses: pd.Index | None = None) -> float:
    gens = n.generators.loc[non_shedding_generators(n)]
    if buses is not None:
        gens = gens[gens.bus.astype(str).isin(pd.Index(buses).astype(str))]
    cap = float(gens.p_nom.sum()) if len(gens) else 0.0
    if not n.storage_units.empty:
        su = n.storage_units
        if buses is not None:
            su = su[su.bus.astype(str).isin(pd.Index(buses).astype(str))]
        cap += float(su.p_nom.sum()) if len(su) else 0.0
    return cap


def _loading(p0: pd.Series, s_nom: pd.Series) -> pd.Series:
    denom = s_nom.replace(0, np.nan)
    return p0.abs() / denom


def line_loading_metrics(
    n: pypsa.Network,
    buses: pd.Index | None,
    thr85: float = 0.85,
    thr100: float = 1.0,
) -> dict[str, Any]:
    """Line metrics. If buses is set, only branches with both ends in the set."""
    sn = _snap(n)
    if n.lines.empty:
        return {
            "analysis_boundary": "sn0" if buses is not None else "whole_system",
            "n_lines": 0,
            "line_loading_mean": float("nan"),
            "line_loading_max": float("nan"),
            "n_lines_gt_85pct": 0,
            "pct_lines_gt_85pct": float("nan"),
            "n_lines_gt_100pct": 0,
            "pct_lines_gt_100pct": float("nan"),
        }
    if buses is None:
        idx = n.lines.index
        boundary = "whole_system"
    else:
        idx = n.lines.index[sn0_branch_mask(n.lines, buses)]
        boundary = "sn0"
    if len(idx) == 0 or n.lines_t.p0.empty:
        load = pd.Series(dtype=float)
    else:
        p0 = n.lines_t.p0.loc[sn].reindex(idx).fillna(0.0)
        load = _loading(p0, n.lines.s_nom.reindex(idx))
    return {
        "analysis_boundary": boundary,
        "n_lines": int(len(idx)),
        "line_loading_mean": float(load.mean()) if len(load) else float("nan"),
        "line_loading_max": float(load.max()) if len(load) else float("nan"),
        "n_lines_gt_85pct": int((load > thr85).sum()) if len(load) else 0,
        "pct_lines_gt_85pct": float((load > thr85).mean() * 100) if len(load) else float("nan"),
        "n_lines_gt_100pct": int((load > thr100).sum()) if len(load) else 0,
        "pct_lines_gt_100pct": float((load > thr100).mean() * 100) if len(load) else float("nan"),
    }


def shedding_by_subnetwork(n: pypsa.Network) -> dict[str, float]:
    ensure_topology(n)
    out: dict[str, float] = {}
    shed = shedding_generators(n)
    p = _p_series(n, shed)
    for sn_id in n.sub_networks.index:
        buses = n.buses.index[n.buses.sub_network.astype(str) == str(sn_id)]
        names = shed[n.generators.loc[shed, "bus"].astype(str).isin(buses.astype(str))]
        out[str(sn_id)] = float(p.reindex(names).fillna(0.0).sum())
    return out


def load_by_subnetwork(n: pypsa.Network) -> dict[str, float]:
    ensure_topology(n)
    out: dict[str, float] = {}
    for sn_id in n.sub_networks.index:
        buses = n.buses.index[n.buses.sub_network.astype(str) == str(sn_id)]
        out[str(sn_id)] = load_mw(n, buses)
    return out


def dual_boundary_metrics(n: pypsa.Network, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """
    Whole-system and SN0 views of the same solved network.

    Line denominators on the backbone exclude satellite branches. Shedding on
    SN0 is load-shedding generators sited on SN0 buses only.
    """
    pf = (cfg or {}).get("power_flow", {})
    thr85 = float(pf.get("congestion_threshold", 0.85))
    thr100 = float(pf.get("overload_threshold", 1.0))
    ensure_topology(n)
    sn0 = sn0_bus_index(n)
    by_sn_shed = shedding_by_subnetwork(n)
    by_sn_load = load_by_subnetwork(n)
    sat_load = sum(v for k, v in by_sn_load.items() if k != SN0_ID)
    sat_shed = sum(v for k, v in by_sn_shed.items() if k != SN0_ID)

    whole_lines = line_loading_metrics(n, None, thr85, thr100)
    sn0_lines = line_loading_metrics(n, sn0, thr85, thr100)

    whole = {
        "analysis_boundary": "whole_system",
        "n_buses": int(len(n.buses)),
        "n_sub_networks": int(n.sub_networks.shape[0]),
        "load_mw": load_mw(n),
        "gen_capacity_mw": gen_capacity_mw(n),
        "shedding_mw": shedding_mw(n),
        "shedding_by_sn": by_sn_shed,
        "load_by_sn": by_sn_load,
        "satellite_load_mw": sat_load,
        "satellite_shedding_mw": sat_shed,
        **{k: v for k, v in whole_lines.items() if k != "analysis_boundary"},
        "line_metrics_boundary": whole_lines["analysis_boundary"],
    }
    backbone = {
        "analysis_boundary": "sn0",
        "n_buses": int(len(sn0)),
        "load_mw": load_mw(n, sn0),
        "gen_capacity_mw": gen_capacity_mw(n, sn0),
        "shedding_mw": shedding_mw(n, sn0),
        **{k: v for k, v in sn0_lines.items() if k != "analysis_boundary"},
        "line_metrics_boundary": sn0_lines["analysis_boundary"],
    }
    return {
        "whole_system": whole,
        "backbone_sn0": backbone,
        "metric_boundaries": {
            "whole_system.load_mw": "whole_system",
            "whole_system.shedding_mw": "whole_system",
            "whole_system.line_loading_*": "whole_system",
            "backbone_sn0.load_mw": "sn0",
            "backbone_sn0.shedding_mw": "sn0",
            "backbone_sn0.line_loading_*": "sn0",
        },
    }


def flatten_for_csv(boundaries: dict[str, Any], prefix_whole: str = "ws", prefix_sn0: str = "sn0") -> dict[str, Any]:
    """Flat columns for layer tables; each value's boundary is in the prefix."""
    w = boundaries["whole_system"]
    s = boundaries["backbone_sn0"]
    skip = {"shedding_by_sn", "load_by_sn", "analysis_boundary", "line_metrics_boundary"}
    out: dict[str, Any] = {}
    for k, v in w.items():
        if k in skip:
            continue
        out[f"{prefix_whole}_{k}"] = v
    for k, v in s.items():
        if k in skip:
            continue
        out[f"{prefix_sn0}_{k}"] = v
    out["ws_analysis_boundary"] = "whole_system"
    out["sn0_analysis_boundary"] = "sn0"
    return out
