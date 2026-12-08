#!/usr/bin/env python3
"""
OPF shedding decomposition diagnostic.

Runs GEM + Master Plan DC OPF under:
  1. Unconstrained network (|f| <= s_nom * opf_unconstrained_s_max_pu) — baseline topology only
  2. Constrained network (corrected s_nom, s_max_pu=1) — baseline + each PIDA project

Writes outputs_opf_decomposition/tables/shedding_decomposition.csv and a short markdown summary.
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

STUDY_ROOT = Path(__file__).resolve().parents[1]
if str(STUDY_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDY_ROOT))

from src.compare import write_comparison_outputs  # noqa: E402
from src.config import case_id, ensure_output_dirs, load_config, resolve_path  # noqa: E402
from src.extract import extract_case_results, write_slack_audit  # noqa: E402
from src.fetch_network import copy_base_into_processed, resolve_base_network  # noqa: E402
from src.powerflow import run_power_flow  # noqa: E402
from src.projects import load_projects  # noqa: E402
from src.scenarios import build_case, save_case_artifacts  # noqa: E402
from src.util import setup_logger, utc_now, write_json  # noqa: E402

GEN = "gem"
LOAD = "masterplan"
TX_ALL = [
    "baseline",
    "ci_ghana",
    "ghana_togo_benin",
    "nigeria_niger_benin_togo_burkina",
    "clsg",
    "all_upgrades",
]
PROJECT_LABELS = {
    "baseline": "Baseline (no project)",
    "ci_ghana": "CI–Ghana",
    "ghana_togo_benin": "Ghana–Togo–Benin",
    "nigeria_niger_benin_togo_burkina": "North Core (NG–NE–BJ/TG–BF)",
    "clsg": "CLSG",
    "all_upgrades": "All upgrades",
}


def decomposition_case_id(constraint_mode: str, tx_key: str) -> str:
    base = case_id(GEN, LOAD, tx_key)
    return f"{base}__{constraint_mode}"


def run_one(
    base_nc: Path,
    cfg: dict,
    projects_dict: dict,
    constraint_mode: str,
    tx_key: str,
    s_max_pu: float,
    logger,
) -> dict:
    cid = decomposition_case_id(constraint_mode, tx_key)
    logger.info("=== %s (s_max_pu=%s) ===", cid, s_max_pu)

    run_cfg = copy.deepcopy(cfg)
    run_cfg["power_flow"] = copy.deepcopy(cfg["power_flow"])
    run_cfg["power_flow"]["opf_s_max_pu"] = s_max_pu

    n, manifest = build_case(base_nc, run_cfg, GEN, LOAD, tx_key, projects_dict)
    manifest["case_id"] = cid
    manifest["opf_decomposition"] = {
        "constraint_mode": constraint_mode,
        "opf_s_max_pu": s_max_pu,
        "transmission_scenario": tx_key,
    }

    pf_meta = run_power_flow(n, run_cfg)
    pf_meta_store = {k: v for k, v in pf_meta.items() if k != "_lpf_network"}
    extraction = extract_case_results(
        n,
        cid,
        GEN,
        LOAD,
        tx_key,
        pf_meta_store,
        run_cfg,
        network_for_metrics=None,
    )
    extraction["summary"]["constraint_mode"] = constraint_mode
    extraction["summary"]["opf_s_max_pu"] = s_max_pu
    extraction["summary"]["transmission_label"] = PROJECT_LABELS.get(tx_key, tx_key)

    save_case_artifacts(n, manifest, extraction, run_cfg)
    return extraction["summary"]


def build_decomposition_table(summaries: list[dict]) -> list[dict]:
    by_key = {(s["constraint_mode"], s["transmission_scenario"]): s for s in summaries}
    unc = by_key.get(("unconstrained", "baseline"))
    con_base = by_key.get(("constrained", "baseline"))
    unc_unmet = float(unc["unmet_demand_mw"]) if unc else float("nan")
    con_base_unmet = float(con_base["unmet_demand_mw"]) if con_base else float("nan")
    congestion_floor = con_base_unmet - unc_unmet if unc and con_base else float("nan")

    rows = []
    for s in summaries:
        unmet = float(s["unmet_demand_mw"])
        row = {
            "case_id": s["case_id"],
            "constraint_mode": s["constraint_mode"],
            "transmission_scenario": s["transmission_scenario"],
            "transmission_label": s.get("transmission_label"),
            "opf_s_max_pu": s.get("opf_s_max_pu"),
            "unmet_demand_mw": unmet,
            "line_loading_mean": s.get("line_loading_mean"),
            "n_lines_gt_85pct": s.get("n_lines_gt_85pct"),
            "n_lines_gt_100pct": s.get("n_lines_gt_100pct"),
            "convergence_status": s.get("convergence_status"),
            "island_floor_mw": unc_unmet if s["constraint_mode"] == "unconstrained" else None,
            "congestion_penalty_vs_unconstrained_mw": (
                unmet - unc_unmet if s["constraint_mode"] == "constrained" else None
            ),
            "restored_vs_constrained_baseline_mw": (
                con_base_unmet - unmet
                if s["constraint_mode"] == "constrained" and s["transmission_scenario"] != "baseline"
                else (0.0 if s["constraint_mode"] == "constrained" and s["transmission_scenario"] == "baseline" else None)
            ),
        }
        rows.append(row)

    meta = {
        "generated_at": utc_now(),
        "island_floor_mw": unc_unmet,
        "constrained_baseline_unmet_mw": con_base_unmet,
        "transmission_congestion_shedding_mw": congestion_floor,
        "interpretation": (
            "island_floor_mw: topology/island shortfall (unconstrained OPF). "
            "transmission_congestion_shedding_mw = constrained_baseline - island_floor. "
            "restored_vs_constrained_baseline_mw = reduction in VOLL shedding when a project is added."
        ),
    }
    return rows, meta


def write_markdown_summary(rows: list[dict], meta: dict, path: Path) -> None:
    unc = meta["island_floor_mw"]
    con = meta["constrained_baseline_unmet_mw"]
    cong = meta["transmission_congestion_shedding_mw"]
    lines = [
        "# OPF shedding decomposition",
        "",
        f"Generated: {meta['generated_at']}",
        "",
        "## Interpretation",
        "",
        meta["interpretation"],
        "",
        "## Key numbers",
        "",
        f"| Metric | MW |",
        f"|--------|---:|",
        f"| Island / topology floor (unconstrained OPF) | {unc:.1f} |",
        f"| Constrained baseline OPF shedding | {con:.1f} |",
        f"| Extra shedding from transmission limits (approx.) | {cong:.1f} |",
        "",
        "## All cases",
        "",
        "| Mode | Project | Unmet (MW) | Restored vs constrained baseline (MW) | Mean loading | >100% lines |",
        "|------|---------|----------:|------------------------------------:|-------------:|------------:|",
    ]
    for r in rows:
        restored = r.get("restored_vs_constrained_baseline_mw")
        restored_s = f"{restored:.1f}" if restored is not None else "—"
        lines.append(
            f"| {r['constraint_mode']} | {r['transmission_label']} | "
            f"{r['unmet_demand_mw']:.1f} | {restored_s} | "
            f"{r.get('line_loading_mean', float('nan')):.3f} | {r.get('n_lines_gt_100pct', '')} |"
        )
    path.write_text("\n".join(lines) + "\n")


def main() -> int:
    config_path = STUDY_ROOT / "config_opf_decomposition.yaml"
    if len(sys.argv) > 1:
        config_path = Path(sys.argv[1]).resolve()
    cfg = load_config(config_path)
    ensure_output_dirs(cfg)
    logger = setup_logger(resolve_path(cfg, "logs_dir") / "run.log")
    logger.info("OPF decomposition started at %s", utc_now())

    base_src, _ = resolve_base_network(cfg, logger=logger)
    base_nc = copy_base_into_processed(base_src, cfg)
    projects_dict = load_projects(resolve_path(cfg, "projects_yaml"))

    pf_cfg = cfg["power_flow"]
    s_uncon = float(pf_cfg.get("opf_unconstrained_s_max_pu", 10000.0))
    s_con = float(pf_cfg.get("opf_s_max_pu", 1.0))

    summaries: list[dict] = []

    # 1. Unconstrained — baseline topology only
    summaries.append(
        run_one(base_nc, cfg, projects_dict, "unconstrained", "baseline", s_uncon, logger)
    )

    # 2. Constrained baseline + each project
    for tx in TX_ALL:
        summaries.append(
            run_one(base_nc, cfg, projects_dict, "constrained", tx, s_con, logger)
        )

    tables_dir = resolve_path(cfg, "tables_dir")
    rows, meta = build_decomposition_table(summaries)
    import pandas as pd

    df = pd.DataFrame(rows)
    csv_path = tables_dir / "shedding_decomposition.csv"
    df.to_csv(csv_path, index=False)
    write_json(tables_dir / "shedding_decomposition_meta.json", meta)
    write_slack_audit(summaries, resolve_path(cfg, "outputs_dir") / "slack_audit.csv")
    write_markdown_summary(rows, meta, STUDY_ROOT / "OPF_DECOMPOSITION.md")

    # Also symlink-style copy to dc study if run from ac root
    dc_root = STUDY_ROOT.parent / "wapp_dc_pf_study"
    if dc_root.exists() and dc_root != STUDY_ROOT:
        dc_md = dc_root / "OPF_DECOMPOSITION.md"
        dc_md.write_text((STUDY_ROOT / "OPF_DECOMPOSITION.md").read_text())

    import pandas as pd

    constrained_df = pd.DataFrame([s for s in summaries if s["constraint_mode"] == "constrained"])
    if not constrained_df.empty:
        write_comparison_outputs(constrained_df, tables_dir)
    logger.info("Wrote %s and OPF_DECOMPOSITION.md", csv_path)
    logger.info(
        "Island floor=%.1f MW; constrained baseline=%.1f MW; congestion penalty=%.1f MW",
        meta["island_floor_mw"],
        meta["constrained_baseline_unmet_mw"],
        meta["transmission_congestion_shedding_mw"],
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
