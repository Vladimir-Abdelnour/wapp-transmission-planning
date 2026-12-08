"""Apply declared transmission projects to a network.

Project types
-------------
- ``reconductor``: scale x/r by 1/factor and s_nom (MVA) by factor (parallel circuits).
- ``voltage_upgrade``: replace AC lines with a higher-voltage type, adding
  explicit transformers at each end when the existing bus voltage differs.
- ``add_tie_lines``: new corridors from conductor tables (length optional).
- ``bundle``: ordered list of the above steps (with HV-bus remapping for ties).
- ``composite``: apply other named projects in sequence.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

import numpy as np
import pandas as pd
import pypsa
import yaml



def _line_params_from_type(
    n: pypsa.Network,
    line_type: str,
    length_km: float,
    num_parallel: float,
    v_nom: float,
) -> tuple[float, float, float]:
    """Return (r, x, s_nom_mva) from standard line type."""
    if line_type not in n.line_types.index:
        raise KeyError(f"Unknown line type {line_type!r}")
    lt = n.line_types.loc[line_type]
    r = float(lt.r_per_length) * length_km / num_parallel
    x = float(lt.x_per_length) * length_km / num_parallel
    # s_nom = √3 · U · I · n_parallel  (MVA when U in kV, I in kA)
    s_nom = np.sqrt(3) * v_nom * float(lt.i_nom) * num_parallel
    return r, x, float(s_nom)


def load_projects(path) -> dict:
    with open(path) as f:
        return yaml.safe_load(f)["projects"]


def scenario_order(projects: dict) -> list[str]:
    """Canonical manuscript scenario order (baseline is separate)."""
    preferred = [
        "ci_ghana",
        "ghana_togo_benin",
        "nigeria_niger_benin_togo_burkina",
        "all_upgrades",
    ]
    return [k for k in preferred if k in projects and projects[k].get("status") != "stub"]


def _next_numeric_id(index) -> str:
    nums = []
    for x in index:
        try:
            nums.append(int(x))
        except (TypeError, ValueError):
            continue
    return str(max(nums) + 1) if nums else "0"


def apply_reconductor(
    n: pypsa.Network,
    line_ids: list[str],
    parallel_factor: float = 2.0,
) -> dict:
    diff = {
        "type": "reconductor",
        "modified_lines": [],
        "x_before": {},
        "x_after": {},
        "s_nom_before": {},
        "s_nom_after": {},
    }
    for lid in line_ids:
        if lid not in n.lines.index:
            raise KeyError(f"Line {lid} not in network")
        x0 = float(n.lines.at[lid, "x"])
        r0 = float(n.lines.at[lid, "r"])
        s0 = float(n.lines.at[lid, "s_nom"])
        n.lines.at[lid, "x"] = x0 / parallel_factor
        n.lines.at[lid, "r"] = r0 / parallel_factor
        n.lines.at[lid, "s_nom"] = s0 * parallel_factor
        if "num_parallel" in n.lines.columns:
            n.lines.at[lid, "num_parallel"] = (
                float(n.lines.at[lid, "num_parallel"]) * parallel_factor
            )
        diff["modified_lines"].append(lid)
        diff["x_before"][lid] = x0
        diff["x_after"][lid] = float(n.lines.at[lid, "x"])
        diff["s_nom_before"][lid] = s0
        diff["s_nom_after"][lid] = float(n.lines.at[lid, "s_nom"])
        if abs(diff["x_after"][lid] - x0) < 1e-12:
            raise AssertionError(f"Impedance unchanged for line {lid}")
    return diff


def apply_voltage_upgrade(
    n: pypsa.Network,
    line_ids: list[str],
    target_v_nom: float,
    line_type: str,
    transformer_x: float = 0.1,
    transformer_s_nom: float = 2000.0,
) -> dict:
    """Replace lines with a higher-voltage circuit and transformers at both ends."""
    if line_type not in n.line_types.index:
        raise KeyError(f"Unknown line type {line_type!r}")

    diff: dict[str, Any] = {
        "type": "voltage_upgrade",
        "replaced_lines": [],
        "new_lines": [],
        "new_buses": [],
        "new_transformers": [],
        "x_before": {},
        "x_after": {},
        "s_nom_before": {},
        "s_nom_after": {},
        "hv_bus_of": {},
    }
    hv_of: dict[str, str] = {}

    for lid in line_ids:
        old = n.lines.loc[lid]
        x_before = float(old.x)
        s_before = float(old.s_nom)
        length = float(old.length)
        num_par = float(old.num_parallel) if "num_parallel" in n.lines.columns else 1.0

        # Ensure HV buses at both ends
        for bus in (str(old.bus0), str(old.bus1)):
            if bus in hv_of:
                continue
            v_bus = float(n.buses.at[bus, "v_nom"])
            if abs(v_bus - target_v_nom) < 1e-6:
                hv_of[bus] = bus
                continue
            new_bus = _next_numeric_id(n.buses.index)
            row = n.buses.loc[bus].copy()
            n.buses.loc[new_bus] = row
            n.buses.at[new_bus, "v_nom"] = target_v_nom
            tx_name = f"transf_{bus}-{new_bus}"
            n.add(
                "Transformer",
                tx_name,
                bus0=bus,
                bus1=new_bus,
                x=transformer_x,
                s_nom=transformer_s_nom,
                type="",
            )
            hv_of[bus] = new_bus
            diff["new_buses"].append(new_bus)
            diff["new_transformers"].append(tx_name)

        b0 = hv_of[str(old.bus0)]
        b1 = hv_of[str(old.bus1)]
        r, x, s_nom = _line_params_from_type(n, line_type, length, num_par, target_v_nom)

        new_line = _next_numeric_id(n.lines.index)
        n.add(
            "Line",
            new_line,
            bus0=b0,
            bus1=b1,
            type=line_type,
            length=length,
            num_parallel=num_par,
            v_nom=target_v_nom,
            r=r,
            x=x,
            s_nom=s_nom,
            s_max_pu=1.0,
        )
        # Clear type-derived overwrite risk by keeping explicit params
        n.lines.at[new_line, "r"] = r
        n.lines.at[new_line, "x"] = x
        n.lines.at[new_line, "s_nom"] = s_nom

        n.remove("Line", lid)

        diff["replaced_lines"].append(lid)
        diff["new_lines"].append(new_line)
        diff["x_before"][lid] = x_before
        diff["x_after"][lid] = x
        diff["s_nom_before"][lid] = s_before
        diff["s_nom_after"][lid] = s_nom
        if abs(x - x_before) < 1e-12 and abs(s_nom - s_before) < 1e-6:
            raise AssertionError(f"Voltage upgrade electrically null for line {lid}")

    diff["hv_bus_of"] = hv_of
    return diff


def apply_add_tie_lines(
    n: pypsa.Network,
    ties: list[dict],
    hv_bus_of: dict[str, str] | None = None,
    transformer_x: float = 0.1,
    transformer_s_nom: float = 2000.0,
) -> dict:
    """
    Add new AC tie lines.

    Each tie dict:
      name, bus0, bus1  OR  bus0_of / bus1_of (original bus ids remapped via hv_bus_of)
      length_km (optional; else haversine × 1.25), line_type, v_nom, num_parallel
    If an endpoint bus is not at ``v_nom``, a colocated HV bus + transformer is added.
    """
    hv_bus_of = dict(hv_bus_of or {})
    diff: dict[str, Any] = {
        "type": "add_tie_lines",
        "new_lines": [],
        "new_buses": [],
        "new_transformers": [],
        "params": {},
        "hv_bus_of": hv_bus_of,
    }

    def _ensure_hv(bus: str, v_nom: float) -> str:
        bus = str(bus)
        if bus in hv_bus_of and abs(float(n.buses.at[hv_bus_of[bus], "v_nom"]) - v_nom) < 1e-6:
            return hv_bus_of[bus]
        if abs(float(n.buses.at[bus, "v_nom"]) - v_nom) < 1e-6:
            hv_bus_of[bus] = bus
            return bus
        new_bus = _next_numeric_id(n.buses.index)
        n.buses.loc[new_bus] = n.buses.loc[bus].copy()
        n.buses.at[new_bus, "v_nom"] = v_nom
        tx_name = f"transf_{bus}-{new_bus}"
        n.add(
            "Transformer",
            tx_name,
            bus0=bus,
            bus1=new_bus,
            x=transformer_x,
            s_nom=transformer_s_nom,
            type="",
        )
        hv_bus_of[bus] = new_bus
        diff["new_buses"].append(new_bus)
        diff["new_transformers"].append(tx_name)
        return new_bus

    for tie in ties:
        v_nom = float(tie["v_nom"])
        if "bus0_of" in tie:
            orig0 = str(tie["bus0_of"])
            raw0 = hv_bus_of.get(orig0, orig0)
        else:
            raw0 = str(tie["bus0"])
        if "bus1_of" in tie:
            orig1 = str(tie["bus1_of"])
            raw1 = hv_bus_of.get(orig1, orig1)
        else:
            raw1 = str(tie["bus1"])

        b0 = _ensure_hv(raw0, v_nom)
        b1 = _ensure_hv(raw1, v_nom)

        if "length_km" in tie:
            length = float(tie["length_km"])
        else:
            lat0, lon0 = float(n.buses.at[b0, "y"]), float(n.buses.at[b0, "x"])
            lat1, lon1 = float(n.buses.at[b1, "y"]), float(n.buses.at[b1, "x"])
            # Haversine × PyPSA-Earth length_factor 1.25
            r_earth = 6371.0
            p0, p1 = np.radians(lat0), np.radians(lat1)
            dp = np.radians(lat1 - lat0)
            dl = np.radians(lon1 - lon0)
            a = np.sin(dp / 2) ** 2 + np.cos(p0) * np.cos(p1) * np.sin(dl / 2) ** 2
            length = 2 * r_earth * np.arcsin(np.sqrt(a)) * 1.25

        name = str(tie["name"])
        if name in n.lines.index:
            raise AssertionError(f"Tie line {name} already exists")
        line_type = tie["line_type"]
        num_par = float(tie.get("num_parallel", 1.0))
        r, x, s_nom = _line_params_from_type(n, line_type, length, num_par, v_nom)
        n.add(
            "Line",
            name,
            bus0=b0,
            bus1=b1,
            type=line_type,
            length=length,
            num_parallel=num_par,
            v_nom=v_nom,
            r=r,
            x=x,
            s_nom=s_nom,
            s_max_pu=1.0,
        )
        n.lines.at[name, "r"] = r
        n.lines.at[name, "x"] = x
        n.lines.at[name, "s_nom"] = s_nom
        if x <= 0 or s_nom <= 0:
            raise AssertionError(f"Invalid tie parameters for {name}")

        diff["new_lines"].append(name)
        diff["params"][name] = {
            "bus0": b0,
            "bus1": b1,
            "length_km": length,
            "v_nom": v_nom,
            "line_type": line_type,
            "num_parallel": num_par,
            "x": x,
            "s_nom_mva": s_nom,
        }

    diff["hv_bus_of"] = hv_bus_of
    return diff


def apply_project(
    n: pypsa.Network,
    key: str,
    projects: dict | None = None,
) -> dict:
    """Apply one named project; returns topology diff (possibly nested for composite)."""
    if projects is None:
        raise ValueError("projects dict required (load via load_projects(path))")
    if key not in projects:
        raise KeyError(key)
    proj = projects[key]
    if proj.get("status") == "stub":
        raise RuntimeError(f"Project {key} is still stubbed")

    ptype = proj["type"]
    if ptype == "reconductor":
        return apply_reconductor(
            n, proj["lines"], proj.get("parallel_factor", 2.0)
        )

    if ptype == "voltage_upgrade":
        return apply_voltage_upgrade(
            n,
            proj["replace_lines"],
            float(proj["target_v_nom_kv"]),
            proj["line_type"],
            transformer_x=float(proj.get("transformer_x", 0.1)),
            transformer_s_nom=float(proj.get("transformer_s_nom", 2000.0)),
        )

    if ptype == "bundle":
        diffs = []
        hv_map: dict[str, str] = {}
        for step in proj["steps"]:
            st = step["type"]
            if st == "reconductor":
                diffs.append(
                    apply_reconductor(
                        n, step["lines"], step.get("parallel_factor", 2.0)
                    )
                )
            elif st == "voltage_upgrade":
                d = apply_voltage_upgrade(
                    n,
                    step["replace_lines"],
                    float(step["target_v_nom_kv"]),
                    step["line_type"],
                    transformer_x=float(step.get("transformer_x", 0.1)),
                    transformer_s_nom=float(step.get("transformer_s_nom", 2000.0)),
                )
                hv_map.update(d.get("hv_bus_of", {}))
                diffs.append(d)
            elif st == "add_tie_lines":
                diffs.append(
                    apply_add_tie_lines(n, step["ties"], hv_bus_of=hv_map)
                )
            else:
                raise NotImplementedError(st)
        return {"type": "bundle", "steps": diffs}

    if ptype == "composite":
        diffs = []
        for inc in proj["includes"]:
            diffs.append(
                {"project": inc, "diff": apply_project(n, inc, projects)}
            )
        return {"type": "composite", "includes": diffs}

    raise NotImplementedError(ptype)


def project_yaml_line_ids(projects: dict, tx: str) -> list[str]:
    """Line ids named in ``wapp_projects.yaml`` for one scenario.

    These are the pre-edit ids (``lines`` / ``replace_lines``). A voltage upgrade
    removes that id and adds a new line; maps should highlight the successor as well.
    """
    if tx == "baseline" or tx not in projects:
        return []
    spec = projects[tx]
    acc: list[str] = []
    kind = spec.get("type")
    if kind == "reconductor":
        acc.extend(str(x) for x in spec.get("lines") or [])
    elif kind == "voltage_upgrade":
        acc.extend(str(x) for x in spec.get("replace_lines") or [])
    elif kind == "bundle":
        for step in spec.get("steps") or []:
            acc.extend(str(x) for x in step.get("lines") or [])
            acc.extend(str(x) for x in step.get("replace_lines") or [])
    elif kind == "composite":
        for name in spec.get("includes") or []:
            acc.extend(project_yaml_line_ids(projects, name))
    return acc


def upgrade_line_ids(
    project_lines: pd.DataFrame,
    baseline_lines: pd.DataFrame,
    yaml_line_ids: list[str] | None = None,
) -> list[str]:
    """Line ids to draw as added or uprated on the project topology panel.

    Includes yaml ids that are still in the solved network (reconductoring), lines
    whose ``s_nom`` or ``v_nom`` changed, and lines present only after the project.
    Voltage upgrades such as CI–Ghana line 325 are in the last group: the yaml id
    is removed and the replacement corridor is a new id on the same endpoints.
    """
    project = project_lines.copy()
    baseline = baseline_lines.copy()
    project["line_id"] = project["line_id"].astype(str)
    baseline["line_id"] = baseline["line_id"].astype(str)
    project_ids = set(project["line_id"])
    baseline_ids = set(baseline["line_id"])
    highlights = set(yaml_line_ids or []) & project_ids

    merged = baseline.merge(project, on="line_id", suffixes=("_base", "_proj"))
    if not merged.empty:
        s_changed = (merged["s_nom_mva_proj"] - merged["s_nom_mva_base"]).abs() > 1.0
        v_changed = (merged["v_nom_kv_proj"] - merged["v_nom_kv_base"]).abs() > 0.5
        highlights.update(merged.loc[s_changed | v_changed, "line_id"].astype(str))

    highlights.update(project_ids - baseline_ids)

    def _sort_key(line_id: str) -> tuple:
        return (0, int(line_id)) if line_id.isdigit() else (1, line_id)

    return sorted(highlights, key=_sort_key)
