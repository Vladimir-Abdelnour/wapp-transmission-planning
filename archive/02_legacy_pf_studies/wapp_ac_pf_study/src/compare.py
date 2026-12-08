"""Comparative analysis across the 24-case matrix."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from .util import write_json


def build_summary_table(case_summaries: list[dict[str, Any]]) -> pd.DataFrame:
    return pd.DataFrame(case_summaries).set_index("case_id").sort_index()


def project_deltas(df: pd.DataFrame) -> pd.DataFrame:
    """
    For each (gen, load) pair, compare each transmission scenario to baseline
    and all_upgrades to individuals.
    """
    rows = []
    metrics = [
        "line_loading_mean",
        "line_loading_max",
        "pct_lines_gt_85pct",
        "pct_lines_gt_100pct",
        "v_mag_pu_min",
        "v_mag_pu_max",
        "n_buses_outside_voltage_limits",
        "total_p_losses_mw",
        "unmet_demand_mw",
        "n_islands",
        "convergence_status",
    ]
    for (gen, load), g in df.groupby(["generation_dataset", "load_dataset"]):
        base = g[g["transmission_scenario"] == "baseline"]
        if base.empty:
            continue
        b = base.iloc[0]
        for _, r in g.iterrows():
            if r["transmission_scenario"] == "baseline":
                continue
            row = {
                "generation_dataset": gen,
                "load_dataset": load,
                "transmission_scenario": r["transmission_scenario"],
                "vs": "baseline",
            }
            for m in metrics:
                if m == "convergence_status":
                    row[f"delta_{m}"] = None
                    row[f"{m}_baseline"] = b[m]
                    row[f"{m}_case"] = r[m]
                else:
                    try:
                        row[f"delta_{m}"] = float(r[m]) - float(b[m])
                    except Exception:
                        row[f"delta_{m}"] = None
            # qualitative flags
            row["reduces_congestion"] = (
                row.get("delta_pct_lines_gt_85pct") is not None
                and row["delta_pct_lines_gt_85pct"] < -1e-6
            )
            row["introduces_overloads"] = (
                row.get("delta_pct_lines_gt_100pct") is not None
                and row["delta_pct_lines_gt_100pct"] > 1e-6
            )
            row["improves_voltage"] = (
                row.get("delta_n_buses_outside_voltage_limits") is not None
                and row["delta_n_buses_outside_voltage_limits"] < 0
            )
            row["reduces_losses"] = (
                row.get("delta_total_p_losses_mw") is not None
                and row["delta_total_p_losses_mw"] < -1e-6
            )
            rows.append(row)
    return pd.DataFrame(rows)


def highlight_effects(deltas: pd.DataFrame) -> list[dict[str, Any]]:
    notes = []
    if deltas.empty:
        return notes
    for _, r in deltas.iterrows():
        bits = []
        if r.get("reduces_congestion"):
            bits.append("reduces congestion (>85%)")
        if r.get("introduces_overloads"):
            bits.append("increases overload (>100%) share")
        if r.get("improves_voltage"):
            bits.append("improves voltage-limit compliance")
        if r.get("reduces_losses"):
            bits.append("reduces active losses")
        if not bits:
            bits.append("no clear improvement on tracked metrics vs baseline")
        notes.append(
            {
                "generation_dataset": r["generation_dataset"],
                "load_dataset": r["load_dataset"],
                "transmission_scenario": r["transmission_scenario"],
                "effects": bits,
            }
        )
    return notes


def write_comparison_outputs(df: pd.DataFrame, tables_dir: Path) -> dict[str, Path]:
    tables_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    summary_path = tables_dir / "case_summary.csv"
    df.to_csv(summary_path)
    paths["case_summary"] = summary_path

    deltas = project_deltas(df)
    dpath = tables_dir / "project_deltas_vs_baseline.csv"
    deltas.to_csv(dpath, index=False)
    paths["deltas"] = dpath

    notes = highlight_effects(deltas)
    npath = tables_dir / "project_effect_highlights.json"
    write_json(npath, notes)
    paths["highlights"] = npath
    return paths
