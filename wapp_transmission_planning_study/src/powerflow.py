"""AC and DC power-flow execution with documented fallbacks."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pypsa


def run_power_flow(n: pypsa.Network, cfg: dict[str, Any]) -> dict[str, Any]:
    """
    Primary solver selected by config power_flow.method:
      - ac: nonlinear AC PF (n.pf), optional LPF seed / diagnostic on failure
      - dc: linear DC approximation (n.lpf)
      - dc_opf: linearized DC OPF (n.optimize); dispatch-only, no expansion
    """
    method = cfg["power_flow"].get("method", "ac")
    if method == "dc":
        return run_dc_power_flow(n, cfg)
    if method == "dc_opf":
        return run_dc_opf(n, cfg)
    return run_ac_power_flow(n, cfg)


def run_dc_power_flow(n: pypsa.Network, cfg: dict[str, Any]) -> dict[str, Any]:
    """DC linear power flow (PyPSA LPF): active-power only, flat voltage magnitudes."""
    result: dict[str, Any] = {
        "method": "dc",
        "converged": False,
        "n_iter": None,
        "error": None,
        "subnetwork_convergence": {},
        "warnings": [],
        "lpf_diagnostic": None,
    }
    try:
        n.lpf()
        result["converged"] = True
        result["warnings"].append(
            "DC linear power flow (LPF) completed; reactive power and voltage "
            "magnitudes are not modeled."
        )
        n.determine_network_topology()
        result["subnetwork_convergence"] = {
            str(idx): True for idx in n.sub_networks.index
        }
    except Exception as e:
        result["warnings"].append(f"DC LPF raised {type(e).__name__}: {e}")
        result["converged"] = False
        result["error"] = str(e)
    return result


def _opf_solved(status: Any, condition: Any) -> bool:
    s = str(status).lower()
    c = str(condition).lower()
    return s in {"ok", "optimal", "warning"} and c in {"optimal", "ok", "solved"}


def run_dc_opf(n: pypsa.Network, cfg: dict[str, Any]) -> dict[str, Any]:
    """
    Dispatch-only DC OPF via linopy (`n.optimize`).

    Enforces |f| ≤ s_nom · s_max_pu. Default s_max_pu=1.0 so the limit is the
    corrected thermal rating (elec.nc stores 0.7 for OPF-constrained Earth runs).
    Does not fall back to LPF on failure — callers must keep metric_source=dc_opf.
    """
    pf_cfg = cfg.get("power_flow", {})
    s_max = float(pf_cfg.get("opf_s_max_pu", 1.0))
    solver = str(pf_cfg.get("opf_solver", "highs"))
    result: dict[str, Any] = {
        "method": "dc_opf",
        "converged": False,
        "n_iter": None,
        "error": None,
        "subnetwork_convergence": {},
        "warnings": [],
        "lpf_diagnostic": None,
        "opf_s_max_pu": s_max,
        "solver": solver,
        "solver_status": None,
        "solver_condition": None,
    }
    if not n.lines.empty:
        n.lines["s_max_pu"] = s_max
    if not n.transformers.empty:
        n.transformers["s_max_pu"] = s_max
    # elec.nc carries OSM extras (bus0_lon, voltage_bus0, …). PyPSA 0.32
    # consistency_check / get_strongly_meshed_buses treat every "bus*" column
    # as a port, which raises or splits nodal balance on fake bus ids.
    dropped: list[str] = []
    for table in (n.lines, n.transformers, n.links):
        if table.empty:
            continue
        extra = [
            c
            for c in table.columns
            if "bus" in str(c).lower()
            and str(c) != "bus"
            and not (str(c).startswith("bus") and str(c)[3:].isdigit())
        ]
        if extra:
            table.drop(columns=extra, inplace=True)
            dropped.extend(extra)
    if dropped:
        result["warnings"].append(
            "Dropped non-port bus* columns before OPF: "
            + ", ".join(sorted(set(dropped)))
        )
    if "marginal_cost" in n.generators.columns:
        n.generators["marginal_cost"] = n.generators["marginal_cost"].fillna(0.0)
    # PF pipeline writes generators_t.p_set; OPF would pin p == p_set and
    # reproduce fixed injection. Clear so the solver can redispatch.
    if hasattr(n.generators_t, "p_set") and not n.generators_t.p_set.empty:
        n.generators_t.p_set = pd.DataFrame(index=n.snapshots)
        result["warnings"].append(
            "Cleared generators_t.p_set before OPF so dispatch is not pinned "
            "to the proportional PF injection."
        )

    try:
        status, condition = n.optimize(solver_name=solver)
        result["solver_status"] = str(status)
        result["solver_condition"] = str(condition)
        result["converged"] = _opf_solved(status, condition)
        if result["converged"]:
            result["warnings"].append(
                f"DC OPF (n.optimize/{solver}) solved with s_max_pu={s_max} "
                "on lines and transformers (limit = s_nom · s_max_pu). "
                "Dispatch-only; p_nom/s_nom are not extendable."
            )
        else:
            result["error"] = (
                f"OPF did not solve: status={status} condition={condition}"
            )
            result["warnings"].append(
                result["error"] + " (no LPF fallback; metric_source remains dc_opf)"
            )
        n.determine_network_topology()
        result["subnetwork_convergence"] = {
            str(idx): bool(result["converged"]) for idx in n.sub_networks.index
        }
    except Exception as e:
        result["error"] = f"{type(e).__name__}: {e}"
        result["warnings"].append(
            f"DC OPF raised {type(e).__name__}: {e} "
            "(no LPF fallback; metric_source remains dc_opf)"
        )
        result["converged"] = False
    return result


def run_ac_power_flow(n: pypsa.Network, cfg: dict[str, Any]) -> dict[str, Any]:
    """
    Primary: nonlinear AC PF (n.pf).
    On failure: record diagnostics; optionally run LPF as a separate diagnostic.
    Does not alter physical inputs solely to force AC convergence.
    """
    pf_cfg = cfg["power_flow"]
    result: dict[str, Any] = {
        "method": "ac",
        "converged": False,
        "n_iter": None,
        "error": None,
        "subnetwork_convergence": {},
        "warnings": [],
        "lpf_diagnostic": None,
    }

    def _parse_status(status, result_dict):
        conv = status.get("converged")
        n_iter = status.get("n_iter")
        err = status.get("error")
        if conv is not None and hasattr(conv, "iloc"):
            all_true = bool(conv.all(axis=None))
            result_dict["converged"] = all_true
            result_dict["subnetwork_convergence"] = {
                str(c): bool(conv.iloc[0][c]) if conv.shape[0] else False
                for c in conv.columns
            }
        else:
            result_dict["converged"] = bool(conv)
        if n_iter is not None and hasattr(n_iter, "iloc"):
            result_dict["n_iter"] = {
                str(c): int(n_iter.iloc[0][c]) if pd.notna(n_iter.iloc[0][c]) else None
                for c in n_iter.columns
            }
        if err is not None and hasattr(err, "iloc"):
            result_dict["error"] = {
                str(c): float(err.iloc[0][c]) if pd.notna(err.iloc[0][c]) else None
                for c in err.columns
            }
        failed = [k for k, v in result_dict["subnetwork_convergence"].items() if not v]
        if failed:
            result_dict["warnings"].append(
                f"AC PF did not converge for sub-networks: {failed}"
            )
            result_dict["converged"] = False

    try:
        status = n.pf()
        _parse_status(status, result)
    except Exception as e:
        result["warnings"].append(f"AC PF raised {type(e).__name__}: {e}")
        result["converged"] = False

    # Documented numerical remedy (does not change physical inputs):
    # seed AC from a linear PF solution and retry once.
    if (not result["converged"]) and pf_cfg.get("fallback_lpf", True):
        try:
            n.lpf()
            result["warnings"].append(
                "Applied documented remedy: LPF seed then retry AC (use_seed=True)."
            )
            status2 = n.pf(use_seed=True)
            _parse_status(status2, result)
            if result["converged"]:
                result["warnings"].append("AC converged after LPF seed.")
        except Exception as e:
            result["warnings"].append(
                f"LPF-seed AC retry failed: {type(e).__name__}: {e}"
            )

    if (not result["converged"]) and pf_cfg.get("fallback_lpf", True):
        try:
            n_lpf = n.copy()
            n_lpf.lpf()
            result["lpf_diagnostic"] = {
                "ran": True,
                "label": "linear_power_flow_diagnostic_only",
                "note": "LPF is not the primary AC result; kept separate.",
            }
            result["_lpf_network"] = n_lpf
        except Exception as e:
            result["lpf_diagnostic"] = {
                "ran": False,
                "error": f"{type(e).__name__}: {e}",
            }

    return result


def active_reactive_balance(n: pypsa.Network) -> dict[str, float]:
    sn = n.snapshots[0]
    gen_p = float(n.generators_t.p.loc[sn].sum()) if not n.generators_t.p.empty else 0.0
    gen_q = float(n.generators_t.q.loc[sn].sum()) if hasattr(n.generators_t, "q") and not n.generators_t.q.empty else float("nan")
    load_p = float(n.loads_t.p.loc[sn].sum()) if not n.loads_t.p.empty else float(n.loads_t.p_set.loc[sn].sum())
    load_q = float(n.loads_t.q.loc[sn].sum()) if hasattr(n.loads_t, "q") and not n.loads_t.q.empty else float("nan")
    # line losses approx p0+p1
    if not n.lines_t.p0.empty:
        line_loss = float((n.lines_t.p0.loc[sn] + n.lines_t.p1.loc[sn]).sum())
    else:
        line_loss = float("nan")
    if hasattr(n.lines_t, "q0") and not n.lines_t.q0.empty:
        line_q_loss = float((n.lines_t.q0.loc[sn] + n.lines_t.q1.loc[sn]).sum())
    else:
        line_q_loss = float("nan")
    return {
        "generation_p_mw": gen_p,
        "generation_q_mvar": gen_q,
        "demand_p_mw": load_p,
        "demand_q_mvar": load_q,
        "line_p_loss_mw": line_loss,
        "line_q_loss_mvar": line_q_loss,
        "p_balance_gen_minus_load_mw": gen_p - load_p,
    }
