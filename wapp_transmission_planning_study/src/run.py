"""CLI entry: prepare network, run 24-case matrix, compare, visualize."""

from __future__ import annotations

import argparse
import sys
import traceback
from pathlib import Path

# Allow `python -m src.run` from study root
if __name__ == "__main__" and (__package__ is None or __package__ == ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.compare import build_summary_table, write_comparison_outputs
from src.config import case_id, ensure_output_dirs, load_config, resolve_path
from src.extract import extract_case_results, write_slack_audit
from src.fetch_network import (
    copy_base_into_processed,
    fetch_or_build_pypsa_earth,
    resolve_base_network,
)
from src.powerflow import run_power_flow
from src.projects import load_projects
from src.scenarios import build_case, save_case_artifacts
from src.util import git_info, public_path, setup_logger, sha256_file, utc_now, write_json
from src.viz import make_all_figures


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="WAPP transmission-planning study")
    p.add_argument("--config", type=Path, default=None)
    p.add_argument(
        "--layer",
        type=int,
        default=None,
        help="Run a backbone layer: 1=dataset factorial, 2=fixed DCPF, 3=min-shed OPF, 4=N-1",
    )
    p.add_argument("--prepare-network", action="store_true", help="Resolve/copy base network only")
    p.add_argument(
        "--build-pypsa-earth",
        action="store_true",
        help="Clone official pypsa-earth and write WAPP country overlay",
    )
    p.add_argument("--cases", nargs="*", help="Optional subset of case_ids to run")
    p.add_argument("--skip-viz", action="store_true")
    p.add_argument("--dry-run", action="store_true", help="Build manifests without PF")
    return p.parse_args(argv)


def iter_case_keys(cfg):
    for g in cfg["generation_datasets"]:
        for load in cfg["load_datasets"]:
            for tx in cfg["transmission_scenarios"]:
                yield g, load, tx


def main(argv=None) -> int:
    args = parse_args(argv)
    if args.layer is not None:
        import runpy

        root = Path(__file__).resolve().parents[1]
        scripts = {
            1: root / "scripts" / "run_layer1_dataset_sensitivity.py",
            2: root / "scripts" / "run_layer2_fixed_dcpf.py",
            3: root / "scripts" / "run_layer3_min_shed_opf.py",
            4: root / "scripts" / "run_layer4_n1.py",
        }
        if args.layer not in scripts:
            print(f"Unknown layer {args.layer}; expected 1–4", file=sys.stderr)
            return 2
        extra = []
        if args.config:
            extra.extend(["--config", str(args.config)])
        sys.argv = [str(scripts[args.layer]), *extra]
        try:
            runpy.run_path(str(scripts[args.layer]), run_name="__main__")
        except SystemExit as e:
            code = e.code
            if code is None:
                return 0
            if isinstance(code, int):
                return code
            return 1
        return 0

    cfg = load_config(args.config)
    ensure_output_dirs(cfg)
    logger = setup_logger(resolve_path(cfg, "logs_dir") / "run.log")
    logger.info("Starting study %s at %s", cfg["study_name"], utc_now())

    if args.build_pypsa_earth:
        fetch_or_build_pypsa_earth(cfg, logger=logger)

    base_src, net_prov = resolve_base_network(cfg, logger=logger)
    base_nc = copy_base_into_processed(base_src, cfg)
    logger.info("Processed base network at %s", base_nc)

    repro = {
        "started_at": utc_now(),
        "config": {k: v for k, v in cfg.items() if not k.startswith("_")},
        "base_network_provenance": net_prov,
        "base_network_processed": {
            "path": public_path(base_nc),
            "sha256": sha256_file(base_nc),
        },
        "git": git_info(Path(cfg["_study_root"])),
        "pypsa_version": None,
        "cases": [],
    }
    try:
        import pypsa

        repro["pypsa_version"] = pypsa.__version__
    except Exception:
        pass

    write_json(resolve_path(cfg, "outputs_dir") / "reproducibility_manifest.json", repro)

    if args.prepare_network and not args.build_pypsa_earth:
        logger.info("--prepare-network done")
        return 0

    projects_dict = load_projects(resolve_path(cfg, "projects_yaml"))
    wanted = set(args.cases) if args.cases else None
    summaries = []

    for gen_key, load_key, tx_key in iter_case_keys(cfg):
        cid = case_id(gen_key, load_key, tx_key)
        if wanted and cid not in wanted:
            continue
        logger.info("=== CASE %s ===", cid)
        try:
            n, manifest = build_case(
                base_nc, cfg, gen_key, load_key, tx_key, projects_dict
            )
            if args.dry_run:
                write_json(
                    resolve_path(cfg, "cases_dir") / cid / "manifest.json", manifest
                )
                summaries.append(
                    {
                        "case_id": cid,
                        "generation_dataset": gen_key,
                        "load_dataset": load_key,
                        "transmission_scenario": tx_key,
                        "convergence_status": None,
                        "dry_run": True,
                    }
                )
                continue

            pf_meta = run_power_flow(n, cfg)
            pf_meta_store = {k: v for k, v in pf_meta.items() if k != "_lpf_network"}
            metric_n = None
            if pf_meta.get("method") in ("dc", "dc_opf"):
                metric_n = None
            elif (not pf_meta.get("converged")) and pf_meta.get("_lpf_network") is not None:
                metric_n = pf_meta["_lpf_network"]
                logger.warning(
                    "%s: AC failed; extracting metrics from LPF diagnostic network", cid
                )
            extraction = extract_case_results(
                n,
                cid,
                gen_key,
                load_key,
                tx_key,
                pf_meta_store,
                cfg,
                network_for_metrics=metric_n,
            )

            out = save_case_artifacts(n, manifest, extraction, cfg)
            summaries.append(extraction["summary"])
            repro["cases"].append(
                {
                    "case_id": cid,
                    "dir": str(out),
                    "converged": extraction["summary"]["convergence_status"],
                    "metric_source": extraction["summary"]["metric_source"],
                    "is_primary_case": cid == cfg.get("primary_case"),
                }
            )
            logger.info(
                "%s done converged=%s unmet=%.1f MW mean_loading=%.3f",
                cid,
                extraction["summary"]["convergence_status"],
                extraction["summary"]["unmet_demand_mw"],
                extraction["summary"]["line_loading_mean"],
            )
        except Exception as e:
            logger.error("%s FAILED: %s\n%s", cid, e, traceback.format_exc())
            fail = {
                "case_id": cid,
                "generation_dataset": gen_key,
                "load_dataset": load_key,
                "transmission_scenario": tx_key,
                "convergence_status": False,
                "error": str(e),
            }
            summaries.append(fail)
            write_json(
                resolve_path(cfg, "cases_dir") / cid / "error.json",
                {"error": str(e), "traceback": traceback.format_exc()},
            )

    if not summaries:
        logger.error("No cases produced")
        return 1

    df = build_summary_table(summaries)
    paths = write_comparison_outputs(df, resolve_path(cfg, "tables_dir"))
    logger.info("Wrote comparison tables: %s", paths)
    try:
        slack_path = write_slack_audit(
            summaries, resolve_path(cfg, "outputs_dir") / "slack_audit.csv"
        )
        logger.info("Wrote slack audit: %s", slack_path)
    except Exception as e:
        logger.warning("Slack audit failed: %s", e)

    if not args.skip_viz and not args.dry_run:
        try:
            figs = make_all_figures(df.reset_index(), resolve_path(cfg, "figures_dir"))
            logger.info("Figures: %s", figs)
        except Exception as e:
            logger.warning("Visualization failed: %s", e)

    repro["finished_at"] = utc_now()
    repro["n_cases"] = len(summaries)
    write_json(resolve_path(cfg, "outputs_dir") / "reproducibility_manifest.json", repro)

    pf_method = cfg["power_flow"].get("method", "ac")
    limitations: dict[str, Any] = {
        "proxy_projects": [
            "ghana_togo_benin",
        ],
        "placeholder_transformers": "x=0.1 pu, s_nom=2000 MVA unsourced",
        "gem_vs_paper": "GEM geographic assignment ≠ paper Sadeghian 30,572 MW method",
        "stochastic_notebook": "Athari/Sadeghian random x,r,s_nom_max from explorer notebook NOT used (deterministic study).",
    }
    if pf_method == "dc":
        limitations["dc_power_flow"] = (
            "Primary solver is DC linear power flow (PyPSA LPF). "
            "Voltages are flat at 1 pu; reactive power and Q losses are not modeled. "
            "Line/transformer loading and active-power flows are comparable across scenarios."
        )
    elif pf_method == "dc_opf":
        limitations["dc_opf"] = (
            "Sensitivity solver is dispatch-only DC OPF (n.optimize). "
            "Line/transformer flow limits are s_nom · s_max_pu "
            f"(s_max_pu={cfg['power_flow'].get('opf_s_max_pu', 1.0)}). "
            "Not capacity expansion. Failed solves are not silently replaced by LPF."
        )
    else:
        limitations["ac_convergence"] = (
            "Main WAPP island may fail AC PF with peak injection pattern; "
            "LPF diagnostic metrics are labeled metric_source=lpf_diagnostic."
        )
    write_json(
        resolve_path(cfg, "outputs_dir") / "limitations.json",
        limitations,
    )
    logger.info("Study complete (%d cases)", len(summaries))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
