#!/usr/bin/env python3
"""Layer 4: N-1 on SN0 from constrained min-shed OPF dispatch."""

from __future__ import annotations

import argparse
import copy
import sys
from pathlib import Path

import numpy as np
import pandas as pd

STUDY_ROOT = Path(__file__).resolve().parents[1]
if str(STUDY_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDY_ROOT))

from src.accounting import dual_boundary_metrics
from src.backbone import extract_backbone_network
from src.constants import PROJECT_LABELS
from src.min_shed import run_min_shed_opf
from src.n1 import n1_summary_row, pin_opf_dispatch_for_pf, run_n1_fixed_injection, run_n1_phase2_minshed
from src.powerflow import run_dc_power_flow
from src.scenarios import build_case
from src.study import default_logger, layer_cfg, load_study_config, pida_cases, prepare_base
from src.util import write_json


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Layer 4 SN0 N-1")
    p.add_argument("--config", type=Path, default=STUDY_ROOT / "config.yaml")
    return p.parse_args(argv)


def _opf_cfg(cfg: dict) -> dict:
    out = copy.deepcopy(cfg)
    hydro = dict(out.get("hydro_opf") or {"treatment": "dispatch_generators"})
    out["hydro"] = {**out.get("hydro", {}), **hydro}
    return out


def main(argv=None) -> int:
    args = parse_args(argv)
    cfg = _opf_cfg(layer_cfg(load_study_config(args.config), "layer4_dir"))
    logger = default_logger(cfg, "layer4_n1")
    base_nc, projects, _ = prepare_base(cfg, logger)
    s_con = float(cfg["power_flow"].get("opf_s_max_pu", 1.0))
    top_n = int(cfg.get("n1", {}).get("phase2_top_n", 0))
    summaries = []
    tables = Path(cfg["paths"]["tables_dir"])
    tables.mkdir(parents=True, exist_ok=True)
    fallback_note = {}

    for gen, load, tx in pida_cases(cfg):
        n_ws, manifest = build_case(base_nc, cfg, gen, load, tx, projects)
        n_sn0, bb_meta = extract_backbone_network(n_ws)
        meta = run_min_shed_opf(n_sn0, cfg, s_max_pu=s_con, tie_break="none")
        source = "min_shed_opf"
        if not meta.get("converged"):
            logger.warning("%s OPF failed (%s); falling back to fixed DC PF dispatch", tx, meta.get("error"))
            run_dc_power_flow(n_sn0, cfg)
            source = "fixed_dcpf_fallback"
            fallback_note[tx] = meta.get("error")
        pin_opf_dispatch_for_pf(n_sn0)
        intact = dual_boundary_metrics(n_sn0, cfg)["backbone_sn0"]
        df = run_n1_fixed_injection(n_sn0, cfg)
        df.insert(0, "scenario", tx)
        df.to_csv(tables / f"layer4_n1_contingencies_{tx}.csv", index=False)
        row = n1_summary_row(tx, df, intact)
        row["label"] = PROJECT_LABELS.get(tx, tx)
        row["operating_point"] = source
        summaries.append(row)

        if tx == "baseline" and len(df):
            finite = df[np.isfinite(df["max_loading"].astype(float))]
            crit = finite.sort_values("max_loading", ascending=False).head(30)
            crit.to_csv(tables / "layer4_n1_critical_elements_baseline.csv", index=False)
            df[~np.isfinite(df["max_loading"].astype(float))].to_csv(
                tables / "layer4_n1_singular_bodf_baseline.csv", index=False
            )
            if top_n > 0:
                top = [str(x) for x in crit["contingency_line"].head(top_n)]
                p2 = run_n1_phase2_minshed(n_sn0, cfg, top, run_min_shed_opf)
                p2.to_csv(tables / "layer4_n1_phase2_minshed_topn.csv", index=False)

        logger.info(
            "%s n1_worst_max=%.3f n1_worst_>100=%.0f source=%s",
            tx,
            row["n1_max_loading_worst"],
            row["n1_n_overloads_worst"],
            source,
        )
        write_json(
            Path(cfg["paths"]["cases_dir"]) / f"n1_{tx}_manifest.json",
            {"scenario": tx, "backbone": bb_meta, "operating_point": source, "build": manifest.get("case_id")},
        )

    sdf = pd.DataFrame(summaries)
    sdf.to_csv(tables / "layer4_n1_summary.csv", index=False)
    if not sdf.empty and "baseline" in set(sdf["scenario"]):
        b = sdf[sdf["scenario"] == "baseline"].iloc[0]
        deltas = []
        for _, r in sdf.iterrows():
            if r["scenario"] == "baseline":
                continue
            deltas.append(
                {
                    "scenario": r["scenario"],
                    "label": r["label"],
                    "analysis_boundary": "sn0",
                    "delta_n1_max_loading_worst": r["n1_max_loading_worst"] - b["n1_max_loading_worst"],
                    "delta_n1_n_overloads_worst": r["n1_n_overloads_worst"] - b["n1_n_overloads_worst"],
                    "delta_n1_max_loading_mean": r["n1_max_loading_mean"] - b["n1_max_loading_mean"],
                    "delta_n1_n_overloads_mean": r["n1_n_overloads_mean"] - b["n1_n_overloads_mean"],
                }
            )
        pd.DataFrame(deltas).to_csv(tables / "layer4_n1_project_deltas.csv", index=False)
    if fallback_note:
        write_json(tables / "layer4_fallback.json", fallback_note)
    logger.info("Layer 4 tables written under %s", tables)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
