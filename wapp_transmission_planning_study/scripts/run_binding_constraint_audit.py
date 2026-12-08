#!/usr/bin/env python3
"""Explain why PIDA projects restore 0 MW in constrained min-shed OPF (layer 3b)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

STUDY_ROOT = Path(__file__).resolve().parents[1]
if str(STUDY_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDY_ROOT))

from src.constants import PROJECT_LABELS, SN0_OPF_SHED_BUSES, TX_ORDER
from src.output_layout import LAYER2_DIR, LAYER3_DIR
from src.projects import project_yaml_line_ids


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Binding-constraint / cutset audit")
    p.add_argument("--config", type=Path, default=STUDY_ROOT / "config.yaml")
    return p.parse_args(argv)


def _collect_modified_lines(diff, acc=None) -> list[str]:
    acc = acc or []
    if not isinstance(diff, dict):
        return acc
    for key in ("modified_lines", "lines", "replace_lines"):
        val = diff.get(key)
        if isinstance(val, list):
            for x in val:
                if isinstance(x, dict):
                    acc.append(str(x.get("name") or x.get("id") or x))
                else:
                    acc.append(str(x))
    for step in diff.get("steps") or []:
        _collect_modified_lines(step, acc)
    for child in diff.get("includes") or []:
        if isinstance(child, dict):
            _collect_modified_lines(child, acc)
    if "added_lines" in diff and isinstance(diff["added_lines"], list):
        acc.extend(str(x) for x in diff["added_lines"])
    return acc


def _project_yaml_lines(projects: dict, tx: str) -> list[str]:
    return project_yaml_line_ids(projects, tx)


def _shortest_paths(n, shed_buses: list[str], gen_buses: list[str]) -> pd.DataFrame:
    try:
        import networkx as nx
    except ImportError:
        return pd.DataFrame(columns=["shed_bus", "gen_bus", "electrical_length", "path_lines"])

    G = nx.Graph()
    for lid, row in n.lines.iterrows():
        w = abs(float(row.x)) if float(row.x) != 0 else 1e-9
        G.add_edge(str(row.bus0), str(row.bus1), line=str(lid), weight=w)
    for tid, row in n.transformers.iterrows():
        w = abs(float(row.x)) if float(getattr(row, "x", 0) or 0) != 0 else 1e-9
        G.add_edge(str(row.bus0), str(row.bus1), line=f"trafo:{tid}", weight=w)

    rows = []
    gen_set = [b for b in gen_buses if b in G]
    for bus in shed_buses:
        if bus not in G or not gen_set:
            rows.append(
                {
                    "shed_bus": bus,
                    "gen_bus": None,
                    "electrical_length": np.nan,
                    "n_hops": np.nan,
                    "path_lines": "",
                }
            )
            continue
        best = None
        for gb in gen_set:
            try:
                length, path = nx.single_source_dijkstra(G, bus, gb, weight="weight")
            except Exception:
                continue
            if best is None or length < best[0]:
                edges = []
                for a, b in zip(path[:-1], path[1:]):
                    data = G.get_edge_data(a, b) or {}
                    edges.append(str(data.get("line", "")))
                best = (length, gb, path, edges)
        if best is None:
            rows.append(
                {
                    "shed_bus": bus,
                    "gen_bus": None,
                    "electrical_length": np.nan,
                    "n_hops": np.nan,
                    "path_lines": "",
                }
            )
        else:
            rows.append(
                {
                    "shed_bus": bus,
                    "gen_bus": best[1],
                    "electrical_length": float(best[0]),
                    "n_hops": len(best[2]) - 1,
                    "path_lines": ";".join(best[3]),
                }
            )
    return pd.DataFrame(rows)


def main(argv=None) -> int:
    args = parse_args(argv)
    layer3 = LAYER3_DIR
    cases = layer3 / "cases"
    tables = layer3 / "tables"
    docs = STUDY_ROOT / "docs"
    tables.mkdir(parents=True, exist_ok=True)
    docs.mkdir(parents=True, exist_ok=True)

    projects = yaml.safe_load((STUDY_ROOT / "data/wapp_projects.yaml").read_text())["projects"]
    bind_path = tables / "layer3_binding_constraints.csv"
    if bind_path.exists():
        binding = pd.read_csv(bind_path)
        if "abs_shadow" not in binding.columns and "shadow_price" in binding.columns:
            binding["abs_shadow"] = binding["shadow_price"].abs()
        top_bind = (
            binding.loc[binding["abs_shadow"] > 1e-6]
            .sort_values("abs_shadow", ascending=False)
            .head(40)
        )
        bind_lines = set(top_bind["line"].astype(str))
    else:
        top_bind = pd.DataFrame()
        bind_lines = set()

    # Major generation: top p_nom non-shedding buses on baseline constrained network
    import pypsa

    base_nc = cases / "gen_gem__load_masterplan__tx_baseline__constrained" / "network_case.nc"
    gen_buses: list[str] = []
    n = None
    if base_nc.is_file():
        n = pypsa.Network(str(base_nc))
        gens = n.generators[~n.generators.index.str.startswith("load_shedding")]
        by_bus = gens.groupby(gens.bus.astype(str))["p_nom"].sum().sort_values(ascending=False)
        gen_buses = [str(b) for b in by_bus.head(25).index]

    path_df = _shortest_paths(n, SN0_OPF_SHED_BUSES, gen_buses) if n is not None else pd.DataFrame()
    path_lines = set()
    if not path_df.empty:
        for s in path_df["path_lines"].fillna(""):
            path_lines.update(x for x in str(s).split(";") if x and not x.startswith("trafo:"))

    rows = []
    md = [
        "# Binding constraint audit (layer 3b)",
        "",
        "Primary OPF objective is **minimum SN0 load shedding**, not VOLL = 8000 €/MWh.",
        "This note explains why the six coded PIDA transmission scenarios restore **0 MW**",
        "relative to constrained baseline in layer 3.",
        "",
        "## Checklist buses (archived OPF decomposition)",
        "",
        "Buses `" + ", ".join(SN0_OPF_SHED_BUSES) + "` were the 12 SN0 congestion-shedding sites",
        "under the legacy VOLL OPF. Min-shed OPF need not reproduce that exact bus list:",
        "generators cost 0 in the primary objective, so the solver may pick a different vertex",
        "of the same min-shed set. Layer 3 constrained baseline sheds **777.7 MW** on 11 SN0 buses",
        "(overlap with the VOLL 12: 97, 313, 324, 308, 382). The MW total matches the archived",
        "congestion component (~779 MW). Paths below still use the VOLL 12 as a geographic checklist.",
        "",
        "## Top binding / near-limit SN0 lines (constrained baseline)",
        "",
    ]
    if top_bind.empty:
        md.append("_No duals or fallback loading table found. Run layer 3 first._")
        md.append("")
    else:
        md.append("| Line | Loading | Shadow price | Constraint |")
        md.append("|------|--------:|-------------:|------------|")
        for _, r in top_bind.head(15).iterrows():
            md.append(
                f"| `{r['line']}` | {r.get('loading', float('nan')):.3f} | "
                f"{r.get('shadow_price', float('nan'))} | {r.get('constraint', '')} |"
            )
        md.append("")

    md += ["## Shortest electrical paths from shedding buses to major generation", ""]
    if path_df.empty:
        md.append("_Network not available._")
        md.append("")
    else:
        md.append("| Shed bus | Nearest major gen bus | Hops | Path lines (first 8) |")
        md.append("|----------|----------------------:|-----:|----------------------|")
        for _, r in path_df.iterrows():
            pls = str(r.get("path_lines") or "").split(";")
            md.append(
                f"| `{r['shed_bus']}` | `{r.get('gen_bus')}` | {r.get('n_hops')} | "
                f"{', '.join('`'+x+'`' for x in pls[:8])} |"
            )
        md.append("")
        path_df.to_csv(tables / "layer3_shed_bus_paths.csv", index=False)

    md += ["## Project vs cutset intersection", "",]
    for tx in TX_ORDER:
        yaml_lines = set(_project_yaml_lines(projects, tx))
        manifest_lines: set[str] = set()
        man_path = cases / f"gen_gem__load_masterplan__tx_{tx}__constrained" / "manifest.json"
        if man_path.is_file():
            man = json.loads(man_path.read_text())
            manifest_lines = set(_collect_modified_lines(man.get("diffs", {}).get("transmission") or {}))
        modified = yaml_lines | manifest_lines
        hit_bind = sorted(modified & bind_lines)
        hit_path = sorted(modified & path_lines)
        if tx == "baseline":
            outcome = "—"
            reason = "reference"
        elif hit_bind or hit_path:
            outcome = "B"
            reason = (
                "Project touches a binding line and/or a shortest path from a shedding "
                "bus to major generation, but constrained min-shed still restores 0 MW — "
                "inspect ratings, parallel-circuit proxy, or that the true min-cut is elsewhere."
            )
        else:
            outcome = "A"
            reason = "Project corridors do not intersect the recorded binding lines or shedding-bus shortest paths."
        rows.append(
            {
                "scenario": tx,
                "label": PROJECT_LABELS.get(tx, tx),
                "n_modified_lines": len(modified),
                "modified_lines": ";".join(sorted(modified)),
                "n_intersect_binding": len(hit_bind),
                "intersect_binding": ";".join(hit_bind),
                "n_intersect_shed_paths": len(hit_path),
                "intersect_shed_paths": ";".join(hit_path),
                "outcome": outcome,
                "reason": reason,
            }
        )
        md.append(f"### {PROJECT_LABELS.get(tx, tx)} (`{tx}`)")
        md.append("")
        md.append(f"- Modified lines/ties: `{sorted(modified) or 'none'}`")
        md.append(f"- Intersection with binding set: `{hit_bind or 'none'}`")
        md.append(f"- Intersection with shedding-bus paths: `{hit_path or 'none'}`")
        md.append(f"- **Outcome {outcome}** — {reason}")
        md.append("")

    md += [
        "## Classification rule",
        "",
        "- **Outcome A:** the coded project does not touch the bottlenecks that isolate the 12 SN0 load pockets.",
        "- **Outcome B:** the coded project should have been in a position to help, but min-shed still restores 0 MW.",
        "",
        "This audit **does not** edit `data/wapp_projects.yaml` to force a positive restoration.",
        "",
        "Legacy VOLL OPF tables remain in `archive/02_legacy_pf_studies/wapp_dc_pf_study/outputs_opf_decomposition/` for comparison only.",
        "",
    ]
    pd.DataFrame(rows).to_csv(tables / "layer3_cutset_intersection.csv", index=False)
    (docs / "BINDING_CONSTRAINT_AUDIT.md").write_text("\n".join(md))
    print(f"Wrote {docs / 'BINDING_CONSTRAINT_AUDIT.md'}")
    print(f"Wrote {tables / 'layer3_cutset_intersection.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
