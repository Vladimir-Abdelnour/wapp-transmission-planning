#!/usr/bin/env python3
"""Layer 3: minimum-shedding DC OPF on the SN0 backbone."""

from __future__ import annotations

import argparse
import copy
import sys
from pathlib import Path

import pandas as pd

STUDY_ROOT = Path(__file__).resolve().parents[1]
if str(STUDY_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDY_ROOT))

from src.accounting import dual_boundary_metrics, flatten_for_csv, shedding_mw
from src.backbone import extract_backbone_network, sn0_bus_index
from src.constants import PROJECT_LABELS
from src.extract import extract_case_results
from src.min_shed import extract_line_duals, run_min_shed_opf, shedding_by_bus
from src.scenarios import build_case, save_case_artifacts
from src.study import default_logger, layer_cfg, load_study_config, pida_cases, prepare_base
from src.util import write_json


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Layer 3 min-shed OPF on SN0")
    p.add_argument("--config", type=Path, default=STUDY_ROOT / "config.yaml")
    return p.parse_args(argv)


def _opf_cfg(cfg: dict) -> dict:
    out = copy.deepcopy(cfg)
    hydro = dict(out.get("hydro_opf") or {"treatment": "dispatch_generators"})
    out["hydro"] = {**out.get("hydro", {}), **hydro}
    out["power_flow"] = dict(out["power_flow"])
    out["power_flow"]["method"] = "dc_opf"
    return out


def main(argv=None) -> int:
    args = parse_args(argv)
    cfg = _opf_cfg(layer_cfg(load_study_config(args.config), "layer3_dir"))
    logger = default_logger(cfg, "layer3_min_shed_opf")
    base_nc, projects, _ = prepare_base(cfg, logger)
    s_unc = float(cfg["power_flow"].get("opf_unconstrained_s_max_pu", 1e4))
    s_con = float(cfg["power_flow"].get("opf_s_max_pu", 1.0))
    tie = str(cfg["power_flow"].get("min_shed_tie_break", "none"))
    rows = []
    baseline_ls = None

    for gen, load, tx in pida_cases(cfg):
        n_ws, manifest = build_case(base_nc, cfg, gen, load, tx, projects)
        n_sn0, bb_meta = extract_backbone_network(n_ws)
        manifest["backbone"] = bb_meta
        manifest["layer"] = 3
        manifest["primary_opf_objective"] = "min_sum_load_shedding"
        manifest["voll_primary"] = False

        n_u = n_sn0.copy()
        meta_u = run_min_shed_opf(n_u, cfg, s_max_pu=s_unc, tie_break="none")
        ls_u = shedding_mw(n_u, sn0_bus_index(n_u)) if meta_u.get("converged") else None

        n_c = n_sn0.copy()
        meta_c = run_min_shed_opf(n_c, cfg, s_max_pu=s_con, tie_break=tie)
        ls_c = shedding_mw(n_c, sn0_bus_index(n_c)) if meta_c.get("converged") else None
        bounds = dual_boundary_metrics(n_c, cfg) if meta_c.get("converged") else None

        cid = f"{manifest['case_id']}__constrained"
        pf_meta = {**meta_c, "method": "min_shed_dc_opf"}
        extraction = extract_case_results(n_c, cid, gen, load, tx, pf_meta, cfg)
        if bounds:
            extraction["summary"].update(flatten_for_csv(bounds))
            extraction["summary"]["backbone_sn0"] = bounds["backbone_sn0"]
            extraction["summary"]["whole_system"] = bounds["whole_system"]
            extraction["summary"]["metric_boundaries"] = bounds["metric_boundaries"]
        extraction["summary"]["LS_sn0_unconstrained"] = ls_u
        extraction["summary"]["LS_sn0_constrained"] = ls_c
        extraction["summary"]["analysis_boundary"] = "sn0"
        extraction["summary"]["transmission_label"] = PROJECT_LABELS.get(tx, tx)
        manifest["case_id"] = cid
        save_case_artifacts(n_c, manifest, extraction, cfg)

        write_json(
            Path(cfg["paths"]["cases_dir"]) / cid / "unconstrained_meta.json",
            {"LS_sn0": ls_u, **{k: v for k, v in meta_u.items() if k != "subnetwork_convergence"}},
        )

        if tx == "baseline" and meta_c.get("converged"):
            shed_bus = shedding_by_bus(n_c)
            duals = extract_line_duals(n_c)
            tables = Path(cfg["paths"]["tables_dir"])
            tables.mkdir(parents=True, exist_ok=True)
            shed_bus.to_csv(tables / "layer3_shedding_by_bus.csv", index=False)
            if not duals.empty:
                duals.to_csv(tables / "layer3_binding_constraints.csv", index=False)
            else:
                # Fallback: lines at thermal bound
                import numpy as np

                sn = n_c.snapshots[0]
                p0 = n_c.lines_t.p0.loc[sn].abs()
                load = p0 / n_c.lines.s_nom.replace(0, np.nan)
                bind = load[load >= 0.99 - 1e-6].sort_values(ascending=False)
                pd.DataFrame(
                    {
                        "line": bind.index.astype(str),
                        "constraint": "loading>=0.99_fallback_no_duals",
                        "shadow_price": float("nan"),
                        "loading": bind.values,
                    }
                ).to_csv(tables / "layer3_binding_constraints.csv", index=False)

        row = {
            "scenario": tx,
            "label": PROJECT_LABELS.get(tx, tx),
            "LS_sn0_unconstrained": ls_u,
            "LS_sn0_constrained": ls_c,
            "delta": None if ls_u is None or ls_c is None else float(ls_c) - float(ls_u),
            "mean_loading": None if not bounds else bounds["backbone_sn0"]["line_loading_mean"],
            "n_overloads": None if not bounds else bounds["backbone_sn0"]["n_lines_gt_100pct"],
            "analysis_boundary": "sn0",
            "unconstrained_converged": bool(meta_u.get("converged")),
            "constrained_converged": bool(meta_c.get("converged")),
            "primary_objective": "min_sum_load_shedding",
        }
        if tx == "baseline":
            baseline_ls = ls_c
        if baseline_ls is not None and ls_c is not None:
            row["restored_mw_vs_baseline"] = float(baseline_ls) - float(ls_c)
        rows.append(row)
        logger.info(
            "%s LS_unc=%.2f LS_con=%.2f mean=%.3f >100=%s",
            tx,
            -1.0 if ls_u is None else ls_u,
            -1.0 if ls_c is None else ls_c,
            row["mean_loading"] or -1,
            row["n_overloads"],
        )

    tables = Path(cfg["paths"]["tables_dir"])
    tables.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(tables / "layer3_min_shed_opf_summary.csv", index=False)
    logger.info("Layer 3 tables written under %s", tables)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
