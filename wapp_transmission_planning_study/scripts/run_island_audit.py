#!/usr/bin/env python3
"""Island audit for the primary case. Writes only under this study's outputs/island_audit/."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pypsa

STUDY_ROOT = Path(__file__).resolve().parents[1]
if str(STUDY_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDY_ROOT))

from src.output_layout import LAYER2_DIR
from src.island_audit import run_audit, write_audit
from src.powerflow import run_dc_power_flow
from src.scenarios import build_case
from src.study import default_logger, load_study_config, prepare_base


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Regenerate island topology audit")
    p.add_argument("--config", type=Path, default=STUDY_ROOT / "config.yaml")
    p.add_argument(
        "--from-network",
        type=Path,
        default=None,
        help="Optional existing network_case.nc (must be from this study, not archived outputs)",
    )
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    cfg = load_study_config(args.config)
    logger = default_logger(cfg, "island_audit")
    out_dir = STUDY_ROOT / cfg["paths"].get("island_audit_dir", "outputs/island_audit")
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.from_network and args.from_network.is_file():
        n = pypsa.Network(str(args.from_network))
        logger.info("Loaded %s", args.from_network)
    else:
        layer2 = LAYER2_DIR / "cases/gen_gem__load_masterplan__tx_baseline/network_case.nc"
        if layer2.is_file():
            n = pypsa.Network(str(layer2))
            logger.info("Loaded layer-2 baseline network %s", layer2)
        else:
            base_nc, projects, _ = prepare_base(cfg, logger)
            n, _ = build_case(base_nc, cfg, "gem", "masterplan", "baseline", projects)
            run_dc_power_flow(n, cfg)
            logger.info("Built primary case for audit")

    audit = run_audit(n)
    write_audit(audit, out_dir / "island_audit.json", out_dir / "ISLAND_AUDIT.md")
    # Convenience copy at study docs-adjacent output
    logger.info("Wrote %s", out_dir / "ISLAND_AUDIT.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
