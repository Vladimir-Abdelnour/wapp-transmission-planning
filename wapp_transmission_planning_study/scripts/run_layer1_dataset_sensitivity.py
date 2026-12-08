#!/usr/bin/env python3
"""Layer 1 appendix: 24-case dataset factorial (not the PIDA ranking table)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

STUDY_ROOT = Path(__file__).resolve().parents[1]
if str(STUDY_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDY_ROOT))

from src.run import main as factorial_main


def write_layer1_summary(tables: Path) -> None:
    csv = tables / "case_summary.csv"
    if not csv.exists():
        return
    df = pd.read_csv(csv)
    lines = [
        "# Layer 1 — dataset sensitivity (appendix)",
        "",
        "This table **is not** the PIDA ranking. It exists only to show that load and",
        "generation dataset choices move whole-system unmet demand, and to justify",
        "**GEM + ECOWAS Master Plan 2018** as the primary input pair for layers 2–4.",
        "",
        "Hydro: `storage_state` (same convention as the archived 24-case DC factorial).",
        "Physics: `correct_num_parallel` on `wapp_elec.nc`. Tam flow-derived ratings are not used.",
        "",
        "Peak snapshot in the NetCDF is `2013-03-16 18:00:00`, framed operationally as a",
        "representative **2018 WAPP peak/stress** hour, not a literal 2013 historical instant.",
        "",
    ]
    if "unmet_demand_mw" in df.columns:
        grp = (
            df.groupby(["generation_dataset", "load_dataset"])["unmet_demand_mw"]
            .agg(["min", "max", "mean"])
            .reset_index()
        )
        lines += [
            "## Whole-system unmet demand by dataset pair",
            "",
            "| Generation | Load | Min unmet (MW) | Max unmet (MW) | Mean unmet (MW) |",
            "|------------|------|---------------:|---------------:|----------------:|",
        ]
        for _, r in grp.iterrows():
            lines.append(
                f"| {r['generation_dataset']} | {r['load_dataset']} | "
                f"{r['min']:.1f} | {r['max']:.1f} | {r['mean']:.1f} |"
            )
        lines += [""]
        # Highlight primary vs pypsa load
        mp = df[df["load_dataset"] == "masterplan"]["unmet_demand_mw"]
        py = df[df["load_dataset"] == "pypsa"]["unmet_demand_mw"]
        if len(mp) and len(py):
            lines += [
                "## Why GEM + Master Plan is primary",
                "",
                f"- Master Plan load cases: unmet demand clusters near **{mp.mean():.0f} MW** "
                f"(range {mp.min():.0f}–{mp.max():.0f}).",
                f"- PyPSA-Earth native load cases: unmet demand clusters near **{py.mean():.0f} MW** "
                f"(range {py.min():.0f}–{py.max():.0f}).",
                "- Load dataset dominates the island-shedding floor; transmission scenarios do not close it.",
                "- GEM is the generation dataset aligned with the plant-level evidence trail used in this study.",
                "- Archived factorial (`archive/02_legacy_pf_studies/`) remains the 24-case reference;",
                "  this layer is a regeneration under the transmission-planning package.",
                "",
            ]
    lines += [
        "All metrics in `case_summary.csv` for this layer use **whole_system** line",
        "denominators (all 552 branches), matching the archived factorial schema.",
        "",
    ]
    (tables / "LAYER1_SUMMARY.md").write_text("\n".join(lines))


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Layer 1 24-case factorial appendix")
    p.add_argument(
        "--config",
        type=Path,
        default=STUDY_ROOT / "config_dataset_sensitivity.yaml",
    )
    p.add_argument("--skip-viz", action="store_true", default=True)
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    extra = ["--config", str(args.config)]
    if args.skip_viz:
        extra.append("--skip-viz")
    rc = factorial_main(extra)
    write_layer1_summary(STUDY_ROOT / "outputs/layer1_dataset_sensitivity/tables")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
