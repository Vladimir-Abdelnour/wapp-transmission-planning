#!/usr/bin/env python3
"""Layer 2: fixed-injection DC PF on GEM + Master Plan × 6 transmission scenarios."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

STUDY_ROOT = Path(__file__).resolve().parents[1]
if str(STUDY_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDY_ROOT))

from src.accounting import dual_boundary_metrics, flatten_for_csv
from src.constants import ARCHIVE_PRIMARY, PROJECT_LABELS
from src.output_layout import LEGACY_DC_PF_STUDY
from src.extract import extract_case_results
from src.powerflow import run_dc_power_flow
from src.scenarios import build_case, save_case_artifacts
from src.study import default_logger, layer_cfg, load_study_config, pida_cases, prepare_base
from src.util import write_json


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Layer 2 fixed-injection DC PF (SN0 + whole-system)")
    p.add_argument("--config", type=Path, default=STUDY_ROOT / "config.yaml")
    return p.parse_args(argv)


def _archive_check(summary: dict) -> dict:
    arch = LEGACY_DC_PF_STUDY / "outputs/cases" / ARCHIVE_PRIMARY["case_id"] / "summary.json"
    rec = {"archive_path": str(arch), "available": arch.is_file()}
    if not arch.is_file():
        rec["note"] = "Archived summary not found; skipped numeric comparison."
        return rec
    old = json.loads(arch.read_text())
    rec["archive"] = {
        "unmet_demand_mw": old.get("unmet_demand_mw"),
        "line_loading_mean": old.get("line_loading_mean"),
        "n_lines_gt_100pct": old.get("n_lines_gt_100pct"),
        "total_demand_mw": old.get("total_demand_mw"),
    }
    rec["this_run_whole_system"] = {
        "unmet_demand_mw": summary.get("ws_shedding_mw"),
        "line_loading_mean": summary.get("ws_line_loading_mean"),
        "n_lines_gt_100pct": summary.get("ws_n_lines_gt_100pct"),
        "total_demand_mw": summary.get("ws_load_mw"),
        "sn0_shedding_mw": summary.get("sn0_shedding_mw"),
    }
    rec["targets"] = ARCHIVE_PRIMARY
    return rec


def main(argv=None) -> int:
    args = parse_args(argv)
    cfg = layer_cfg(load_study_config(args.config), "layer2_dir")
    logger = default_logger(cfg, "layer2_fixed_dcpf")
    base_nc, projects, _ = prepare_base(cfg, logger)
    rows = []
    baseline_sn0 = None

    for gen, load, tx in pida_cases(cfg):
        n, manifest = build_case(base_nc, cfg, gen, load, tx, projects)
        pf_meta = run_dc_power_flow(n, cfg)
        extraction = extract_case_results(n, manifest["case_id"], gen, load, tx, pf_meta, cfg)
        bounds = dual_boundary_metrics(n, cfg)
        extraction["summary"].update(flatten_for_csv(bounds))
        extraction["summary"]["whole_system"] = bounds["whole_system"]
        extraction["summary"]["backbone_sn0"] = bounds["backbone_sn0"]
        extraction["summary"]["metric_boundaries"] = bounds["metric_boundaries"]
        extraction["summary"]["transmission_label"] = PROJECT_LABELS.get(tx, tx)
        extraction["summary"]["layer"] = 2
        manifest["layer"] = 2
        manifest["analysis_boundary"] = {
            "pida_metrics": "sn0",
            "island_shedding": "whole_system",
        }
        save_case_artifacts(n, manifest, extraction, cfg)
        row = {
            "scenario": tx,
            "label": PROJECT_LABELS.get(tx, tx),
            "case_id": manifest["case_id"],
            "analysis_boundary_pida": "sn0",
            "analysis_boundary_shedding_islands": "whole_system",
            "ws_load_mw": bounds["whole_system"]["load_mw"],
            "ws_shedding_mw": bounds["whole_system"]["shedding_mw"],
            "sn0_load_mw": bounds["backbone_sn0"]["load_mw"],
            "sn0_shedding_mw": bounds["backbone_sn0"]["shedding_mw"],
            "sn0_gen_capacity_mw": bounds["backbone_sn0"]["gen_capacity_mw"],
            "sn0_line_loading_mean": bounds["backbone_sn0"]["line_loading_mean"],
            "sn0_line_loading_max": bounds["backbone_sn0"]["line_loading_max"],
            "sn0_n_lines_gt_85pct": bounds["backbone_sn0"]["n_lines_gt_85pct"],
            "sn0_pct_lines_gt_85pct": bounds["backbone_sn0"]["pct_lines_gt_85pct"],
            "sn0_n_lines_gt_100pct": bounds["backbone_sn0"]["n_lines_gt_100pct"],
            "sn0_pct_lines_gt_100pct": bounds["backbone_sn0"]["pct_lines_gt_100pct"],
            "ws_line_loading_mean": bounds["whole_system"]["line_loading_mean"],
            "ws_n_lines_gt_100pct": bounds["whole_system"]["n_lines_gt_100pct"],
            "converged": extraction["summary"].get("convergence_status"),
        }
        rows.append(row)
        if tx == "baseline":
            baseline_sn0 = bounds["backbone_sn0"]
            write_json(
                Path(cfg["paths"]["tables_dir"]) / "layer2_archive_validation.json",
                _archive_check(extraction["summary"]),
            )
        logger.info(
            "%s ws_shed=%.1f sn0_shed=%.1f sn0_mean=%.3f sn0_>100=%s",
            tx,
            row["ws_shedding_mw"],
            row["sn0_shedding_mw"],
            row["sn0_line_loading_mean"],
            row["sn0_n_lines_gt_100pct"],
        )

    tables = Path(cfg["paths"]["tables_dir"])
    tables.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    df.to_csv(tables / "layer2_pida_dcpf_summary.csv", index=False)

    deltas = []
    if baseline_sn0 is not None:
        b = df[df["scenario"] == "baseline"].iloc[0]
        for _, r in df.iterrows():
            if r["scenario"] == "baseline":
                continue
            deltas.append(
                {
                    "scenario": r["scenario"],
                    "label": r["label"],
                    "analysis_boundary": "sn0",
                    "delta_sn0_line_loading_mean": r["sn0_line_loading_mean"] - b["sn0_line_loading_mean"],
                    "delta_sn0_n_lines_gt_85pct": r["sn0_n_lines_gt_85pct"] - b["sn0_n_lines_gt_85pct"],
                    "delta_sn0_n_lines_gt_100pct": r["sn0_n_lines_gt_100pct"] - b["sn0_n_lines_gt_100pct"],
                    "delta_sn0_line_loading_max": r["sn0_line_loading_max"] - b["sn0_line_loading_max"],
                    "delta_ws_shedding_mw": r["ws_shedding_mw"] - b["ws_shedding_mw"],
                    "delta_sn0_shedding_mw": r["sn0_shedding_mw"] - b["sn0_shedding_mw"],
                }
            )
    pd.DataFrame(deltas).to_csv(tables / "layer2_pida_deltas_vs_baseline.csv", index=False)
    logger.info("Layer 2 tables written under %s", tables)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
