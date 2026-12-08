#!/usr/bin/env python3
"""Rerun layers 2–4 after evidenced topology corrections (not the baseline ranking)."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import yaml

STUDY_ROOT = Path(__file__).resolve().parents[1]
if str(STUDY_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDY_ROOT))

from src.topology import load_topology_evidence


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Rerun PIDA layers under topology corrections")
    p.add_argument(
        "--config",
        type=Path,
        default=STUDY_ROOT / "config_topology_corrections.yaml",
    )
    p.add_argument(
        "--allow-orphan-redistribute",
        action="store_true",
        help="Run layers 2–4 with in-country orphan load redistribution even if YAML has no ties",
    )
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    evidence = load_topology_evidence(STUDY_ROOT / "docs/TOPOLOGY_EVIDENCE.yaml")
    ties = [
        t
        for t in (evidence.get("ties") or [])
        if t
        and str(t.get("source_url") or "").strip()
        and not str(t.get("source_url")).startswith("REPLACE")
    ]
    cfg = yaml.safe_load(Path(args.config).read_text())
    tc = cfg.get("topology_corrections") or {}
    if not tc.get("enabled"):
        print("topology_corrections.enabled is false; refusing to run.", file=sys.stderr)
        return 1
    if not ties:
        print(
            "No evidenced ties in docs/TOPOLOGY_EVIDENCE.yaml. Will not invent corridors.",
            file=sys.stderr,
        )
        if tc.get("redistribute_orphans") and args.allow_orphan_redistribute:
            print("Proceeding with orphan-load redistribution only.", file=sys.stderr)
        else:
            print(
                "Fill TOPOLOGY_EVIDENCE.yaml, or pass --allow-orphan-redistribute "
                "to rerun layers 2–4 with in-country orphan redistribution only.",
                file=sys.stderr,
            )
            return 1
    py = sys.executable
    for script in (
        "run_layer2_fixed_dcpf.py",
        "run_layer3_min_shed_opf.py",
        "run_layer4_n1.py",
    ):
        cmd = [py, str(STUDY_ROOT / "scripts" / script), "--config", str(args.config)]
        print("Running", " ".join(cmd))
        rc = subprocess.call(cmd, cwd=str(STUDY_ROOT))
        if rc != 0:
            return rc
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
