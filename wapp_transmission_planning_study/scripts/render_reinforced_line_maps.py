#!/usr/bin/env python3
"""Re-render binding-relief topology and dual-panel maps with red reinforced strokes.

Reads existing line CSVs only; does not re-solve OPF.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

STUDY_ROOT = Path(__file__).resolve().parents[1]
if str(STUDY_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDY_ROOT))

from src.projects import load_projects, project_yaml_line_ids, upgrade_line_ids
from src.viz import (
    plot_dual_panel_upgrade_and_loading,
    plot_project_topology_panel,
)

REINFORCED_STROKE = "#c62828"
RELIEF_ROOT = STUDY_ROOT / "outputs" / "dcopf_binding_relief"
HYDRO_ROOT = STUDY_ROOT / "outputs" / "hydro_deduped_dcopf_2026-11-27"
PROJECTS_PATH = STUDY_ROOT / "data" / "wapp_binding_relief_projects.yaml"

RELIEF_ORDER = [
    "baseline",
    "ng_north_132",
    "ng_east_132",
    "ng_south_132",
    "ng_kebbi_132",
    "ci_90kv_333",
    "surveyed_binding",
    "all_binding_relief",
]
LOAD_KEYS = ("wapp_peak", "pypsa")


def _map_path(pkg: Path, load_key: str, tx: str, kind: str) -> Path:
    return pkg / "maps" / kind / f"{load_key}__{tx}__{kind}.png"


def _with_hydro_loading(geometry: pd.DataFrame, hot: pd.DataFrame) -> pd.DataFrame:
    out = geometry.copy()
    out["line_id"] = out["line_id"].astype(str)
    loading = hot.set_index(hot["line_id"].astype(str))["loading"]
    out["loading"] = out["line_id"].map(loading).astype(float).fillna(0.0)
    return out


def render_binding_relief(projects: dict) -> None:
    for load_key in LOAD_KEYS:
        pkg = RELIEF_ROOT / f"{load_key}_load"
        csv_dir = pkg / "csv"
        baseline_lines = pd.read_csv(csv_dir / f"{load_key}__baseline__lines.csv", dtype={"line_id": str})
        for tx in RELIEF_ORDER:
            lines = pd.read_csv(csv_dir / f"{load_key}__{tx}__lines.csv", dtype={"line_id": str})
            yaml_ids = project_yaml_line_ids(projects, tx)
            highlight = upgrade_line_ids(lines, baseline_lines, yaml_ids) if tx != "baseline" else []
            plot_project_topology_panel(
                lines,
                highlight,
                _map_path(pkg, load_key, tx, "topology_upgrade"),
                title="",
                subtitle="",
                basemap="none",
                highlight_color=REINFORCED_STROKE,
            )
            plot_dual_panel_upgrade_and_loading(
                lines,
                highlight,
                _map_path(pkg, load_key, tx, "dual_panel"),
                title="",
                footnote="",
                basemap="none",
                highlight_color=REINFORCED_STROKE,
            )
            print(f"{load_key}/{tx}: {len(highlight)} highlighted — {highlight}")


def render_hydro_all_nine_binding(projects: dict) -> None:
    hot = pd.read_csv(HYDRO_ROOT / "lines_above_85.csv", dtype={"line_id": str})
    hot_case = hot.loc[hot["case"] == "all_nine_binding"]
    geo_path = RELIEF_ROOT / "wapp_peak_load/csv/wapp_peak__all_binding_relief__lines.csv"
    baseline_path = RELIEF_ROOT / "wapp_peak_load/csv/wapp_peak__baseline__lines.csv"
    lines = _with_hydro_loading(pd.read_csv(geo_path, dtype={"line_id": str}), hot_case)
    baseline = pd.read_csv(baseline_path, dtype={"line_id": str})
    yaml_ids = project_yaml_line_ids(projects, "all_binding_relief")
    highlight = upgrade_line_ids(lines, baseline, yaml_ids)
    maps = HYDRO_ROOT / "maps"
    plot_project_topology_panel(
        lines,
        highlight,
        maps / "topology_upgrade" / "all_nine_binding__topology_upgrade.png",
        title="",
        subtitle="",
        basemap="none",
        highlight_color=REINFORCED_STROKE,
    )
    plot_dual_panel_upgrade_and_loading(
        lines,
        highlight,
        maps / "dual_panel" / "all_nine_binding__dual_panel.png",
        title="",
        footnote="",
        basemap="none",
        highlight_color=REINFORCED_STROKE,
    )
    print(f"hydro/all_nine_binding: {len(highlight)} highlighted — {highlight}")


def main() -> None:
    projects = load_projects(PROJECTS_PATH)
    render_binding_relief(projects)
    render_hydro_all_nine_binding(projects)


if __name__ == "__main__":
    main()