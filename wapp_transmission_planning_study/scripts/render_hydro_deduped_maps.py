#!/usr/bin/env python3
"""Maps for the hydro-deduped DC OPF, on the high-resolution topo basemap.

Line geometry comes from the topology-corrected solves (the network is unchanged
by the hydro dedupe). Utilization comes from
``outputs/hydro_deduped_dcopf_2026-11-27/lines_above_85.csv``. Lines absent from
that file are at or below 85% of rating.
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
    plot_sn0_line_loading_map,
)

OUTPUT_DIR = STUDY_ROOT / "outputs" / "hydro_deduped_dcopf_2026-11-27"
PIDA = STUDY_ROOT / "outputs" / "dcopf_topology_corrected"
RELIEF = STUDY_ROOT / "outputs" / "dcopf_binding_relief"

# case, geometry csv, project yaml key (empty = no project lines), projects file
CASES = [
    ("baseline", PIDA / "wapp_peak_load/csv/wapp_peak__baseline__lines.csv", "", "pida"),
    ("unconstrained", PIDA / "wapp_peak_load/csv/wapp_peak__baseline__lines.csv", "", "pida"),
    ("ghana_togo_benin", PIDA / "wapp_peak_load/csv/wapp_peak__ghana_togo_benin__lines.csv", "ghana_togo_benin", "pida"),
    ("ci_ghana", PIDA / "wapp_peak_load/csv/wapp_peak__ci_ghana__lines.csv", "ci_ghana", "pida"),
    (
        "north_core",
        PIDA / "wapp_peak_load/csv/wapp_peak__nigeria_niger_benin_togo_burkina__lines.csv",
        "nigeria_niger_benin_togo_burkina",
        "pida",
    ),
    ("all_upgrades", PIDA / "wapp_peak_load/csv/wapp_peak__all_upgrades__lines.csv", "all_upgrades", "pida"),
    (
        "all_nine_binding",
        RELIEF / "wapp_peak_load/csv/wapp_peak__all_binding_relief__lines.csv",
        "all_binding_relief",
        "relief",
    ),
    ("pypsa_30gw", PIDA / "pypsa_load/csv/pypsa__baseline__lines.csv", "", "pida"),
]


def _with_hydro_loading(geometry: pd.DataFrame, hot: pd.DataFrame) -> pd.DataFrame:
    out = geometry.copy()
    out["line_id"] = out["line_id"].astype(str)
    loading = hot.set_index(hot["line_id"].astype(str))["loading"]
    out["loading"] = out["line_id"].map(loading).astype(float).fillna(0.0)
    return out


def main() -> None:
    hot = pd.read_csv(OUTPUT_DIR / "lines_above_85.csv", dtype={"line_id": str})
    projects = {
        "pida": load_projects(STUDY_ROOT / "data" / "wapp_projects.yaml"),
        "relief": load_projects(STUDY_ROOT / "data" / "wapp_binding_relief_projects.yaml"),
    }
    baseline = pd.read_csv(CASES[0][1], dtype={"line_id": str})
    maps = OUTPUT_DIR / "maps"
    for case, geo_path, tx, project_key in CASES:
        lines = _with_hydro_loading(pd.read_csv(geo_path, dtype={"line_id": str}), hot[hot["case"] == case])
        yaml_ids = project_yaml_line_ids(projects[project_key], tx) if tx else []
        highlight = upgrade_line_ids(lines, baseline, yaml_ids) if tx else []
        plot_sn0_line_loading_map(
            lines,
            maps / "line_loading" / f"{case}__line_loading.png",
            title=case,
            basemap="none",
        )
        plot_project_topology_panel(
            lines,
            highlight,
            maps / "topology_upgrade" / f"{case}__topology_upgrade.png",
            title=case,
            basemap="none",
        )
        plot_dual_panel_upgrade_and_loading(
            lines,
            highlight,
            maps / "dual_panel" / f"{case}__dual_panel.png",
            title=case,
            basemap="none",
        )
        print(f"{case}: {len(lines)} lines, {(lines['loading'] > 0.85).sum()} above 85%, {len(highlight)} highlighted")


if __name__ == "__main__":
    main()
