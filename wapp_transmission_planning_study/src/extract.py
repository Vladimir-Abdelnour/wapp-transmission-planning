"""Results extraction for one solved (or attempted) case."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pypsa

from .powerflow import active_reactive_balance


def _loading(p0: pd.Series, s_nom: pd.Series) -> pd.Series:
    denom = s_nom.replace(0, np.nan)
    return p0.abs() / denom


def slack_diagnostics(n: pypsa.Network) -> dict[str, Any]:
    """Slack-generator output for PF vs hydro-dispatch / OPF comparison."""
    sn = n.snapshots[0]
    out: dict[str, Any] = {
        "total_slack_mw": 0.0,
        "slack_share_pct": 0.0,
        "largest_slack_gen": None,
        "largest_slack_mw": 0.0,
        "largest_slack_name": None,
    }
    if "control" not in n.generators.columns:
        return out
    slack_idx = n.generators.index[n.generators["control"].astype(str) == "Slack"]
    if slack_idx.empty:
        return out
    if not n.generators_t.p.empty:
        p = n.generators_t.p.loc[sn]
    elif not n.generators_t.p_set.empty:
        p = n.generators_t.p_set.loc[sn]
    else:
        return out
    slack_p = p.reindex(slack_idx).fillna(0.0)
    abs_p = slack_p.abs()
    total_slack = float(abs_p.sum())
    total_gen = float(p.sum())
    out["total_slack_mw"] = total_slack
    out["slack_share_pct"] = (
        100.0 * total_slack / total_gen if abs(total_gen) > 1e-12 else 0.0
    )
    if len(abs_p) and float(abs_p.max()) > 0:
        name = str(abs_p.idxmax())
        mw = float(abs_p.max())
        out["largest_slack_name"] = name
        out["largest_slack_mw"] = mw
        out["largest_slack_gen"] = f"{name} ({mw:.3f} MW)"
    return out


def write_slack_audit(summaries: list[dict[str, Any]], path: Path) -> Path:
    cols = [
        "case_id",
        "metric_source",
        "hydro_treatment",
        "total_slack_mw",
        "slack_share_pct",
        "largest_slack_gen",
        "largest_slack_mw",
        "unmet_demand_mw",
        "line_loading_mean",
        "n_lines_gt_85pct",
        "n_lines_gt_100pct",
        "convergence_status",
    ]
    rows = []
    for s in summaries:
        rows.append({c: s.get(c) for c in cols})
    df = pd.DataFrame(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    return path


def extract_case_results(
    n: pypsa.Network,
    case_id: str,
    gen: str,
    load: str,
    tx: str,
    pf_meta: dict[str, Any],
    cfg: dict[str, Any],
    network_for_metrics: pypsa.Network | None = None,
) -> dict[str, Any]:
    """
    Extract required per-case outputs.
    If AC failed and LPF diagnostic network is provided, metrics are tagged accordingly.
    """
    m = network_for_metrics or n
    sn = m.snapshots[0]
    pf_cfg = cfg["power_flow"]
    v_min = float(pf_cfg["voltage_min_pu"])
    v_max = float(pf_cfg["voltage_max_pu"])
    thr85 = float(pf_cfg["congestion_threshold"])
    thr100 = float(pf_cfg["overload_threshold"])

    used_lpf = network_for_metrics is not None and not pf_meta.get("converged", False)
    method = pf_meta.get("method")
    if method == "dc_opf":
        metric_source = "dc_opf"
    elif method == "dc":
        metric_source = "dc"
    elif used_lpf:
        metric_source = "lpf_diagnostic"
    else:
        metric_source = "ac" if pf_meta.get("converged") else "ac_partial"

    bal = active_reactive_balance(m)

    # Voltages
    if not m.buses_t.v_mag_pu.empty:
        v = m.buses_t.v_mag_pu.loc[sn]
        va = m.buses_t.v_ang.loc[sn] if not m.buses_t.v_ang.empty else pd.Series(dtype=float)
    else:
        v = pd.Series(dtype=float)
        va = pd.Series(dtype=float)

    # Line flows / loading
    if not m.lines_t.p0.empty:
        lp0 = m.lines_t.p0.loc[sn]
        lq0 = m.lines_t.q0.loc[sn] if hasattr(m.lines_t, "q0") and not m.lines_t.q0.empty else pd.Series(0.0, index=lp0.index)
        line_load = _loading(lp0, m.lines.s_nom.reindex(lp0.index))
    else:
        lp0 = pd.Series(dtype=float)
        lq0 = pd.Series(dtype=float)
        line_load = pd.Series(dtype=float)

    if not m.transformers_t.p0.empty:
        tp0 = m.transformers_t.p0.loc[sn]
        tq0 = (
            m.transformers_t.q0.loc[sn]
            if hasattr(m.transformers_t, "q0") and not m.transformers_t.q0.empty
            else pd.Series(0.0, index=tp0.index)
        )
        tx_load = _loading(tp0, m.transformers.s_nom.reindex(tp0.index))
    else:
        tp0 = pd.Series(dtype=float)
        tq0 = pd.Series(dtype=float)
        tx_load = pd.Series(dtype=float)

    shed_idx = m.generators.index[m.generators.index.str.startswith("load_shedding")]
    unmet = (
        float(m.generators_t.p.loc[sn, shed_idx].sum())
        if len(shed_idx) and not m.generators_t.p.empty
        else 0.0
    )

    # Also count p_set shedding if p empty
    if unmet == 0.0 and len(shed_idx) and not m.generators_t.p_set.empty:
        unmet = float(m.generators_t.p_set.loc[sn, shed_idx].sum())

    n.determine_network_topology() if not hasattr(n.buses, "sub_network") else None
    try:
        n_islands = int(n.sub_networks.shape[0])
    except Exception:
        n.determine_network_topology()
        n_islands = int(n.sub_networks.shape[0])

    summary = {
        "case_id": case_id,
        "generation_dataset": gen,
        "load_dataset": load,
        "transmission_scenario": tx,
        "convergence_status": bool(pf_meta.get("converged")),
        "metric_source": metric_source,
        "n_iter": pf_meta.get("n_iter"),
        "pf_error": pf_meta.get("error"),
        "pf_warnings": pf_meta.get("warnings", []),
        **bal,
        "unmet_demand_mw": unmet,
        "n_islands": n_islands,
        "line_loading_mean": float(line_load.mean()) if len(line_load) else float("nan"),
        "line_loading_max": float(line_load.max()) if len(line_load) else float("nan"),
        "transformer_loading_mean": float(tx_load.mean()) if len(tx_load) else float("nan"),
        "transformer_loading_max": float(tx_load.max()) if len(tx_load) else float("nan"),
        "n_lines_gt_85pct": int((line_load > thr85).sum()) if len(line_load) else 0,
        "pct_lines_gt_85pct": float((line_load > thr85).mean() * 100) if len(line_load) else float("nan"),
        "n_lines_gt_100pct": int((line_load > thr100).sum()) if len(line_load) else 0,
        "pct_lines_gt_100pct": float((line_load > thr100).mean() * 100) if len(line_load) else float("nan"),
        "n_transformers_gt_85pct": int((tx_load > thr85).sum()) if len(tx_load) else 0,
        "n_transformers_gt_100pct": int((tx_load > thr100).sum()) if len(tx_load) else 0,
        "v_mag_pu_min": float(v.min()) if len(v) else float("nan"),
        "v_mag_pu_max": float(v.max()) if len(v) else float("nan"),
        "n_buses_outside_voltage_limits": int(((v < v_min) | (v > v_max)).sum()) if len(v) else 0,
        "total_generation_mw": bal["generation_p_mw"],
        "total_demand_mw": bal["demand_p_mw"],
        "total_p_losses_mw": bal["line_p_loss_mw"],
        "total_q_losses_mvar": bal["line_q_loss_mvar"],
        "hydro_treatment": cfg.get("hydro", {}).get("treatment"),
        **slack_diagnostics(m),
    }

    tables = {
        "buses": pd.DataFrame(
            {
                "v_mag_pu": v,
                "v_ang_rad": va.reindex(v.index) if len(va) else np.nan,
            }
        ),
        "lines": pd.DataFrame(
            {
                "p0_mw": lp0,
                "q0_mvar": lq0.reindex(lp0.index) if len(lq0) else np.nan,
                "s_nom_mva": m.lines.s_nom.reindex(lp0.index),
                "loading": line_load,
            }
        ),
        "transformers": pd.DataFrame(
            {
                "p0_mw": tp0,
                "q0_mvar": tq0.reindex(tp0.index) if len(tq0) else np.nan,
                "s_nom_mva": m.transformers.s_nom.reindex(tp0.index),
                "loading": tx_load,
            }
        ),
        "generators": pd.DataFrame(
            {
                "p_mw": m.generators_t.p.loc[sn] if not m.generators_t.p.empty else np.nan,
                "q_mvar": m.generators_t.q.loc[sn]
                if hasattr(m.generators_t, "q") and not m.generators_t.q.empty
                else np.nan,
                "p_nom": m.generators.p_nom,
                "control": m.generators.control if "control" in m.generators else np.nan,
                "carrier": m.generators.carrier if "carrier" in m.generators else np.nan,
            }
        ),
    }

    return {"summary": summary, "tables": tables, "pf_meta": pf_meta}
