#!/usr/bin/env python3
"""Dual-load min-shed DC OPF case studies (WAPP peak ~16 GW and PyPSA), maps + CSVs."""

from __future__ import annotations

import argparse
import copy
import sys
import zipfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import numpy as np
import pandas as pd

STUDY_ROOT = Path(__file__).resolve().parents[1]
if str(STUDY_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDY_ROOT))

from src.accounting import gen_capacity_mw, load_mw, shedding_mw
from src.backbone import extract_backbone_network, sn0_bus_index
from src.config import resolve_path
from src.constants import PROJECT_LABELS, TX_ORDER
from src.min_shed import power_balance_residual_mw, run_min_shed_opf, shedding_by_bus
from src.projects import load_projects, project_yaml_line_ids, upgrade_line_ids
from src.scenarios import build_case
from src.study import default_logger, load_study_config, prepare_base
from src.topology_corrections import apply_topology_case
from src.viz import (
    MAP_FOOTNOTE,
    plot_dual_panel_upgrade_and_loading,
    plot_project_topology_panel,
    plot_sn0_line_loading_map,
)

PACKAGE_ROOT = STUDY_ROOT / "outputs" / "dcopf_topology_corrected"
DELIVERY_DIR = PACKAGE_ROOT / "delivery"
MAP_KIND_DIRS = {
    "dual_panel": "maps/dual_panel",
    "line_loading": "maps/line_loading",
    "topology_upgrade": "maps/topology_upgrade",
}
CITATION_DATE = "7 September 2026"
SNAPSHOT = "2013-03-16 18:00:00"

LOAD_KEYS = ["wapp_peak", "pypsa"]
LOAD_NAMES = {
    "wapp_peak": "WAPP synchronized peak (~16 GW)",
    "pypsa": "PyPSA-Earth / GEGIS 2030",
    "masterplan": "WAPP Master Plan 2018",
}
MAP_TITLE_LABELS = {
    "baseline": "Baseline (no project)",
    "ci_ghana": "CI–Ghana",
    "ghana_togo_benin": "Ghana–Togo–Benin",
    "nigeria_niger_benin_togo_burkina": "Niger–Benin–Togo–Burkina Faso",
    "all_upgrades": "All upgrades",
}
UTIL_COLUMNS = [
    "scenario_label",
    "intervention",
    "sn0_load_mw",
    "sn0_served_mw",
    "sn0_min_shed_mw",
    "shed_avoided_mw",
    "n_lines_at_thermal_cap",
    "loading_p50",
    "loading_p90",
    "mean_line_utilization",
    "mean_line_utilization_pct",
    "n_lines_congested_gt_85pct",
    "pct_lines_congested_gt_85pct",
    "max_line_loading",
    "n_lines_overloaded_gt_100pct",
    "load_total_mw",
    "n_sn0_lines",
    "balance_residual_mw",
    "n_local_bound_violations",
]
LINE_CSV_COLUMNS = [
    "line_id",
    "bus0",
    "bus1",
    "bus0_lat",
    "bus0_lon",
    "bus1_lat",
    "bus1_lon",
    "v_nom_kv",
    "length_km",
    "s_nom_mva",
    "p0_mw",
    "loading",
    "loading_pct",
    "congested",
    "overloaded",
    "country_a",
    "country_b",
    "scenario",
    "load_dataset",
]
META_COLUMNS = [
    "load_dataset",
    "load_total_mw",
    "sn0_load_mw",
    "scenario",
    "scenario_label",
    "intervention",
    "mean_line_utilization",
    "loading_p50",
    "loading_p90",
    "max_line_loading",
    "n_lines_at_thermal_cap",
    "n_lines_congested_gt_85pct",
    "pct_lines_congested_gt_85pct",
    "n_lines_overloaded_gt_100pct",
    "pct_lines_overloaded_gt_100pct",
    "sn0_min_shed_mw",
    "primary_shed_mw",
    "dispatch_shed_mw",
    "sn0_served_mw",
    "shed_avoided_mw",
    "sn0_unconstrained_shed_mw",
    "balance_residual_mw",
    "n_local_bound_violations",
    "opf_converged",
    "n_sn0_lines",
    "case_id",
]
DISPATCH_TIE_BREAK = "gem_cost_total"


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Dual-load SN0 min-shed DC OPF case studies")
    p.add_argument("--config", type=Path, default=STUDY_ROOT / "config.yaml")
    p.add_argument(
        "--load",
        choices=["wapp_peak", "pypsa", "masterplan", "both"],
        default="both",
        help="Which load case to run (default: wapp_peak and pypsa)",
    )
    p.add_argument(
        "--output-root",
        type=Path,
        default=PACKAGE_ROOT,
        help="Package root (does not overwrite Layer 3 outputs)",
    )
    p.add_argument(
        "--maps-only",
        action="store_true",
        help="Re-render PNG maps from existing line CSVs (skip OPF)",
    )
    p.add_argument(
        "--basemap",
        choices=["satellite", "none"],
        default="none",
        help="Background for line maps (default: West Africa reference image)",
    )
    p.add_argument(
        "--topology-case",
        choices=["as_built", "topology_corrected", "topology_spatial_qa"],
        default="as_built",
        help="Problem I topology. topology_corrected ties OSM false islands; Agadez stays isolated.",
    )
    p.add_argument(
        "--tx",
        nargs="*",
        default=None,
        help="Scenario keys to solve. Default: every scenario. A subset is merged into the existing package.",
    )
    return p.parse_args(argv)


def _opf_cfg(cfg: dict) -> dict:
    out = copy.deepcopy(cfg)
    hydro = dict(out.get("hydro_opf") or {"treatment": "dispatch_generators"})
    out["hydro"] = {**out.get("hydro", {}), **hydro}
    out["power_flow"] = dict(out["power_flow"])
    out["power_flow"]["method"] = "dc_opf"
    return out


def _package_dir(output_root: Path, load_key: str) -> Path:
    return Path(output_root) / f"{load_key}_load"


def _map_path(pkg: Path, load_key: str, tx: str, kind: str) -> Path:
    rel = MAP_KIND_DIRS[kind]
    return pkg / rel / f"{load_key}__{tx}__{kind}.png"


def export_line_table(n, load_key: str, tx: str) -> pd.DataFrame:
    snap = n.snapshots[0]
    p0 = n.lines_t.p0.loc[snap].reindex(n.lines.index).astype(float)
    s_nom = n.lines.s_nom.replace(0, np.nan).astype(float)
    loading = p0.abs() / s_nom
    bus0 = n.lines.bus0.astype(str)
    bus1 = n.lines.bus1.astype(str)
    buses = n.buses.copy()
    buses.index = buses.index.astype(str)
    df = pd.DataFrame(
        {
            "line_id": n.lines.index.astype(str),
            "bus0": bus0.to_numpy(),
            "bus1": bus1.to_numpy(),
            "bus0_lat": buses.reindex(bus0)["y"].to_numpy(dtype=float),
            "bus0_lon": buses.reindex(bus0)["x"].to_numpy(dtype=float),
            "bus1_lat": buses.reindex(bus1)["y"].to_numpy(dtype=float),
            "bus1_lon": buses.reindex(bus1)["x"].to_numpy(dtype=float),
            "v_nom_kv": n.lines["v_nom"].to_numpy(dtype=float),
            "length_km": n.lines["length"].to_numpy(dtype=float),
            "s_nom_mva": n.lines["s_nom"].to_numpy(dtype=float),
            "p0_mw": p0.to_numpy(dtype=float),
            "loading": loading.to_numpy(dtype=float),
        }
    )
    df["loading_pct"] = df["loading"] * 100.0
    df["congested"] = df["loading"] > 0.85
    df["overloaded"] = df["loading"] > 1.00
    df["country_a"] = buses.reindex(bus0)["country"].astype(str).to_numpy()
    df["country_b"] = buses.reindex(bus1)["country"].astype(str).to_numpy()
    df["scenario"] = tx
    df["load_dataset"] = load_key
    df = df[LINE_CSV_COLUMNS]
    return df.sort_values("loading", ascending=False, na_position="last").reset_index(drop=True)


def _load_definition(load_key: str) -> str:
    if load_key == "pypsa":
        return (
            "Demand-only sensitivity. Native PyPSA-Earth / GEGIS 2030 snapshot loads from `elec.nc`, "
            "with within-country shares from GDP + population weights. Generation stays the GEM fleet "
            "with no technology-specific availability or derating, so this is not a 2030 operating case. "
            "Shedding below is instantaneous MW at one snapshot, not annual unserved energy."
        )
    if load_key == "wapp_peak":
        return (
            "Primary paper case. Master Plan 2018 country peaks from `data/national_peak_mw.yaml`, "
            "then every bus load multiplied by 16.0/15.2 so the regional total is about 16 GW "
            "(WAPP synchronized peak). Within-country spatial shares are unchanged. "
            "See `docs/OUTPUTS_HISTORY.md` and archived "
            "`archive/03_transmission_study_outputs/2026-08_tam_review_problems_a_j/PROBLEM_D_LOAD_CASE_RESEARCH.md`."
        )
    return (
        "Audit-trail case (not the paper primary). WAPP Master Plan 2018 country peaks from "
        "`data/national_peak_mw.yaml`, using the same within-country bus shares as PyPSA-Earth. "
        "The paper primary is `wapp_peak` (~16 GW)."
    )


def _case_role(load_key: str) -> str:
    if load_key == "wapp_peak":
        return "primary paper case"
    if load_key == "pypsa":
        return "sensitivity"
    return "audit trail"


def write_readme(pkg: Path, load_key: str, meta: pd.DataFrame) -> Path:
    load_name = LOAD_NAMES[load_key]
    load_total = float(meta["load_total_mw"].iloc[0])
    sn0_load = float(meta["sn0_load_mw"].iloc[0])
    n_lines = int(meta.loc[meta["scenario"] == "baseline", "n_sn0_lines"].iloc[0])
    rows = [
        (
            f"| `maps/dual_panel/{load_key}__{tx}__dual_panel.png` | "
            f"`csv/{load_key}__{tx}__lines.csv` | {MAP_TITLE_LABELS[tx]} |"
        )
        for tx in TX_ORDER
    ]
    inventory = "\n".join(rows)
    text = f"""# {load_name} — dual-load DC OPF case study

**Role:** {_case_role(load_key)} (`{load_key}`). {_load_definition(load_key)}
Regional total at the peak snapshot is **{load_total:,.0f} MW** (whole-system, all sub-networks);
interconnected-network load is **{sn0_load:,.0f} MW**.

## OPF method

Constrained **minimum-shedding DC OPF** on the interconnected transmission subgraph
(PyPSA sub-network 0, ~{n_lines} lines with both endpoints in that sub-network).
Each shedding generator is capped by demand at its own bus after load scaling and
topology edits (`0 ≤ LS ≤ D`). The primary objective minimises the sum of that
shedding. A second solve then minimises GEM operating cost while holding total
shedding within 0.05 MW of that minimum, so line flows are comparable across
scenarios. Shedding may move between buses in the second solve. Duals reported
in the limiting-branch CSVs come from the first solve and are MW of shedding per
MW of thermal rating, not currency congestion prices.

Constraints: DC nodal balance, `0 ≤ p_g ≤ p_nom`, `|f_l| ≤ s_nom` with `s_max_pu = 1.0`.
Hydro is treated as `dispatch_generators`. Solver: HiGHS. Maps and line CSVs use the
**second-solve** dispatch (`loading = |p0| / s_nom`). Unconstrained OPF (`s_max_pu = 1e4`)
is a sanity check only. Zero lines above 100% in the constrained solve is the thermal
cap, not evidence that the network has spare operational capacity. The count of lines
above 85% is a loading screen. Identical shedding totals mean the project missed the
binding cut; they are not a ranking by mean utilization.

## What each scenario is

See `SCENARIO_DEFINITIONS.md` in the package root. The coastal scenario reinforces a
corridor already in the reference network. It is not a first-build case. CLSG
(lines 51, 47, 48, 50, 52, 59, 57, 53, 55 and 61) is already in the baseline at
its existing ratings and is not an intervention. `synthetic_tie_rating_sensitivity.csv`
varies ratings of repaired ties without fitting those ratings to the simulated flows.

## Generation

GEM plants assigned to the nearest in-country bus (`data/custom_powerplants.csv`, max 150 km).
No forced-outage rate, renewable profile, or hydro availability is applied in the
generation-mapping step. Network physics: `correct_num_parallel: true`.
Base network: `model_inputs_bundle/wapp_elec.nc`.

## File inventory

| Dual-panel map | Line CSV | Scenario |
|----------------|----------|----------|
{inventory}

Also in `maps/line_loading/` and `maps/topology_upgrade/` (single-panel audit variants).

Meta table: `{load_key}__dcopf_summary_meta.csv` (one row per scenario).
Publication table: `{load_key}__utilization_congestion_table.csv`.
The publication table leads with demand served and shedding avoided. Mean loading,
the median, and the 90th percentile are supporting context. Limiting-branch CSVs
list thermal-limit duals. Shedding-by-bus CSVs include local demand so each bus
can be checked against `LS ≤ D`.

## Snapshot and load

- Snapshot in `elec.nc`: `{SNAPSHOT}` (representative 2018 WAPP stress hour)
- Load dataset: `{load_key}` — {load_name}
- Regional total: {load_total:,.1f} MW

## Colour scale (maps)

- **Blue** ≤ 85% — below congestion threshold
- **Amber** 85–100% — congested
- **Red** > 100% — overloaded
- **Magenta** — added or uprated project line, layered above the utilization colors

Individual lines are coloured by utilization (`|p0| / s_nom`), not annotated with decimals.
The mean utilization in the title is that fraction averaged over the interconnected lines
(for example `0.312` is 31.2% of `s_nom`). Line width is scaled modestly by `s_nom`.

Maps show the WAPP transmission network on an Esri World Topo basemap.
{MAP_FOOTNOTE}

## Citation

WAPP transmission planning study, dual-load DC OPF case study, {CITATION_DATE}.
"""
    path = pkg / "README.md"
    path.write_text(text, encoding="utf-8")
    return path


def zip_package(pkg: Path, zip_path: Path) -> Path:
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(pkg.rglob("*")):
            if p.is_file():
                zf.write(p, p.relative_to(pkg))
    return zip_path


def build_tam_delivery_zip(output_root: Path) -> Path:
    """One email bundle: both paper loads, analysis, utilization tables, index README."""
    output_root = Path(output_root)
    delivery_dir = output_root / "delivery"
    delivery_dir.mkdir(parents=True, exist_ok=True)
    zip_path = delivery_dir / "WAPP_DCOPF_TAM_DELIVERY.zip"
    index = output_root / "README.md"
    if zip_path.exists():
        zip_path.unlink()
    include_roots = [
        output_root / "TAM_UTILIZATION_TABLES.md",
        output_root / "wapp_peak_load",
        output_root / "pypsa_load",
        output_root / "analysis",
    ]
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        if index.is_file():
            zf.write(index, "README.md")
        for root in include_roots:
            if not root.exists():
                continue
            if root.is_file():
                zf.write(root, root.name)
                continue
            for p in sorted(root.rglob("*")):
                if p.is_file():
                    arc = p.relative_to(output_root)
                    zf.write(p, arc)
    return zip_path


def _ensure_map_dirs(pkg: Path) -> None:
    for rel in MAP_KIND_DIRS.values():
        (pkg / rel).mkdir(parents=True, exist_ok=True)


def _map_title(load_key: str, row: pd.Series) -> str:
    if load_key == "wapp_peak":
        load_title = f"WAPP synchronized peak demand ({float(row['load_total_mw']) / 1000.0:.1f} GW)"
    elif load_key == "pypsa":
        load_title = f"PyPSA-Earth demand-only sensitivity ({float(row['load_total_mw']) / 1000.0:.1f} GW)"
    else:
        load_title = f"{LOAD_NAMES[load_key]} ({float(row['load_total_mw']):,.0f} MW)"
    served = float(row.get("sn0_served_mw", float("nan")))
    return (
        f"{row['scenario_label']} — WAPP transmission network\n"
        f"{load_title} · unserved {float(row['sn0_min_shed_mw']):,.0f} MW · "
        f"served {served:,.0f} MW · "
        f"mean loading {100.0 * float(row['mean_line_utilization']):.1f}% (supporting)"
    )


def _projects_dict(cfg: dict) -> dict:
    return load_projects(resolve_path(cfg, "projects_yaml"))


def utilization_frame(meta: pd.DataFrame) -> pd.DataFrame:
    out = meta.copy()
    out["scenario_label"] = out["scenario"].map(lambda tx: MAP_TITLE_LABELS.get(tx, tx))
    out["mean_line_utilization_pct"] = out["mean_line_utilization"].astype(float) * 100.0
    for col in UTIL_COLUMNS:
        if col not in out.columns:
            out[col] = np.nan
    order = {tx: i for i, tx in enumerate(TX_ORDER)}
    out["_ord"] = out["scenario"].map(order)
    return out.sort_values("_ord")[UTIL_COLUMNS]


def write_utilization_table(pkg: Path, load_key: str, meta: pd.DataFrame) -> Path:
    path = pkg / f"{load_key}__utilization_congestion_table.csv"
    utilization_frame(meta).to_csv(path, index=False)
    return path


def _one_decimal(value) -> str:
    if pd.isna(value):
        return ""
    text = f"{float(value):,.1f}"
    return "0.0" if text == "-0.0" else text


def write_tam_utilization_markdown(output_root: Path, metas: dict[str, pd.DataFrame]) -> Path:
    lines = [
        "# Case-study results",
        "",
        "Headline quantities are interconnected-network demand, demand served, and shedding",
        "avoided relative to the reference network. Shedding is instantaneous MW at the",
        "snapshot, not annual unserved energy. Mean loading is the unweighted average of",
        "`|p0| / s_nom` and is supporting context only. A line at 100% in this OPF is on",
        "its thermal cap. The count of lines above 85% is a loading screen, not a proof",
        "of binding congestion. Binding branches are those whose thermal-limit dual,",
        "from the minimum-shedding solve, is nonzero. That dual is MW of shedding per MW",
        "of rating.",
        "",
        "An unchanged shedding total means the project did not add capacity across a",
        "binding cut. It is not a ranking by the small differences in mean loading.",
        "",
        "The PyPSA column is a demand-only sensitivity on the same GEM fleet. It has no",
        "availability derating. Scenario definitions are in `SCENARIO_DEFINITIONS.md`.",
        "",
    ]
    headers = [
        "Scenario",
        "Intervention",
        "Served (MW)",
        "Shed (MW)",
        "Shed avoided (MW)",
        "Lines at cap",
        "Median loading",
        "P90 loading",
        "Mean loading",
    ]
    for load_key, meta in metas.items():
        frame = utilization_frame(meta)
        lines.append(f"## {LOAD_NAMES.get(load_key, load_key)} (`{load_key}`)")
        lines.append("")
        lines.append("| " + " | ".join(headers) + " |")
        lines.append("|" + "|".join(["---"] * len(headers)) + "|")
        for _, row in frame.iterrows():
            cells = [
                str(row["scenario_label"]),
                str(row.get("intervention", "")),
                _one_decimal(row["sn0_served_mw"]),
                _one_decimal(row["sn0_min_shed_mw"]),
                _one_decimal(row["shed_avoided_mw"]),
                "" if pd.isna(row["n_lines_at_thermal_cap"]) else str(int(row["n_lines_at_thermal_cap"])),
                f"{float(row['loading_p50']):.3f}" if pd.notna(row["loading_p50"]) else "",
                f"{float(row['loading_p90']):.3f}" if pd.notna(row["loading_p90"]) else "",
                f"{float(row['mean_line_utilization']):.3f}" if pd.notna(row["mean_line_utilization"]) else "",
            ]
            lines.append("| " + " | ".join(cells) + " |")
        lines.append("")
    path = Path(output_root) / "TAM_UTILIZATION_TABLES.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _saved_metas(output_root: Path, preferred: dict[str, pd.DataFrame] | None = None) -> dict[str, pd.DataFrame]:
    metas = dict(preferred or {})
    for load_key in ("wapp_peak", "pypsa"):
        if load_key in metas:
            continue
        path = _package_dir(output_root, load_key) / f"{load_key}__dcopf_summary_meta.csv"
        if path.exists():
            metas[load_key] = pd.read_csv(path)
    return metas


def render_scenario_maps(
    load_key: str,
    tx: str,
    lines: pd.DataFrame,
    meta_row: pd.Series,
    maps_dir: Path,
    baseline_lines: pd.DataFrame,
    projects: dict,
    *,
    basemap: str,
) -> list[str]:
    highlight = upgrade_line_ids(lines, baseline_lines, project_yaml_line_ids(projects, tx))
    title = _map_title(load_key, meta_row)
    pkg = maps_dir.parent if maps_dir.name == "maps" else maps_dir
    _ensure_map_dirs(pkg)
    plot_sn0_line_loading_map(
        lines,
        _map_path(pkg, load_key, tx, "line_loading"),
        title=title,
        subtitle=MAP_FOOTNOTE,
        basemap=basemap,
    )
    plot_project_topology_panel(
        lines,
        highlight,
        _map_path(pkg, load_key, tx, "topology_upgrade"),
        title=title,
        subtitle=MAP_FOOTNOTE,
        basemap=basemap,
    )
    plot_dual_panel_upgrade_and_loading(
        lines,
        highlight,
        _map_path(pkg, load_key, tx, "dual_panel"),
        title=title,
        footnote=MAP_FOOTNOTE,
        basemap=basemap,
    )
    return highlight


def rerender_maps(
    load_key: str,
    output_root: Path,
    logger,
    cfg: dict,
    *,
    basemap: str = "satellite",
) -> None:
    pkg = _package_dir(output_root, load_key)
    meta_path = pkg / f"{load_key}__dcopf_summary_meta.csv"
    if not meta_path.exists():
        raise FileNotFoundError(f"Missing meta table: {meta_path}")
    meta = pd.read_csv(meta_path)
    meta["scenario_label"] = meta["scenario"].map(lambda tx: MAP_TITLE_LABELS.get(tx, tx))
    meta.to_csv(meta_path, index=False)
    maps_dir = pkg / "maps"
    csv_dir = pkg / "csv"
    maps_dir.mkdir(parents=True, exist_ok=True)
    projects = _projects_dict(cfg)
    baseline_lines = pd.read_csv(csv_dir / f"{load_key}__baseline__lines.csv")
    for tx in TX_ORDER:
        row = meta.loc[meta["scenario"] == tx].iloc[0]
        lines = pd.read_csv(csv_dir / f"{load_key}__{tx}__lines.csv")
        highlight = render_scenario_maps(
            load_key,
            tx,
            lines,
            row,
            maps_dir,
            baseline_lines,
            projects,
            basemap=basemap,
        )
        logger.info(
            "Re-rendered maps %s/%s (%s basemap, %s highlighted lines)",
            load_key,
            tx,
            basemap,
            len(highlight),
        )
    meta = meta[meta["scenario"].isin(TX_ORDER)].copy()
    meta.to_csv(meta_path, index=False)
    write_utilization_table(pkg, load_key, meta)
    _drop_clsg_artifacts(pkg, load_key)
    write_readme(pkg, load_key, meta)
    zip_package(pkg, Path(output_root) / f"{load_key}_load.zip")
    logger.info("Updated zip for %s", load_key)


def _intervention_label(projects: dict, tx: str) -> str:
    if tx == "baseline":
        return "reference network"
    spec = projects.get(tx, {})
    kind = str(spec.get("represents", spec.get("type", "")))
    labels = {
        "voltage_upgrade": "voltage upgrade of an existing circuit",
        "second_circuit_reinforcement": "additional circuit on an existing corridor",
        "mixed": "mixed: upgrade plus new corridor",
    }
    return labels.get(kind, kind or tx)


def _write_load_concentration(n, path: Path) -> None:
    snap = n.snapshots[0]
    loads = n.loads.copy()
    loads["bus"] = loads["bus"].astype(str)
    loads["mw"] = n.loads_t.p_set.loc[snap].reindex(loads.index).fillna(0.0).to_numpy()
    buses = n.buses.copy()
    buses.index = buses.index.astype(str)
    by_bus = loads.groupby("bus", as_index=False)["mw"].sum()
    by_bus["country"] = buses.reindex(by_bus["bus"])["country"].astype(str).to_numpy()
    country_total = by_bus.groupby("country")["mw"].transform("sum")
    by_bus["share_of_country"] = np.where(country_total > 0, by_bus["mw"] / country_total, np.nan)
    by_bus["concentrated"] = by_bus["share_of_country"] >= 0.15
    by_bus.sort_values("mw", ascending=False).to_csv(path, index=False)


def write_scenario_definitions(output_root: Path, projects: dict) -> Path:
    rows = [
        {
            "scenario": "baseline",
            "intervention": _intervention_label(projects, "baseline"),
            "represents": "reference",
            "name": "Assets already in the reference network, including commissioned corridors present in OpenStreetMap.",
            "planning_question": "Reference for incremental reinforcement. Not a world without the PIDA projects.",
        }
    ]
    for tx in TX_ORDER:
        if tx == "baseline" or tx not in projects:
            continue
        spec = projects[tx]
        rows.append(
            {
                "scenario": tx,
                "intervention": _intervention_label(projects, tx),
                "represents": spec.get("represents", ""),
                "name": " ".join(str(spec.get("name", "")).split()),
                "planning_question": (
                    "Incremental value of the coded equipment on top of the reference network. "
                    "A second-circuit or mixed case is not the benefit of building the original project."
                ),
            }
        )
    frame = pd.DataFrame(rows)
    csv_path = Path(output_root) / "scenario_definitions.csv"
    frame.to_csv(csv_path, index=False)
    lines = [
        "# Scenario definitions",
        "",
        "Study year of the reference network is the OSM / PyPSA-Earth topology used in `wapp_elec.nc`,",
        "with the 2013-03-16 18:00 snapshot treated as a representative 2018 stress hour.",
        "Corridors that OpenStreetMap already contains are in the reference case.",
        "Results for second-circuit scenarios measure reinforcement, not first-time interconnection.",
        "CLSG is already in that reference network and is not doubled or removed.",
        "Ratings are not assigned from simulated flows.",
        "",
        "| Scenario | Intervention | What the code changes |",
        "|---|---|---|",
    ]
    for rec in rows:
        lines.append(f"| {rec['scenario']} | {rec['intervention']} | {rec['name']} |")
    lines.append("")
    path = Path(output_root) / "SCENARIO_DEFINITIONS.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def write_operating_case_note(output_root: Path) -> Path:
    text = """# Operating-case limits

`wapp_peak` scales Master Plan 2018 country peaks by 16.0/15.2 and keeps the inherited within-country bus shares. `pypsa` replaces that demand with the PyPSA-Earth / GEGIS snapshot and keeps the same GEM fleet. GEM units are not derated by technology, outage rate, hydro energy, or renewable availability. The PyPSA run is a demand-only sensitivity, not a 2030 operating plan.

Both runs are one hour. Shedding is reported in MW at that hour. It is not annual unserved energy.

`load_concentration.csv` in each package flags buses that carry at least 15% of their country's snapshot load. Those shares are inherited from the load builder. They are a check, not a corrected spatial forecast.

Synthetic ties added by the topology correction use representative impedances and thermal ratings. `synthetic_tie_rating_sensitivity.csv` repeats the baseline minimum-shedding solve at half and double those ratings. The ratings are not fitted to the flows.
"""
    path = Path(output_root) / "OPERATING_CASE.md"
    path.write_text(text, encoding="utf-8")
    return path


def _project_line_ids(projects: dict, tx: str) -> set[str]:
    return set(project_yaml_line_ids(projects, tx))


def _write_corridor_flows(csv_dir: Path, load_key: str, projects: dict, meta: pd.DataFrame) -> None:
    rows = []
    for tx in meta["scenario"].tolist():
        path = csv_dir / f"{load_key}__{tx}__lines.csv"
        if not path.exists():
            continue
        lines = pd.read_csv(path, dtype={"line_id": str})
        named = _project_line_ids(projects, tx)
        baseline_path = csv_dir / f"{load_key}__baseline__lines.csv"
        if baseline_path.exists() and tx != "baseline":
            base_ids = set(pd.read_csv(baseline_path, dtype={"line_id": str})["line_id"])
            new_ids = set(lines["line_id"]) - base_ids
        else:
            new_ids = set()
        chosen = lines[lines["line_id"].isin(named | new_ids)].copy()
        chosen["scenario"] = tx
        chosen["named_in_project"] = chosen["line_id"].isin(named)
        chosen["added_by_scenario"] = chosen["line_id"].isin(new_ids)
        rows.append(chosen)
    if not rows:
        return
    detail = pd.concat(rows, ignore_index=True)
    detail.to_csv(csv_dir / f"{load_key}__corridor_flows.csv", index=False)
    summary = (
        detail.groupby("scenario", as_index=False)
        .agg(
            n_corridor_lines=("line_id", "size"),
            corridor_abs_flow_mw=("p0_mw", lambda s: float(np.abs(s).sum())),
            corridor_max_loading=("loading", "max"),
        )
    )
    summary.to_csv(csv_dir / f"{load_key}__corridor_summary.csv", index=False)


def _drop_clsg_artifacts(pkg: Path, load_key: str) -> None:
    """CLSG stays in the baseline. Drop its scenario files and the removal test."""
    for path in pkg.rglob(f"{load_key}__clsg__*"):
        if path.is_file():
            path.unlink()
    rating = pkg / "csv" / f"{load_key}__rating_and_counterfactual.csv"
    if not rating.exists():
        return
    frame = pd.read_csv(rating)
    if "case" not in frame.columns:
        return
    kept = frame.loc[frame["case"] != "clsg_circuits_removed"]
    if len(kept) != len(frame):
        kept.to_csv(rating, index=False)


def _write_rating_sensitivities(n_base, duals, cfg, projects, csv_dir: Path, load_key: str, logger) -> None:
    """Rating ranges for synthetic ties, plus one controlled +10 MW test on the strongest dual."""
    records = []
    reference = run_min_shed_opf(n_base.copy(), cfg, s_max_pu=1.0, tie_break="none")
    ref_shed = float(reference.get("primary_shed_mw", float("nan"))) if reference.get("converged") else float("nan")
    records.append(
        {
            "load_dataset": load_key,
            "case": "baseline_min_shed",
            "shed_mw": ref_shed,
            "delta_shed_mw": 0.0,
            "note": "Primary minimum-shedding objective with local demand caps. Ratings unchanged.",
        }
    )
    tie_ids = [idx for idx in n_base.lines.index.astype(str) if str(idx).startswith("tie_sn")]
    for factor in (0.5, 2.0):
        trial = n_base.copy()
        present = [idx for idx in trial.lines.index if str(idx) in set(tie_ids)]
        if not present:
            continue
        trial.lines.loc[present, "s_nom"] = trial.lines.loc[present, "s_nom"].astype(float) * factor
        solved = run_min_shed_opf(trial, cfg, s_max_pu=1.0, tie_break="none")
        shed = float(solved.get("primary_shed_mw", float("nan"))) if solved.get("converged") else float("nan")
        records.append(
            {
                "load_dataset": load_key,
                "case": f"synthetic_ties_s_nom_x{factor}",
                "shed_mw": shed,
                "delta_shed_mw": shed - ref_shed,
                "note": (
                    f"All {len(present)} synthetic tie ratings scaled by {factor}. "
                    "Impedance unchanged. Ratings were not taken from simulated flows."
                ),
            }
        )
    if isinstance(duals, pd.DataFrame) and not duals.empty and "marginal_shed_reduction_mw_per_mw" in duals.columns:
        ranked = duals.sort_values("abs_shadow", ascending=False)
        top = ranked.iloc[0]
        branch = str(top["line"])
        if branch in n_base.lines.index:
            trial = n_base.copy()
            trial.lines.at[branch, "s_nom"] = float(trial.lines.at[branch, "s_nom"]) + 10.0
            solved = run_min_shed_opf(trial, cfg, s_max_pu=1.0, tie_break="none")
            shed = float(solved.get("primary_shed_mw", float("nan"))) if solved.get("converged") else float("nan")
            records.append(
                {
                    "load_dataset": load_key,
                    "case": f"plus_10_mw_{branch}",
                    "shed_mw": shed,
                    "delta_shed_mw": shed - ref_shed,
                    "note": (
                        f"Controlled +10 MW rating on {branch}. "
                        f"Stage-1 marginal shedding reduction was {float(top['marginal_shed_reduction_mw_per_mw']):.4f} MW per MW."
                    ),
                }
            )
    out = pd.DataFrame(records)
    out.to_csv(csv_dir / f"{load_key}__rating_and_counterfactual.csv", index=False)
    logger.info("%s rating and counterfactual cases:\n%s", load_key, out.to_string(index=False))


def run_load_case(
    cfg: dict,
    load_key: str,
    output_root: Path,
    logger,
    *,
    basemap: str = "satellite",
    topology_case: str = "as_built",
    scenarios: list[str] | None = None,
) -> pd.DataFrame:
    pkg = _package_dir(output_root, load_key)
    maps_dir = pkg / "maps"
    csv_dir = pkg / "csv"
    maps_dir.mkdir(parents=True, exist_ok=True)
    csv_dir.mkdir(parents=True, exist_ok=True)

    base_nc, projects, _ = prepare_base(cfg, logger)
    s_unc = float(cfg["power_flow"].get("opf_unconstrained_s_max_pu", 1e4))
    s_con = float(cfg["power_flow"].get("opf_s_max_pu", 1.0))
    tie = DISPATCH_TIE_BREAK
    order = list(scenarios or TX_ORDER)
    partial = scenarios is not None and set(order) != set(TX_ORDER)
    meta_path = pkg / f"{load_key}__dcopf_summary_meta.csv"
    rows = []
    baseline_lines: pd.DataFrame | None = None
    if "baseline" not in order:
        baseline_csv = csv_dir / f"{load_key}__baseline__lines.csv"
        if not baseline_csv.exists():
            raise RuntimeError(f"baseline line table missing for a partial run: {baseline_csv}")
        baseline_lines = pd.read_csv(baseline_csv)
    baseline_network = None
    baseline_duals = pd.DataFrame()

    for tx in order:
        n_ws, manifest = build_case(base_nc, cfg, "gem", load_key, tx, projects)
        if topology_case != "as_built":
            n_ws = apply_topology_case(n_ws, topology_case)
            n_ws.determine_network_topology()
        load_total = load_mw(n_ws)
        sn0_idx = sn0_bus_index(n_ws)
        sn0_load = load_mw(n_ws, sn0_idx)
        n_sn0, bb_meta = extract_backbone_network(n_ws)

        n_u = n_sn0.copy()
        meta_u = run_min_shed_opf(n_u, cfg, s_max_pu=s_unc, tie_break="none")
        ls_u = shedding_mw(n_u) if meta_u.get("converged") else float("nan")

        if tx == "baseline":
            baseline_network = n_sn0.copy()

        n_c = n_sn0.copy()
        meta_c = run_min_shed_opf(n_c, cfg, s_max_pu=s_con, tie_break=tie)
        converged = bool(meta_c.get("converged"))
        ls_c = shedding_mw(n_c) if converged else float("nan")
        primary = (
            float(meta_c["primary_shed_mw"])
            if converged and meta_c.get("primary_shed_mw") is not None
            else ls_c
        )
        buses = shedding_by_bus(n_c) if converged else pd.DataFrame()
        if converged:
            buses.to_csv(csv_dir / f"{load_key}__{tx}__shedding_by_bus.csv", index=False)
        n_viol = (
            int((~buses["within_local_bound"]).sum())
            if len(buses) and "within_local_bound" in buses.columns
            else 0
        )
        residual = power_balance_residual_mw(n_c) if converged else float("nan")
        duals = meta_c.get("line_duals")
        if isinstance(duals, pd.DataFrame) and not duals.empty:
            duals.to_csv(csv_dir / f"{load_key}__{tx}__limiting_branches.csv", index=False)
            if tx == "baseline":
                baseline_duals = duals

        lines = export_line_table(n_c, load_key, tx)
        n_lines = int(len(lines))
        mean_load = float(lines["loading"].mean()) if n_lines else float("nan")
        max_load = float(lines["loading"].max()) if n_lines else float("nan")
        p50 = float(lines["loading"].median()) if n_lines else float("nan")
        p90 = float(lines["loading"].quantile(0.90)) if n_lines else float("nan")
        n_cap = int((lines["loading"] >= 0.999).sum()) if n_lines else 0
        n85 = int(lines["congested"].sum()) if n_lines else 0
        n100 = int(lines["overloaded"].sum()) if n_lines else 0
        pct85 = 100.0 * n85 / n_lines if n_lines else float("nan")
        pct100 = 100.0 * n100 / n_lines if n_lines else float("nan")
        scenario_label = MAP_TITLE_LABELS.get(tx, PROJECT_LABELS.get(tx, tx))
        case_id = f"{manifest['case_id']}__constrained"

        lines.to_csv(csv_dir / f"{load_key}__{tx}__lines.csv", index=False)
        if tx == "baseline":
            baseline_lines = lines
            if converged:
                buses.to_csv(csv_dir / f"{load_key}__baseline__shedding_by_bus.csv", index=False)
                pd.DataFrame(
                    [
                        {
                            "sn0_load_mw": sn0_load,
                            "sn0_gen_capacity_mw": gen_capacity_mw(n_c),
                            "sn0_min_shed_mw": primary if np.isfinite(primary) else ls_c,
                            "dispatch_shed_mw": ls_c,
                            "sn0_served_mw": sn0_load - primary if np.isfinite(primary) else float("nan"),
                            "sn0_unconstrained_shed_mw": ls_u,
                            "balance_residual_mw": residual,
                            "n_local_bound_violations": n_viol,
                            "primary_shed_mw": primary,
                        }
                    ]
                ).to_csv(csv_dir / f"{load_key}__baseline__energy_balance.csv", index=False)
                _write_load_concentration(n_ws, csv_dir / f"{load_key}__load_concentration.csv")
        if baseline_lines is None:
            raise RuntimeError("baseline line table missing before scenario maps")
        row_metrics = {
            "load_total_mw": load_total,
            "scenario_label": scenario_label,
            "sn0_min_shed_mw": primary if np.isfinite(primary) else ls_c,
            "sn0_served_mw": sn0_load - primary if np.isfinite(primary) else float("nan"),
            "mean_line_utilization": mean_load,
            "n_lines_congested_gt_85pct": n85,
            "n_lines_overloaded_gt_100pct": n100,
        }
        highlight = render_scenario_maps(
            load_key,
            tx,
            lines,
            pd.Series(row_metrics),
            maps_dir,
            baseline_lines,
            projects,
            basemap=basemap,
        )
        if tx == "ci_ghana":
            logger.info("%s CI–Ghana highlighted line ids: %s", load_key, highlight)

        rows.append(
            {
                "load_dataset": load_key,
                "load_total_mw": load_total,
                "sn0_load_mw": sn0_load,
                "scenario": tx,
                "scenario_label": scenario_label,
                "intervention": _intervention_label(projects, tx),
                "mean_line_utilization": mean_load,
                "loading_p50": p50,
                "loading_p90": p90,
                "max_line_loading": max_load,
                "n_lines_at_thermal_cap": n_cap,
                "n_lines_congested_gt_85pct": n85,
                "pct_lines_congested_gt_85pct": pct85,
                "n_lines_overloaded_gt_100pct": n100,
                "pct_lines_overloaded_gt_100pct": pct100,
                "sn0_min_shed_mw": primary if np.isfinite(primary) else ls_c,
                "primary_shed_mw": primary,
                "dispatch_shed_mw": ls_c,
                "sn0_served_mw": sn0_load - primary if np.isfinite(primary) else float("nan"),
                "shed_avoided_mw": 0.0,
                "sn0_unconstrained_shed_mw": ls_u,
                "balance_residual_mw": residual,
                "n_local_bound_violations": n_viol,
                "opf_converged": converged,
                "n_sn0_lines": n_lines,
                "case_id": case_id,
            }
        )
        logger.info(
            "%s/%s LS_unc=%.2f LS_con=%.2f mean=%.3f >85=%s >100=%s n_lines=%s",
            load_key,
            tx,
            ls_u,
            ls_c,
            mean_load,
            n85,
            n100,
            n_lines,
        )
        del n_ws, n_sn0, n_u, n_c, bb_meta

    meta = pd.DataFrame(rows)
    if partial and meta_path.exists():
        existing = pd.read_csv(meta_path)
        solved = set(meta["scenario"].astype(str))
        keep = existing[
            existing["scenario"].astype(str).isin(TX_ORDER) & ~existing["scenario"].astype(str).isin(solved)
        ]
        meta = pd.concat([keep, meta], ignore_index=True)
    if (meta["scenario"] == "baseline").any():
        base_shed = float(meta.loc[meta["scenario"] == "baseline", "sn0_min_shed_mw"].iloc[0])
        meta["shed_avoided_mw"] = base_shed - meta["sn0_min_shed_mw"].astype(float)
    meta["_ord"] = meta["scenario"].map({tx: i for i, tx in enumerate(TX_ORDER)})
    meta = meta.sort_values("_ord").drop(columns="_ord")
    meta = meta[META_COLUMNS]
    meta.to_csv(meta_path, index=False)
    write_utilization_table(pkg, load_key, meta)
    _write_corridor_flows(csv_dir, load_key, projects, meta)
    if baseline_network is not None:
        _write_rating_sensitivities(
            baseline_network,
            baseline_duals,
            cfg,
            projects,
            csv_dir,
            load_key,
            logger,
        )
    _drop_clsg_artifacts(pkg, load_key)
    write_readme(pkg, load_key, meta)
    zip_package(pkg, Path(output_root) / f"{load_key}_load.zip")
    logger.info("Wrote package %s", pkg)
    return meta


def _approx(value: float, target: float, rel: float) -> bool:
    return np.isfinite(value) and abs(value - target) <= rel * target


def validate(metas: dict[str, pd.DataFrame], output_root: Path) -> list[str]:
    issues: list[str] = []
    if "wapp_peak" in metas:
        total = float(metas["wapp_peak"]["load_total_mw"].iloc[0])
        if not _approx(total, 16000.0, 0.01):
            issues.append(f"wapp_peak total load {total:.1f} MW not within 1% of 16,000 MW")
    if "pypsa" in metas:
        total = float(metas["pypsa"]["load_total_mw"].iloc[0])
        if not _approx(total, 29800.0, 0.01):
            issues.append(f"pypsa total load {total:.1f} MW not within 1% of 29,800 MW")
    if "masterplan" in metas:
        total = float(metas["masterplan"]["load_total_mw"].iloc[0])
        if not _approx(total, 15200.0, 0.01):
            issues.append(f"CS-B total load {total:.1f} MW not within 1% of 15,200 MW")
        base = metas["masterplan"].loc[metas["masterplan"]["scenario"] == "baseline"].iloc[0]
        mean = float(base["mean_line_utilization"])
        if not (0.26 <= mean <= 0.36):
            issues.append(f"CS-B baseline mean loading {mean:.3f} not within 0.31 ± 0.05")
        n_base = int(base["n_lines_overloaded_gt_100pct"])
        for key in ("nigeria_niger_benin_togo_burkina", "all_upgrades"):
            n_up = int(
                metas["masterplan"].loc[metas["masterplan"]["scenario"] == key, "n_lines_overloaded_gt_100pct"].iloc[0]
            )
            if n_up > n_base:
                issues.append(f"CS-B {key} overload count {n_up} > baseline {n_base}")
    n_expected = len(TX_ORDER)
    for load_key, meta in metas.items():
        if len(meta) != n_expected:
            issues.append(f"{load_key} meta has {len(meta)} rows, expected {n_expected}")
        unc = meta["sn0_unconstrained_shed_mw"].astype(float)
        if (unc.abs() > 1.0).any():
            issues.append(f"{load_key} unconstrained SN0 LS not ≈ 0 MW: {unc.tolist()}")
        if not meta["opf_converged"].all():
            issues.append(f"{load_key} OPF failed for {meta.loc[~meta['opf_converged'], 'scenario'].tolist()}")
        n_lines = meta["n_sn0_lines"].astype(int)
        if ((n_lines < 500) | (n_lines > 620)).any():
            issues.append(f"{load_key} SN0 line counts off ~531–562: {n_lines.tolist()}")
        if "n_local_bound_violations" in meta.columns and int(meta["n_local_bound_violations"].sum()) > 0:
            issues.append(f"{load_key} has load-shedding above local demand")
        if "balance_residual_mw" in meta.columns:
            residual = meta["balance_residual_mw"].astype(float).abs()
            if (residual > 1.0).any():
                issues.append(f"{load_key} DC power-balance residual exceeds 1 MW: {residual.tolist()}")
        pkg = _package_dir(output_root, load_key)
        for kind in MAP_KIND_DIRS:
            sub = pkg / MAP_KIND_DIRS[kind]
            n_maps = len(list(sub.glob(f"{load_key}__*__{kind}.png")))
            if n_maps != n_expected:
                issues.append(
                    f"{load_key} has {n_maps} {kind} maps in {sub.relative_to(pkg)}, expected {n_expected}"
                )
        n_line_csv = len(list((pkg / "csv").glob(f"{load_key}__*__lines.csv")))
        if n_line_csv != n_expected:
            issues.append(f"{load_key} has {n_line_csv} line CSVs, expected {n_expected}")
        if not (pkg / "README.md").exists():
            issues.append(f"{load_key} package missing README.md")
        if not (pkg / f"{load_key}__dcopf_summary_meta.csv").exists():
            issues.append(f"{load_key} package missing meta CSV")
        if not (pkg / f"{load_key}__utilization_congestion_table.csv").exists():
            issues.append(f"{load_key} package missing utilization table")
        if not (output_root / f"{load_key}_load.zip").exists():
            issues.append(f"{load_key} zip missing")
        missing_cols = [c for c in META_COLUMNS if c not in meta.columns]
        if missing_cols:
            issues.append(f"{load_key} meta missing columns: {missing_cols}")
    return issues


def main(argv=None) -> int:
    args = parse_args(argv)
    cfg = _opf_cfg(load_study_config(args.config))
    logger = default_logger(cfg, "dcopf_dual_load_case_study")
    output_root = Path(args.output_root)
    output_root.mkdir(parents=True, exist_ok=True)
    loads = LOAD_KEYS if args.load == "both" else [args.load]

    if args.maps_only:
        for load_key in loads:
            logger.info("=== Re-render maps load=%s ===", load_key)
            rerender_maps(load_key, output_root, logger, cfg, basemap=args.basemap)
        write_tam_utilization_markdown(output_root, _saved_metas(output_root))
        delivery = build_tam_delivery_zip(output_root)
        logger.info("Wrote delivery bundle %s", delivery)
        return 0

    metas: dict[str, pd.DataFrame] = {}
    for load_key in loads:
        logger.info("=== Case study load=%s ===", load_key)
        metas[load_key] = run_load_case(
            cfg,
            load_key,
            output_root,
            logger,
            basemap=args.basemap,
            topology_case=args.topology_case,
            scenarios=args.tx,
        )

    projects = _projects_dict(cfg)
    write_scenario_definitions(output_root, projects)
    write_operating_case_note(output_root)

    write_tam_utilization_markdown(output_root, _saved_metas(output_root, metas))
    if args.tx:
        logger.info("Partial scenario list %s; skipped full-package validation", args.tx)
        delivery = build_tam_delivery_zip(output_root)
        logger.info("Wrote delivery bundle %s", delivery)
        return 0
    issues = validate(metas, output_root)
    if issues:
        for msg in issues:
            logger.error("VALIDATION FAIL: %s", msg)
        return 1
    delivery = build_tam_delivery_zip(output_root)
    logger.info("Wrote delivery bundle %s", delivery)
    logger.info("All §6.3 validation checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
