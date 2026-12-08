"""N-1 contingency analysis on the SN0 backbone (phase 1: BODF / lpf_contingency)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pypsa

from .backbone import sn0_branch_mask, sn0_bus_index
from .prepare import assign_slack_and_pv


def pin_opf_dispatch_for_pf(n: pypsa.Network) -> None:
    """Copy OPF dispatch into p_set so post-contingency LPF holds injections fixed."""
    if n.generators_t.p.empty:
        return
    n.generators_t.p_set = n.generators_t.p.copy()


def run_n1_fixed_injection(
    n: pypsa.Network,
    cfg: dict[str, Any],
    line_ids: list[str] | None = None,
) -> pd.DataFrame:
    """
    Phase 1: PyPSA ``n.lpf_contingency`` (branch outage distribution factors)
    with injections frozen at the constrained min-shed OPF (or PF fallback).

    Transformers are not contingenced in phase 1 (see docs/LAYER4_N1.md).
    """
    pf = cfg.get("power_flow", {})
    thr100 = float(pf.get("overload_threshold", 1.0))
    sn0 = sn0_bus_index(n)
    if line_ids is None:
        mask = sn0_branch_mask(n.lines, sn0)
        line_ids = [str(i) for i in n.lines.index[mask]]

    pin_opf_dispatch_for_pf(n)
    assign_slack_and_pv(n)
    snap = n.snapshots[0]
    outages = [("Line", k) for k in line_ids if k in n.lines.index]
    p0 = n.lpf_contingency(snap, branch_outages=outages)

    # Index is a MultiIndex (component, name); columns: 'base' plus each outage
    if isinstance(p0.index, pd.MultiIndex):
        line_flows = p0.xs("Line", level=0)
    else:
        line_flows = p0.loc[n.lines.index]
    s_nom = n.lines.s_nom.reindex(line_flows.index).replace(0, np.nan)

    rows = []
    for k in line_ids:
        col = ("Line", k)
        if col not in line_flows.columns:
            # some PyPSA versions stringify the tuple
            if k in line_flows.columns:
                col = k
            else:
                rows.append(
                    {
                        "contingency_line": k,
                        "converged": False,
                        "error": "outage column missing",
                        "max_loading": np.nan,
                        "n_lines_gt_100pct": np.nan,
                        "mean_loading": np.nan,
                    }
                )
                continue
        flow = line_flows[col].abs()
        load = flow / s_nom
        finite = load.replace([np.inf, -np.inf], np.nan)
        singular = bool((~np.isfinite(load.astype(float))).any())
        rows.append(
            {
                "contingency_line": k,
                "converged": True,
                "error": "singular_bodf" if singular else None,
                "max_loading": (
                    np.inf
                    if singular
                    else (float(finite.max()) if finite.notna().any() else np.nan)
                ),
                "n_lines_gt_100pct": int((finite > thr100).sum()) if finite.notna().any() else 0,
                "mean_loading": float(finite.mean()) if finite.notna().any() else np.nan,
            }
        )
    return pd.DataFrame(rows)


def n1_summary_row(tx: str, df: pd.DataFrame, intact: dict[str, Any]) -> dict[str, Any]:
    ok = df[df["converged"] == True].copy() if not df.empty else df  # noqa: E712
    if len(ok):
        finite_mask = np.isfinite(ok["max_loading"].astype(float))
        finite = ok.loc[finite_mask]
        n_singular = int((~finite_mask).sum())
    else:
        finite = ok
        n_singular = 0
    worst = (
        finite.sort_values("max_loading", ascending=False).head(1) if len(finite) else None
    )
    return {
        "scenario": tx,
        "analysis_boundary": "sn0",
        "n_contingencies": int(len(df)),
        "n_converged": int(ok["converged"].sum()) if len(ok) else 0,
        "n_singular_bodf": n_singular,
        "intact_max_loading": intact.get("line_loading_max"),
        "intact_n_lines_gt_100pct": intact.get("n_lines_gt_100pct"),
        "n1_max_loading_worst": float(finite["max_loading"].max()) if len(finite) else np.nan,
        "n1_max_loading_mean": float(finite["max_loading"].mean()) if len(finite) else np.nan,
        "n1_n_overloads_worst": float(ok["n_lines_gt_100pct"].max()) if len(ok) else np.nan,
        "n1_n_overloads_mean": float(ok["n_lines_gt_100pct"].mean()) if len(ok) else np.nan,
        "n1_n_overloads_worst_finite": float(finite["n_lines_gt_100pct"].max()) if len(finite) else np.nan,
        "worst_contingency_line": (
            str(worst["contingency_line"].iloc[0]) if worst is not None and len(worst) else None
        ),
        "method": "pypsa_lpf_contingency_bodf",
    }


def run_n1_phase2_minshed(
    n: pypsa.Network,
    cfg: dict[str, Any],
    top_lines: list[str],
    run_min_shed,
) -> pd.DataFrame:
    """Optional: min-shed OPF after actually removing the top-N worst lines."""
    from .accounting import shedding_mw

    rows = []
    for k in top_lines:
        if k not in n.lines.index:
            continue
        n_c = n.copy()
        n_c.remove("Line", k)
        meta = run_min_shed(n_c, cfg, s_max_pu=1.0, tie_break="none")
        buses = sn0_bus_index(n_c)
        rows.append(
            {
                "contingency_line": k,
                "converged": bool(meta.get("converged")),
                "LS_sn0": shedding_mw(n_c, buses),
                "error": meta.get("error"),
            }
        )
    return pd.DataFrame(rows)
