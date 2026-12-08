#!/usr/bin/env python3
"""December 2026 figure revision on the hydro-deduplicated DC OPF.

Does not rewrite outputs/hydro_deduped_dcopf_2026-11-27/.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import numpy as np
import pandas as pd

STUDY_ROOT = Path(__file__).resolve().parents[1]
if str(STUDY_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDY_ROOT))

def _load_hydro():
    path = STUDY_ROOT / "scripts" / "run_hydro_deduped_dcopf.py"
    spec = importlib.util.spec_from_file_location("run_hydro_deduped_dcopf", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


hydro = _load_hydro()

from src.accounting import load_mw, shedding_mw
from src.min_shed import run_min_shed_opf
from src.projects import project_yaml_line_ids, upgrade_line_ids
from src.study import default_logger, load_study_config, prepare_base
from src.viz import (
    OVERLOAD_ABOVE,
    REFERENCE_EXTENT,
    plot_publication_grid,
    plot_publication_map,
)

OUTPUT_DIR = STUDY_ROOT / "outputs" / "figure_revision_2026-12-01"

# Manuscript interventions. CLSG is already in the reference network and is not a scenario.
SCENARIOS = [
    {
        "case": "baseline",
        "tx": "baseline",
        "figure": "4",
        "short": "Baseline",
        "panel": "(a) Baseline",
    },
    {
        "case": "ci_ghana",
        "tx": "ci_ghana",
        "figure": "5",
        "short": "Côte d'Ivoire–Ghana",
        "panel": "(b) Côte d'Ivoire–Ghana",
    },
    {
        "case": "ghana_togo_benin",
        "tx": "ghana_togo_benin",
        "figure": "6",
        "short": "Ghana–Togo–Benin",
        "panel": "(c) Ghana–Togo–Benin",
    },
    {
        "case": "north_core",
        "tx": "nigeria_niger_benin_togo_burkina",
        "figure": "7",
        "short": "North Core",
        "panel": "(d) North Core",
    },
    {
        "case": "all_upgrades",
        "tx": "all_upgrades",
        "figure": "8",
        "short": "All upgrades",
        "panel": "(e) All upgrades",
    },
]
LOADS = ("wapp_peak", "pypsa")


def line_table(n) -> pd.DataFrame:
    frame = hydro.line_loading_frame(n)
    if frame.empty:
        return frame
    buses = n.buses.copy()
    buses.index = buses.index.astype(str)
    frame["bus0_lon"] = buses.reindex(frame["bus0"].astype(str))["x"].to_numpy(dtype=float)
    frame["bus0_lat"] = buses.reindex(frame["bus0"].astype(str))["y"].to_numpy(dtype=float)
    frame["bus1_lon"] = buses.reindex(frame["bus1"].astype(str))["x"].to_numpy(dtype=float)
    frame["bus1_lat"] = buses.reindex(frame["bus1"].astype(str))["y"].to_numpy(dtype=float)
    lengths = n.lines.length.copy()
    lengths.index = lengths.index.astype(str)
    frame["length_km"] = lengths.reindex(frame["line_id"].astype(str)).to_numpy(dtype=float)
    return frame


def loading_class(value: float) -> str:
    if not np.isfinite(value):
        return "unknown"
    if value > OVERLOAD_ABOVE:
        return "overloaded"
    if value > 0.85:
        return "congested"
    return "below"


def _binding_count(duals) -> int:
    if not isinstance(duals, pd.DataFrame) or duals.empty or "abs_shadow" not in duals.columns:
        return 0
    return int((duals["abs_shadow"].abs() > 1e-4).sum())


def hydro_storage_mw(n) -> float:
    if n.storage_units.empty:
        return 0.0
    hydro_units = n.storage_units[n.storage_units.carrier.astype(str).str.lower().isin(["hydro", "ror"])]
    return float(hydro_units.p_nom.sum())


def solve_cases(cfg, base_nc, projects, logger) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    summaries = []
    frames = []
    checks = {}
    for load_key in LOADS:
        for spec in SCENARIOS:
            case = spec["case"]
            logger.info("Solving %s / %s", load_key, case)
            built = hydro.prepare_network(
                base_nc,
                cfg,
                projects,
                load_key,
                spec["tx"],
                reinforce_binding_ties=False,
            )
            solved = built["solved"]
            if load_key == "wapp_peak" and case == "baseline":
                dedupe = built["manifest"]["generation"]["hydro_dedupe"]
                removed = pd.DataFrame(dedupe["removed"])
                checks["n_hydro_removed"] = int(len(removed))
                checks["hydro_removed_mw"] = float(removed["removed_mw"].sum()) if len(removed) else 0.0
                checks["hydro_storage_mw"] = hydro_storage_mw(solved)
                checks["kainji_generator_present"] = any(
                    "Kainji" in str(name) for name in solved.generators.index
                )
            meta = run_min_shed_opf(solved, cfg, s_max_pu=1.0, tie_break="gem_cost_total")
            if not meta.get("converged"):
                raise RuntimeError(f"{load_key}/{case} did not converge: {meta.get('error')}")
            lines = line_table(solved)
            lines.insert(0, "load_dataset", load_key)
            lines.insert(1, "case", case)
            frames.append(lines)
            finite = lines["loading"].dropna()
            summaries.append(
                {
                    "load_dataset": load_key,
                    "case": case,
                    "transmission": spec["tx"],
                    "figure": spec["figure"],
                    "whole_system_load_mw": load_mw(built["whole"]),
                    "solved_load_mw": load_mw(solved),
                    "load_outside_solve_mw": load_mw(built["whole"]) - load_mw(solved),
                    "unmet_mw": float(meta["primary_shed_mw"]),
                    "dispatch_unmet_mw": shedding_mw(solved),
                    "mean_line_loading": float(finite.mean()) if len(finite) else np.nan,
                    "max_line_loading": float(finite.max()) if len(finite) else np.nan,
                    "n_lines": int(len(lines)),
                    "n_lines_above_85pct": int((lines["loading"] > 0.85).sum()),
                    "n_lines_overloaded": int((lines["loading"] > OVERLOAD_ABOVE).sum()),
                    "n_binding_lines": _binding_count(meta.get("line_duals")),
                }
            )
            del built
    return pd.DataFrame(summaries), pd.concat(frames, ignore_index=True), checks


def congestion_tables(lines: pd.DataFrame, projects: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    summary_rows = []
    detail_rows = []
    for load_key, load_lines in lines.groupby("load_dataset"):
        baseline = load_lines[load_lines["case"] == "baseline"].set_index("line_id")
        base_unmet = None
        for spec in SCENARIOS:
            case = spec["case"]
            current = load_lines[load_lines["case"] == case].copy()
            current["line_id"] = current["line_id"].astype(str)
            yaml_ids = project_yaml_line_ids(projects, spec["tx"])
            highlight = (
                []
                if case == "baseline"
                else upgrade_line_ids(current, baseline.reset_index(), yaml_ids)
            )
            highlight_set = set(highlight)
            merged = current.merge(
                baseline[["loading", "country_a", "country_b"]].rename(
                    columns={"loading": "loading_baseline", "country_a": "country_a_base", "country_b": "country_b_base"}
                ),
                left_on="line_id",
                right_index=True,
                how="left",
            )
            alleviated = 0
            newly = 0
            countries = set()
            for row in merged.itertuples(index=False):
                base_load = float(row.loading_baseline) if np.isfinite(row.loading_baseline) else np.nan
                now = float(row.loading) if np.isfinite(row.loading) else np.nan
                base_class = loading_class(base_load)
                now_class = loading_class(now)
                change = "unchanged"
                if base_class in {"congested", "overloaded"} and now_class == "below":
                    change = "alleviated"
                    alleviated += 1
                elif base_class == "below" and now_class in {"congested", "overloaded"}:
                    change = "newly_congested"
                    newly += 1
                elif np.isnan(base_load) and now_class in {"congested", "overloaded"}:
                    change = "new_line_congested"
                    newly += 1
                reinforced = str(row.line_id) in highlight_set
                if change != "unchanged" or reinforced:
                    if change != "unchanged":
                        countries.add(str(row.country_a))
                        countries.add(str(row.country_b))
                    detail_rows.append(
                        {
                            "load_dataset": load_key,
                            "case": case,
                            "line_id": row.line_id,
                            "country_a": row.country_a,
                            "country_b": row.country_b,
                            "v_nom_kv": row.v_nom_kv,
                            "s_nom_mva": row.s_nom_mva,
                            "loading_baseline": base_load,
                            "loading_scenario": now,
                            "class_baseline": base_class,
                            "class_scenario": now_class,
                            "change": change,
                            "reinforced": reinforced,
                        }
                    )
            summary_rows.append(
                {
                    "load_dataset": load_key,
                    "case": case,
                    "n_bottlenecks_alleviated": alleviated,
                    "n_newly_congested": newly,
                    "n_reinforced_lines": len(highlight),
                    "reinforced_line_ids": ";".join(highlight),
                    "countries_with_congestion_change": ";".join(sorted(c for c in countries if c and c != "nan")),
                }
            )
    return pd.DataFrame(summary_rows), pd.DataFrame(detail_rows)


def shared_extent(lines: pd.DataFrame) -> tuple[float, float, float, float]:
    del lines
    return REFERENCE_EXTENT


def write_figures(lines: pd.DataFrame, projects: dict, extent) -> None:
    for load_key in LOADS:
        fig_dir = OUTPUT_DIR / "figures" / load_key
        panels = []
        load_lines = lines[lines["load_dataset"] == load_key]
        baseline = load_lines[load_lines["case"] == "baseline"]
        for spec in SCENARIOS:
            current = load_lines[load_lines["case"] == spec["case"]].copy()
            highlight = (
                []
                if spec["case"] == "baseline"
                else upgrade_line_ids(current, baseline, project_yaml_line_ids(projects, spec["tx"]))
            )
            stem = fig_dir / f"figure_{spec['figure']}_{spec['case']}"
            plot_publication_map(current, highlight, stem.with_suffix(".png"), extent=extent)
            panels.append({"lines": current, "highlight": highlight, "title": spec["panel"]})
        plot_publication_grid(
            panels,
            fig_dir / "figure_09_consolidated.png",
            extent=extent,
            ncols=5,
        )


def write_readme(summary: pd.DataFrame, congestion: pd.DataFrame, checks: dict) -> None:
    merged = summary.merge(congestion, on=["load_dataset", "case"])
    wapp_base = float(merged.loc[(merged.load_dataset == "wapp_peak") & (merged.case == "baseline"), "unmet_mw"].iloc[0])
    lines = [
        "# Figure revision, 1 December 2026",
        "",
        "New run. `outputs/hydro_deduped_dcopf_2026-11-27/` was not rewritten.",
        "",
        "The fleet is the hydro-deduplicated GEM plus reservoir fleet. "
        f"This run removed {checks['n_hydro_removed']} GEM hydro generators "
        f"({checks['hydro_removed_mw']:,.1f} MW). "
        f"Hydro storage on the solved network is {checks['hydro_storage_mw']:,.1f} MW. "
        f"A GEM Kainji generator is {'still present' if checks['kainji_generator_present'] else 'absent'}.",
        "",
        "Each scenario is an independent edit of the common baseline. "
        "`all_upgrades` applies the three projects together. CLSG is already in the baseline and is not a scenario.",
        "",
        "Stage 1 minimises load shedding with supply cost 0. Stage 2 holds that shedding total within 0.05 MW "
        "and dispatches with placeholder costs of 0 €/MWh for hydro, solar, and wind and 50 €/MWh for thermal plant. "
        "Line colours use the stage-2 flows. Shedding in the tables is the stage-1 total, on the solved boundary. "
        "Load outside that boundary is reported separately and is not counted as interconnected shedding.",
        "",
        f"A line is overloaded only when |flow| / rating exceeds {OVERLOAD_ABOVE:.3f}. "
        "Values between 1.000 and that threshold stay in the amber band.",
        "",
        "## Scenario comparison",
        "",
        "| Load | Case | Solved load (MW) | Outside OPF (MW) | Unmet (MW) | Avoided (MW) | Mean loading | Lines > 85% | Overloaded | Alleviated | Newly congested |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for load_key in LOADS:
        base = float(merged.loc[(merged.load_dataset == load_key) & (merged.case == "baseline"), "unmet_mw"].iloc[0])
        for spec in SCENARIOS:
            row = merged[(merged.load_dataset == load_key) & (merged.case == spec["case"])].iloc[0]
            avoided = base - float(row.unmet_mw)
            lines.append(
                "| {load} | {case} | {solved:,.1f} | {outside:,.1f} | {unmet:,.1f} | {avoided:,.1f} | {mean:.3f} | {n85} | {nover} | {allev} | {new} |".format(
                    load=load_key,
                    case=spec["case"],
                    solved=row.solved_load_mw,
                    outside=row.load_outside_solve_mw,
                    unmet=row.unmet_mw,
                    avoided=avoided,
                    mean=row.mean_line_loading,
                    n85=int(row.n_lines_above_85pct),
                    nover=int(row.n_lines_overloaded),
                    allev=int(row.n_bottlenecks_alleviated),
                    new=int(row.n_newly_congested),
                )
            )
    lines.extend(
        [
            "",
            f"Published hydro-deduped WAPP-peak baseline unmet demand was 1,121.1 MW. This run's baseline is {wapp_base:,.1f} MW.",
            "",
            "## Figure 9 panel count",
            "",
            "Tam asked for a 2 × 5 figure. The coded scenario set has five panels: "
            "baseline, Côte d'Ivoire–Ghana, Ghana–Togo–Benin, North Core, and all three together. "
            "The July 2026 draft draws CLSG as its own map (its Figure 8) and the combined case as its Figure 9. "
            "Those ten CLSG circuits are already in the reference network at 225 kV and 502.7 MVA. "
            "They were not doubled and were not removed. "
            "This package follows the 1 December numbering: Figure 8 is the combined case, and Figure 9 is the panel figure. "
            "Figure 9 places three panels on the top row and two centered on the bottom row. Empty panels were not added.",
            "",
            "## Basemap",
            "",
            "The frame is the reference regional window: Atlantic and Western Sahara to Cameroon, Gulf of Guinea through all of Mali and Niger into Algeria. "
            "The basemap is the Esri World Topographic Map. "
            "The WAPP outline is one thick line dissolved from the mainland members, including Mali and Niger. "
            "Cape Verde is absent from the continental extract. Mauritania, Algeria, Cameroon, and Gabon stay outside the outline. "
            "The scale bar is 0–1,000 km. Place names come from the basemap.",
            "",
            "Existing circuits are thin and coloured by utilization. Added or reinforced circuits are solid purple.",
            "",
            "Standalone figures have no caption and no title. Captions are in `CAPTIONS.md`.",
            "",
            "## Files",
            "",
            "- `figures/wapp_peak/` — Figures 4–9 for the 16 GW case, PNG, PDF, and SVG",
            "- `figures/pypsa/` — the same figures for the PyPSA demand sensitivity",
            "- `tables/scenario_comparison.csv`",
            "- `tables/congestion_change_summary.csv`",
            "- `tables/line_congestion_changes.csv`",
            "- `tables/line_utilization.csv`",
        ]
    )
    (OUTPUT_DIR / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_captions() -> None:
    text = """# Suggested manuscript captions

These captions are not drawn on the figures.

**Figure 4.** Interconnected WAPP network at the representative peak hour under the 16 GW synchronized-demand benchmark. Line colour is stage-2 DC OPF utilization after the minimum-shedding solve. Blue is at or below 85% of thermal rating, amber is above 85% and at or below 100%, and red is above 100%. No circuit is reinforced.

**Figure 5.** Côte d'Ivoire–Ghana reinforcement. The existing 225 kV Aboisso–Prestea circuit is uprated to 330 kV. The reinforced circuit is drawn in purple.

**Figure 6.** Ghana–Togo–Benin reinforcement. A second 330 kV circuit is added on the existing Tema–Momé Hagou–Sakété corridor. That circuit is drawn in purple.

**Figure 7.** North Core intervention. Existing 132 kV segments from Ouagadougou to Birnin Kebbi are uprated to 330 kV, and new 330 kV ties are added between Burkina Faso and Niger and between Niger and Benin. Those circuits are drawn in purple.

**Figure 8.** Côte d'Ivoire–Ghana, Ghana–Togo–Benin, and North Core applied together on the common baseline. CLSG remains at its baseline rating.

**Figure 9.** The same five operating cases at the 16 GW benchmark, on one geographic extent. The top row is (a) baseline, (b) Côte d'Ivoire–Ghana, and (c) Ghana–Togo–Benin. The bottom row is (d) North Core and (e) all upgrades.

**Figure S1.** Figures 4–9 repeated at the PyPSA-Earth snapshot demand, with the same hydro-deduplicated fleet and the same transmission edits. This is a demand sensitivity, not a 2030 build plan.
"""
    (OUTPUT_DIR / "CAPTIONS.md").write_text(text, encoding="utf-8")


def replot() -> None:
    from src.projects import load_projects

    lines = pd.read_csv(OUTPUT_DIR / "tables" / "line_utilization.csv")
    projects = load_projects(STUDY_ROOT / "data" / "wapp_projects.yaml")
    write_figures(lines, projects, shared_extent(lines))


def main() -> None:
    if "--figures-only" in sys.argv:
        replot()
        return
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "tables").mkdir(exist_ok=True)
    cfg = hydro.opf_cfg(load_study_config(STUDY_ROOT / "config.yaml"))
    logger = default_logger(cfg, "figure_revision_2026_12_01")
    base_nc, projects, _prov = prepare_base(cfg, logger)
    summary, lines, checks = solve_cases(cfg, base_nc, projects, logger)
    if checks["n_hydro_removed"] != 14 or abs(checks["hydro_removed_mw"] - 5786.0) > 0.1:
        raise RuntimeError(f"Hydro dedupe check failed: {checks}")
    if checks["kainji_generator_present"]:
        raise RuntimeError("GEM Kainji generator is still on the solved network")
    congestion, detail = congestion_tables(lines, projects)
    comparison = summary.merge(congestion, on=["load_dataset", "case"])
    base_unmet = comparison.loc[comparison["case"] == "baseline", ["load_dataset", "unmet_mw"]].rename(
        columns={"unmet_mw": "baseline_unmet_mw"}
    )
    comparison = comparison.merge(base_unmet, on="load_dataset")
    comparison["unmet_reduction_mw"] = comparison["baseline_unmet_mw"] - comparison["unmet_mw"]
    comparison.to_csv(OUTPUT_DIR / "tables" / "scenario_comparison.csv", index=False)
    congestion.to_csv(OUTPUT_DIR / "tables" / "congestion_change_summary.csv", index=False)
    detail.to_csv(OUTPUT_DIR / "tables" / "line_congestion_changes.csv", index=False)
    lines.to_csv(OUTPUT_DIR / "tables" / "line_utilization.csv", index=False)
    extent = shared_extent(lines)
    write_figures(lines, projects, extent)
    write_readme(summary, congestion, checks)
    write_captions()
    logger.info("Wrote %s", OUTPUT_DIR)
    print(comparison[["load_dataset", "case", "unmet_mw", "unmet_reduction_mw", "n_lines_above_85pct", "n_lines_overloaded"]].to_string(index=False))


if __name__ == "__main__":
    main()
