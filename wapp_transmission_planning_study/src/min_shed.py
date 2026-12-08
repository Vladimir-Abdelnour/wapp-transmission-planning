"""Minimum-shedding DC OPF (physical load-serving, not VOLL economics)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pypsa

from .accounting import dual_boundary_metrics, flatten_for_csv, shedding_generators
from .powerflow import _opf_solved


def drop_osm_extra_bus_columns(n: pypsa.Network) -> list[str]:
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
    return sorted(set(dropped))


def clear_generator_p_set(n: pypsa.Network) -> bool:
    if hasattr(n.generators_t, "p_set") and not n.generators_t.p_set.empty:
        n.generators_t.p_set = pd.DataFrame(index=n.snapshots)
        return True
    return False


def bus_demand_mw(n: pypsa.Network, bus: str) -> pd.Series:
    """Active demand at one bus, summed across loads, for every snapshot."""
    loads = n.loads.index[n.loads.bus.astype(str) == str(bus)]
    if len(loads) == 0 or n.loads_t.p_set.empty:
        return pd.Series(0.0, index=n.snapshots)
    return (
        n.loads_t.p_set.reindex(columns=loads).reindex(n.snapshots).sum(axis=1).fillna(0.0).clip(lower=0.0)
    )


def cap_shedding_at_local_demand(n: pypsa.Network) -> int:
    """Enforce ``0 <= LS_{b,t} <= D_{b,t}`` using demand already on the network.

    Call this after load scaling and topology edits. A shedding generator that
    exceeds local demand injects power that is served somewhere else, so the
    bus total is not unserved demand.
    """
    ls = shedding_generators(n)
    if ls.empty:
        return 0
    if n.generators_t.p_max_pu.empty:
        n.generators_t.p_max_pu = pd.DataFrame(1.0, index=n.snapshots, columns=n.generators.index)
    for name in ls.difference(n.generators_t.p_max_pu.columns):
        n.generators_t.p_max_pu[name] = 1.0
    for name in ls:
        bus = str(n.generators.at[name, "bus"])
        demand = bus_demand_mw(n, bus)
        peak = float(demand.max()) if len(demand) else 0.0
        n.generators.at[name, "p_nom_extendable"] = False
        n.generators.at[name, "p_min_pu"] = 0.0
        if peak <= 1e-9:
            n.generators.at[name, "p_nom"] = 0.0
            n.generators.at[name, "p_max_pu"] = 0.0
            n.generators_t.p_max_pu.loc[:, name] = 0.0
            continue
        n.generators.at[name, "p_nom"] = peak
        n.generators.at[name, "p_max_pu"] = 1.0
        n.generators_t.p_max_pu.loc[:, name] = (demand / peak).to_numpy()
    return int(len(ls))


def apply_min_shed_costs(n: pypsa.Network, ls_cost: float = 1.0) -> None:
    """Primary objective: min Σ LS. Supply costs 0; LS cost = ls_cost."""
    if not n.generators.empty:
        n.generators["marginal_cost"] = 0.0
    if not n.storage_units.empty and "marginal_cost" in n.storage_units.columns:
        n.storage_units["marginal_cost"] = 0.0
    if n.generators.empty:
        return
    ls = shedding_generators(n)
    if len(ls):
        n.generators.loc[ls, "marginal_cost"] = float(ls_cost)
        n.generators.loc[ls, "p_nom_extendable"] = False
        cap_shedding_at_local_demand(n)


def restore_gem_costs(n: pypsa.Network, cfg: dict[str, Any]) -> None:
    gem = cfg.get("gem", {})
    vre = float(gem.get("marginal_cost_vre", 0.0))
    thermal = float(gem.get("marginal_cost_thermal", 50.0))
    ls = set(shedding_generators(n))
    for name, row in n.generators.iterrows():
        if name in ls:
            continue
        carrier = str(row.get("carrier", "")).lower()
        if carrier in {"solar", "onwind", "offwind", "hydro", "ror", "load_shedding"}:
            n.generators.at[name, "marginal_cost"] = vre
        else:
            n.generators.at[name, "marginal_cost"] = thermal
    if not n.storage_units.empty:
        for name, row in n.storage_units.iterrows():
            carrier = str(row.get("carrier", "")).lower()
            if carrier in {"hydro", "ror"}:
                n.storage_units.at[name, "marginal_cost"] = vre
            else:
                n.storage_units.at[name, "marginal_cost"] = thermal


def lock_shedding_at_solution(n: pypsa.Network) -> None:
    """Fix LS dispatch at the primary min-shed solution for a secondary OPF."""
    sn = n.snapshots[0]
    ls = shedding_generators(n)
    if ls.empty or n.generators_t.p.empty:
        return
    p = n.generators_t.p.loc[sn].reindex(ls).fillna(0.0)
    for name, mw in p.items():
        val = max(float(mw), 0.0)
        n.generators.at[name, "p_nom"] = max(val, 1e-6)
        n.generators.at[name, "p_min_pu"] = 1.0 if val > 1e-6 else 0.0
        n.generators.at[name, "p_max_pu"] = 1.0


def extract_line_duals(n: pypsa.Network) -> pd.DataFrame:
    """Shadow prices on line and transformer thermal limits.

    The primary objective coefficient of shedding is 1, so a dual is MW of
    shedding per MW of rating, not a currency congestion price. For an upper
    bound, ``marginal_shed_reduction_mw_per_mw = -shadow_price``.
    """
    rows = []
    sn = n.snapshots[0]
    loading = pd.Series(dtype=float)
    if not n.lines.empty and not n.lines_t.p0.empty:
        loading = n.lines_t.p0.loc[sn].abs() / n.lines.s_nom.replace(0, np.nan)
    if not n.transformers.empty and not n.transformers_t.p0.empty:
        tx_loading = n.transformers_t.p0.loc[sn].abs() / n.transformers.s_nom.replace(0, np.nan)
        loading = pd.concat([loading, tx_loading])

    model = getattr(n, "model", None)
    if model is None:
        return pd.DataFrame(
            columns=[
                "line",
                "branch",
                "component",
                "constraint",
                "shadow_price",
                "marginal_shed_reduction_mw_per_mw",
                "loading",
            ]
        )

    for cname, constraint in model.constraints.items():
        if "dual" not in constraint:
            continue
        cname_s = str(cname)
        if cname_s.startswith("Line-"):
            component = "line"
        elif cname_s.startswith("Transformer-"):
            component = "transformer"
        else:
            continue
        if "upper" not in cname_s and "lower" not in cname_s:
            continue
        try:
            dual = constraint.dual
            if hasattr(dual, "to_pandas"):
                df = dual.to_pandas()
            else:
                continue
            if isinstance(df, pd.DataFrame):
                series = df.iloc[0] if sn in df.index else df.iloc[0]
            else:
                series = df
            for line, val in series.items():
                line_id = str(line)
                dual = float(val)
                reduction = -dual if "upper" in cname_s else dual
                rows.append(
                    {
                        "line": line_id,
                        "branch": line_id,
                        "component": component,
                        "constraint": cname_s,
                        "shadow_price": dual,
                        "marginal_shed_reduction_mw_per_mw": reduction,
                        "loading": float(loading.get(line_id, np.nan)),
                    }
                )
        except Exception:
            continue

    empty_cols = [
        "line",
        "branch",
        "component",
        "constraint",
        "shadow_price",
        "marginal_shed_reduction_mw_per_mw",
        "loading",
    ]
    if not rows:
        return pd.DataFrame(columns=empty_cols)
    out = pd.DataFrame(rows)
    out["abs_shadow"] = out["shadow_price"].abs()
    out = out.sort_values("abs_shadow", ascending=False)
    return out


def shedding_by_bus(n: pypsa.Network) -> pd.DataFrame:
    sn = n.snapshots[0]
    ls = shedding_generators(n)
    if ls.empty:
        return pd.DataFrame(columns=["bus", "country", "demand_mw", "shedding_mw", "within_local_bound"])
    p = n.generators_t.p.loc[sn].reindex(ls).fillna(0.0) if not n.generators_t.p.empty else pd.Series(0.0, index=ls)
    rows = []
    for name, mw in p.items():
        shed = float(mw)
        if abs(shed) < 1e-4:
            continue
        bus = str(n.generators.at[name, "bus"])
        country = str(n.buses.at[bus, "country"]) if bus in n.buses.index else ""
        demand = float(bus_demand_mw(n, bus).loc[sn])
        rows.append(
            {
                "generator": name,
                "bus": bus,
                "country": country,
                "demand_mw": demand,
                "shedding_mw": shed,
                "within_local_bound": bool(-1e-3 <= shed <= demand + 1e-3),
            }
        )
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    return df.sort_values("shedding_mw", ascending=False)


def _shed_total_mw(n: pypsa.Network) -> float:
    series = _shedding_series(n)
    if series.empty:
        return 0.0
    return float(series.sum())


def _shedding_series(n: pypsa.Network) -> pd.Series:
    ls = shedding_generators(n)
    if ls.empty or n.generators_t.p.empty:
        return pd.Series(dtype=float)
    return n.generators_t.p.loc[n.snapshots[0]].reindex(ls).fillna(0.0).clip(lower=0.0)


def _shedding_map(n: pypsa.Network) -> dict[str, float]:
    series = _shedding_series(n)
    return {str(name): float(mw) for name, mw in series.items()}


def power_balance_residual_mw(n: pypsa.Network) -> float:
    """Generation plus storage dispatch minus load. DC OPF has no losses."""
    sn = n.snapshots[0]
    gen = float(n.generators_t.p.loc[sn].sum()) if not n.generators_t.p.empty else 0.0
    load = float(n.loads_t.p_set.loc[sn].sum()) if not n.loads_t.p_set.empty else 0.0
    stor = 0.0
    if not n.storage_units.empty and not n.storage_units_t.p.empty:
        stor = float(n.storage_units_t.p.loc[sn].sum())
    return gen + stor - load


def run_min_shed_opf(
    n: pypsa.Network,
    cfg: dict[str, Any],
    s_max_pu: float,
    tie_break: str = "none",
) -> dict[str, Any]:
    """
    Dispatch-only DC OPF whose primary objective is minimum SN0 load shedding.

    Costs: load-shedding generators = 1, all other generators = 0.
    Does not use VOLL = 8000 €/MWh.

    ``tie_break="gem_cost"`` locks shedding at each bus, then minimizes GEM costs.
    ``tie_break="gem_cost_total"`` keeps only the total shedding within
    ``min_shed_total_tolerance_mw`` of the primary optimum and lets the second
    solve choose where that shedding sits. Line and transformer duals are taken
    from the primary minimum-shedding solve.
    """
    solver = str(cfg.get("power_flow", {}).get("opf_solver", "highs"))
    result: dict[str, Any] = {
        "method": "min_shed_dc_opf",
        "converged": False,
        "n_iter": None,
        "error": None,
        "warnings": [],
        "opf_s_max_pu": float(s_max_pu),
        "solver": solver,
        "solver_status": None,
        "solver_condition": None,
        "primary_objective": "min_sum_load_shedding",
        "tie_break": tie_break,
        "voll_used": False,
    }
    if not n.lines.empty:
        n.lines["s_max_pu"] = float(s_max_pu)
    if not n.transformers.empty:
        n.transformers["s_max_pu"] = float(s_max_pu)

    dropped = drop_osm_extra_bus_columns(n)
    if dropped:
        result["warnings"].append("Dropped non-port bus* columns: " + ", ".join(dropped))
    if clear_generator_p_set(n):
        result["warnings"].append("Cleared generators_t.p_set before min-shed OPF.")

    apply_min_shed_costs(n, ls_cost=1.0)
    if not n.generators.empty:
        n.generators["p_nom_extendable"] = False
    if not n.lines.empty:
        n.lines["s_nom_extendable"] = False

    try:
        status, condition = n.optimize(solver_name=solver, assign_all_duals=True)
        result["solver_status"] = str(status)
        result["solver_condition"] = str(condition)
        result["converged"] = _opf_solved(status, condition)
        if not result["converged"]:
            result["error"] = f"OPF did not solve: status={status} condition={condition}"
            return result
        result["primary_shed_mw"] = _shed_total_mw(n)
        result["primary_shedding_by_generator"] = _shedding_map(n)
        result["line_duals"] = extract_line_duals(n)
        result["warnings"].append(
            f"Min-shed DC OPF solved (HiGHS) with s_max_pu={s_max_pu}. "
            "Objective is Σ load shedding, not VOLL economic dispatch. "
            "Shedding at each bus is capped by that bus's demand."
        )
        if tie_break == "gem_cost":
            lock_shedding_at_solution(n)
            restore_gem_costs(n, cfg)
            ls = shedding_generators(n)
            n.generators.loc[ls, "marginal_cost"] = 0.0
            status2, cond2 = n.optimize(solver_name=solver)
            result["tie_break_status"] = str(status2)
            result["tie_break_condition"] = str(cond2)
            result["warnings"].append(
                "Secondary gem_cost OPF with shedding locked at the min-shed solution."
            )
        elif tie_break == "gem_cost_total":
            tol = float(cfg.get("power_flow", {}).get("min_shed_total_tolerance_mw", 0.05))
            cap = float(result["primary_shed_mw"]) + tol
            result["shed_total_tolerance_mw"] = tol
            saved_p = n.generators_t.p.copy()
            saved_p0 = n.lines_t.p0.copy()
            saved_p1 = n.lines_t.p1.copy() if not n.lines_t.p1.empty else None
            restore_gem_costs(n, cfg)
            ls = shedding_generators(n)
            n.generators.loc[ls, "marginal_cost"] = 0.0
            ls_names = [name for name in ls if float(n.generators.at[name, "p_nom"]) > 0.0]

            def _cap_total_shedding(network: pypsa.Network, snapshots) -> None:
                if not ls_names:
                    return
                dispatch = network.model["Generator-p"].loc[snapshots, ls_names]
                network.model.add_constraints(
                    dispatch.sum() <= cap,
                    name="Load-shedding-total-upper",
                )

            status2, cond2 = n.optimize(solver_name=solver, extra_functionality=_cap_total_shedding)
            result["tie_break_status"] = str(status2)
            result["tie_break_condition"] = str(cond2)
            if _opf_solved(status2, cond2):
                result["warnings"].append(
                    "Secondary OPF minimizes GEM operating cost with total shedding "
                    f"held within {tol:.3f} MW of the minimum. Shedding may move between buses."
                )
            else:
                n.generators_t.p = saved_p
                n.lines_t.p0 = saved_p0
                if saved_p1 is not None:
                    n.lines_t.p1 = saved_p1
                result["warnings"].append(
                    "Secondary cost OPF failed. Dispatch kept from the minimum-shedding solve."
                )
        result["dispatch_shed_mw"] = _shed_total_mw(n)
    except Exception as e:
        result["error"] = f"{type(e).__name__}: {e}"
        result["warnings"].append(result["error"])
        result["converged"] = False
    n.determine_network_topology()
    result["subnetwork_convergence"] = {
        str(idx): bool(result["converged"]) for idx in n.sub_networks.index
    }
    return result


def layer3_row(
    tx: str,
    unconstrained: dict[str, Any],
    constrained: dict[str, Any],
    n_con: pypsa.Network,
    cfg: dict[str, Any],
) -> dict[str, Any]:
    b = dual_boundary_metrics(n_con, cfg)
    flat = flatten_for_csv(b)
    return {
        "scenario": tx,
        "LS_sn0_unconstrained": unconstrained.get("LS_sn0"),
        "LS_sn0_constrained": constrained.get("LS_sn0"),
        "delta": (
            None
            if unconstrained.get("LS_sn0") is None or constrained.get("LS_sn0") is None
            else float(constrained["LS_sn0"]) - float(unconstrained["LS_sn0"])
        ),
        "mean_loading": b["backbone_sn0"]["line_loading_mean"],
        "n_overloads": b["backbone_sn0"]["n_lines_gt_100pct"],
        "analysis_boundary": "sn0",
        **flat,
    }
