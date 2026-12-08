#!/usr/bin/env python3
"""
Problem I — Topology-corrected network cases (field-validated satellite ties).

Cases
  0 as_built              GEM + Master Plan on elec.nc as delivered (documents the OSM bug)
  1 topology_corrected    Synthetic ties for SN1,3,4,6,7,8,9,10,11,12; SN2/SN5 excluded
                          from interconnected stats; SN13 stays isolated
  2 topology_spatial_qa   Case 1 + SN3/SN10 load spread + SN6/SN11/SN10 gen QA
                          + optional NESCO (SN8) + optional SONICHAR (SN13 only)

Does not change config.yaml, src/topology.py, or archived AC/DC study outputs.
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

import pandas as pd

from _common import OUT_DIR, build_primary_case, ensure_out, load_cfg, write_md
from src.topology_corrections import (
    EXCLUDE_CAPTIVE_SNS,
    apply_topology_case,
    graph_component_count,
    shedding_by_original_sn,
)

logger = logging.getLogger("problem_i")


def _meta_list(n, key: str) -> list:
    meta = getattr(n, "meta", None) or {}
    val = meta.get(key, [])
    return list(val) if val else []


def _tie_rows(n) -> list[dict]:
    meta = getattr(n, "meta", None) or {}
    case = meta.get("topology_case") or {}
    return list(case.get("ties") or [])


def _warnings(n) -> list[str]:
    meta = getattr(n, "meta", None) or {}
    case = meta.get("topology_case") or {}
    return list(case.get("warnings") or [])


def _component_check(n) -> dict:
    meta = getattr(n, "meta", None) or {}
    case = meta.get("topology_case") or {}
    return dict(case.get("component_check") or {})


def interconnected_shed_mw(sn_table: pd.DataFrame) -> float:
    """Shedding on WAPP-connected scope: exclude SN2/SN5 captives; keep SN13 as non-backbone."""
    mask = ~sn_table["sn"].astype(str).isin(EXCLUDE_CAPTIVE_SNS)
    return float(sn_table.loc[mask, "shed_mw"].sum())


def satellite_shed_mw(sn_table: pd.DataFrame) -> float:
    return float(sn_table.loc[sn_table["sn"].astype(str) != "0", "shed_mw"].sum())


def build_cases():
    logger.info("Building primary case (GEM + Master Plan)…")
    n_raw = build_primary_case()
    cases = {}
    for key in ("as_built", "topology_corrected", "topology_spatial_qa"):
        logger.info("Applying case %s", key)
        cases[key] = apply_topology_case(n_raw, key)
    return n_raw, cases


def sn_long_table(cases: dict) -> pd.DataFrame:
    frames = []
    for key, n in cases.items():
        df = shedding_by_original_sn(n)
        df.insert(0, "case", key)
        df["n_pypsa_sub_networks"] = int(n.sub_networks.shape[0])
        df["n_graph_components_lines_tx"] = graph_component_count(n, True)
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def write_markdown(
    out: Path,
    cases: dict,
    long_sn: pd.DataFrame,
    ties: pd.DataFrame,
    delta: pd.DataFrame,
    excluded: pd.DataFrame,
    gens: pd.DataFrame,
    loads: pd.DataFrame,
    opf_note: str,
) -> None:
    t0 = long_sn[long_sn["case"] == "as_built"]
    t1 = long_sn[long_sn["case"] == "topology_corrected"]
    t2 = long_sn[long_sn["case"] == "topology_spatial_qa"]

    shed0 = satellite_shed_mw(t0)
    shed1 = satellite_shed_mw(t1)
    shed2 = satellite_shed_mw(t2)
    ic1 = interconnected_shed_mw(t1)
    sn13_1 = float(t1.loc[t1["sn"].astype(str) == "13", "shed_mw"].sum())
    sn13_2 = float(t2.loc[t2["sn"].astype(str) == "13", "shed_mw"].sum())

    n0 = cases["as_built"]
    n1 = cases["topology_corrected"]
    n2 = cases["topology_spatial_qa"]
    c0 = _component_check(n0)
    c1 = _component_check(n1)
    c2 = _component_check(n2)

    n_sn = {
        "as_built": int(n0.sub_networks.shape[0]),
        "topology_corrected": int(n1.sub_networks.shape[0]),
        "topology_spatial_qa": int(n2.sub_networks.shape[0]),
    }
    n_comp = {
        k: graph_component_count(v, True)
        for k, v in cases.items()
    }

    compare_cols = ["sn", "n_buses", "load_mw", "gen_mw", "shed_mw", "on_backbone", "current_sub_network"]
    before = t0[compare_cols].rename(columns=lambda c: c if c == "sn" else f"{c}_c0")
    after1 = t1[compare_cols].rename(columns=lambda c: c if c == "sn" else f"{c}_c1")
    after2 = t2[["sn", "load_mw", "gen_mw", "shed_mw", "on_backbone"]].rename(
        columns=lambda c: c if c == "sn" else f"{c}_c2"
    )
    merged = before.merge(after1, on="sn").merge(after2, on="sn")

    warns = _warnings(n1) + _warnings(n2)

    md = [
        "## Headline",
        "",
        (
            "Field validation shows **11 of 13 satellites are real transmission nodes "
            "disconnected in OSM**, not genuine electrical islands. Topology correction "
            f"(Case 1) removes **{shed0 - shed1:.0f} MW** of artificial shedding "
            f"({shed0:.0f} → {shed1:.0f} MW). Only Agadez (SN13) remains a real "
            f"non-WAPP island ({sn13_1:.0f} MW in Case 1"
            + (f"; {sn13_2:.0f} MW in Case 2 with SONICHAR" if abs(sn13_2 - sn13_1) > 0.5 else "")
            + "). **SN6 (Sokodé) and SN7 (Freetown Powership) must remain in the "
            "interconnected system.** SN2 (ALSCON) and SN5 (Badaguichiri) stay "
            "excluded as captive industrial."
        ),
        "",
        "## Cases",
        "",
        "| Case | Name | Purpose | PyPSA sub-networks | Graph components (lines+tx) | Satellite shed MW |",
        "|-----:|------|---------|--------------------:|----------------------------:|------------------:|",
        f"| 0 | `as_built` | Document the OSM bug (Tam-identical topology) | {n_sn['as_built']} | {n_comp['as_built']} | {shed0:.1f} |",
        f"| 1 | `topology_corrected` | Field-validated ties; exclude SN2/SN5 stats; SN13 isolated | {n_sn['topology_corrected']} | {n_comp['topology_corrected']} | {shed1:.1f} |",
        f"| 2 | `topology_spatial_qa` | Case 1 + SN3/SN10 load spread + gen QA | {n_sn['topology_spatial_qa']} | {n_comp['topology_spatial_qa']} | {shed2:.1f} |",
        "",
        "WAPP-connected scope after Case 1: **1 backbone + SN13 isolated + SN2/SN5 "
        f"captive pockets** ({n_sn['topology_corrected']} PyPSA sub-networks). "
        f"Interconnected-scope shedding (captives excluded): **{ic1:.1f} MW** "
        f"(essentially SN13 = {sn13_1:.1f} MW).",
        "",
        "## Method (not centroid-to-nearest-SN0)",
        "",
        "Problem B’s `nearest_sn0_bus` is a **centroid** heuristic and overstates gap "
        "length on multi-bus islands (SN7 “64 km” is the cluster centroid; the real OSM "
        "gap is ~6 km at bus 470). This patch:",
        "",
        "1. Uses **one synthetic branch per satellite** on the shortest **same-voltage, "
        "same-country** bus pair between the island and the growing backbone.",
        "2. Prefers named field-validation anchors (e.g. SN11→bus 505, SN6→bus 217) "
        "when they exist and match voltage; otherwise logs a warning and falls back to "
        "Problem B `nearest_sn0_bus`.",
        "3. Sets length = haversine × routing factor (1.20 <20 km, 1.25 20–80 km, 1.30 longer).",
        "4. Sets `s_nom` from the median of existing same-voltage lines in-country "
        "(not a blank 500 MVA placeholder unless no analogue exists).",
        "5. **Never ties SN13 (Agadez / Zone Nord) to SN0.**",
        "6. Does **not** add a 160 km Freetown–inland corridor for SN7: Kingtom (bus 254) "
        "has no SN0 neighbour within 5 km; the cluster is already internally wired, and "
        "the missing OSM edge is the 161 kV hop 470–13.",
        "",
        "Tie order: SN3, SN10, SN11, SN1, SN6, SN7, SN4, SN9, SN12, SN8.",
        "",
        "## Component checks",
        "",
        "| Check | Case 0 | Case 1 | Case 2 |",
        "|-------|--------|--------|--------|",
        f"| `n_sub_networks` | {n_sn['as_built']} | {n_sn['topology_corrected']} | {n_sn['topology_spatial_qa']} |",
        f"| SN6 bus 223 on backbone | {c0.get('bus_223_on_backbone')} | {c1.get('bus_223_on_backbone')} | {c2.get('bus_223_on_backbone')} |",
        f"| SN7 buses 254/471 on backbone | {c0.get('bus_254_on_backbone')} | {c1.get('bus_254_on_backbone') and c1.get('bus_471_on_backbone')} | {c2.get('bus_254_on_backbone') and c2.get('bus_471_on_backbone')} |",
        f"| SN13 still isolated | {c0.get('sn13_isolated')} | {c1.get('sn13_isolated')} | {c2.get('sn13_isolated')} |",
        f"| SN2/SN5 not on backbone | — | {c1.get('sn2_not_backbone') and c1.get('sn5_not_backbone')} | {c2.get('sn2_not_backbone') and c2.get('sn5_not_backbone')} |",
        "",
        "## Original-SN shedding before / after",
        "",
        merged.to_markdown(index=False),
        "",
        "_`on_backbone` uses the component that contains original SN0 buses. "
        "Shedding is the island-floor `load_shedding_*` p_set after "
        "`distribute_dispatch_for_pf` (same identity as Problems B/G, not OPF)._",
        "",
        "## Synthetic ties (Case 1 / 2)",
        "",
        ties.to_markdown(index=False) if len(ties) else "_No ties recorded._",
        "",
        "## Shedding delta (as_built → topology_corrected)",
        "",
        delta.to_markdown(index=False),
        "",
        "## Excluded captives (SN2, SN5)",
        "",
        excluded.to_markdown(index=False) if len(excluded) else "_None_",
        "",
        "Loads on these pockets are zeroed for interconnected statistics; buses, lines, "
        "and generators remain for a future-tie sensitivity. They are **not** deleted.",
        "",
        "## Generator relocation / restore (Case 2)",
        "",
        gens.to_markdown(index=False) if len(gens) else "_None (Case 2 not applied)._",
        "",
        "## Load redistribution (Case 2)",
        "",
        loads.to_markdown(index=False) if len(loads) else "_None (Case 2 not applied)._",
        "",
        "## Interpretation for Tam",
        "",
        "- The **775 MW** figure is real *as a graph identity* (isolated load, no local "
        "gen, no slack → shed). It is **not** real WAPP unserved energy.",
        "- Correcting OSM false islands leaves **Agadez / SONICHAR Zone Nord (SN13)** as "
        "the only genuine isolated regional grid.",
        "- SN6 is **Sokodé CEB 161 kV**, not the Blitta mini-grid. SN7 is **Kingtom "
        "Powership on a private lead into the SL 161 kV cluster**, not a captive island.",
        "- SN2 (ALSCON) and SN5 (Badaguichiri) stay out of interconnected totals.",
        "- This analysis layer does **not** change the default PIDA ranking. Enabling "
        "Case 1 as the study primary requires explicit sign-off (and a full layer 2–4 rerun).",
        "",
        "## Opt-in min-shed OPF",
        "",
        opf_note,
        "",
        "```bash",
        "python scripts/analysis_tam_review/problem_i_topology_correction.py --run-opf",
        "```",
        "",
        "## Warnings",
        "",
    ]
    if warns:
        md.extend(f"- {w}" for w in warns)
    else:
        md.append("_None._")
    write_md(out / "PROBLEM_I_TOPOLOGY_CORRECTION.md", "Problem I — WAPP satellite topology correction", "\n".join(md))


def run_optional_opf(n, cfg: dict, out: Path) -> str:
    from src.accounting import dual_boundary_metrics, shedding_mw
    from src.min_shed import run_min_shed_opf, shedding_by_bus

    n_opf = n.copy()
    s_max = float(cfg.get("power_flow", {}).get("opf_s_max_pu", 1.0))
    meta = run_min_shed_opf(n_opf, cfg, s_max_pu=s_max, tie_break="none")
    if not meta.get("converged"):
        note = f"Min-shed OPF did **not** converge: {meta.get('error')}"
        logger.warning("%s", note)
        return note
    whole = shedding_mw(n_opf, n_opf.buses.index)
    by_bus = shedding_by_bus(n_opf)
    by_bus.to_csv(out / "problem_i_case1_opf_shedding_by_bus.csv", index=False)
    bounds = dual_boundary_metrics(n_opf, cfg)
    summary = pd.DataFrame(
        [
            {
                "converged": True,
                "s_max_pu": s_max,
                "whole_system_shed_mw": whole,
                "sn0_shed_mw": bounds["backbone_sn0"].get("unmet_mw"),
                "n_sub_networks": int(n_opf.sub_networks.shape[0]),
            }
        ]
    )
    summary.to_csv(out / "problem_i_case1_opf_summary.csv", index=False)
    return (
        f"Min-shed DC OPF on Case 1 (opt-in, `s_max_pu={s_max}`): "
        f"whole-system shedding **{whole:.1f} MW**. "
        f"See `problem_i_case1_opf_summary.csv`."
    )


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Problem I topology-correction cases")
    p.add_argument(
        "--run-opf",
        action="store_true",
        help="Opt-in: min-shed DC OPF on Case 1 (does not change layer-3 defaults)",
    )
    p.add_argument(
        "--skip-nc",
        action="store_true",
        help="Do not write problem_i_topology_corrected.nc",
    )
    return p.parse_args(argv)


def main(argv=None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    out = ensure_out()
    cfg = load_cfg()
    _, cases = build_cases()

    long_sn = sn_long_table(cases)
    long_sn.to_csv(out / "problem_i_subnetwork_before_after.csv", index=False)

    ties = pd.DataFrame(_tie_rows(cases["topology_corrected"]))
    if not ties.empty:
        keep = [
            c
            for c in [
                "sn",
                "site",
                "line_id",
                "branch_kind",
                "bus_a",
                "bus_b",
                "v_nom",
                "v_nom_a",
                "v_nom_b",
                "haversine_km",
                "routing_factor",
                "length_km",
                "s_nom_mva",
                "s_nom_source",
                "line_type",
                "source",
                "confidence",
                "merged_into_backbone",
                "n_sub_networks_after_tie",
                "note",
            ]
            if c in ties.columns
        ]
        ties = ties[keep]
    ties.to_csv(out / "problem_i_tie_line_manifest.csv", index=False)

    t0 = long_sn[long_sn["case"] == "as_built"].set_index("sn")
    t1 = long_sn[long_sn["case"] == "topology_corrected"].set_index("sn")
    delta = pd.DataFrame(
        {
            "sn": t0.index.astype(str),
            "shed_mw_as_built": t0["shed_mw"].values,
            "shed_mw_corrected": t1.reindex(t0.index)["shed_mw"].values,
            "delta_mw": t0["shed_mw"].values - t1.reindex(t0.index)["shed_mw"].values,
            "on_backbone_corrected": t1.reindex(t0.index)["on_backbone"].values,
        }
    )
    delta.to_csv(out / "problem_i_shedding_delta.csv", index=False)

    excluded = pd.DataFrame(_meta_list(cases["topology_corrected"], "excluded_captive"))
    excluded.to_csv(out / "problem_i_excluded_captive.csv", index=False)

    gens = pd.DataFrame(_meta_list(cases["topology_spatial_qa"], "gen_relocation"))
    gens.to_csv(out / "problem_i_gen_relocation.csv", index=False)

    loads = pd.DataFrame(_meta_list(cases["topology_spatial_qa"], "load_redistribution"))
    loads.to_csv(out / "problem_i_load_redistribution.csv", index=False)

    # Acceptance checks (fail the script if Case 1 did not actually fix the bug).
    shed0 = satellite_shed_mw(long_sn[long_sn["case"] == "as_built"])
    shed1 = satellite_shed_mw(long_sn[long_sn["case"] == "topology_corrected"])
    ic1 = interconnected_shed_mw(long_sn[long_sn["case"] == "topology_corrected"])
    c1 = _component_check(cases["topology_corrected"])
    n_sn1 = int(cases["topology_corrected"].sub_networks.shape[0])
    errors = []
    if not (700.0 <= shed0 <= 850.0):
        errors.append(f"Case 0 satellite shedding {shed0:.1f} MW is not ~775 MW")
    if ic1 > 30.0:
        errors.append(f"Case 1 interconnected shedding {ic1:.1f} MW exceeds 30 MW cap")
    if n_sn1 > 4:
        errors.append(f"Case 1 has {n_sn1} PyPSA sub-networks (expected ≤4: SN0+SN13+SN2+SN5)")
    if not c1.get("bus_223_on_backbone"):
        errors.append("bus 223 (SN6 Sokodé) not on backbone after Case 1")
    if not (c1.get("bus_254_on_backbone") and c1.get("bus_471_on_backbone")):
        errors.append("SN7 cluster (254/471) not on backbone after Case 1")
    if not c1.get("sn13_isolated"):
        errors.append("SN13 was tied to SN0")
    if errors:
        for e in errors:
            logger.error("ACCEPTANCE FAILED: %s", e)
        raise SystemExit("Problem I acceptance criteria failed:\n- " + "\n- ".join(errors))

    if not args.skip_nc:
        nc_path = out / "problem_i_topology_corrected.nc"
        try:
            cases["topology_corrected"].export_to_netcdf(str(nc_path))
            logger.info("Wrote %s (%.1f MB)", nc_path, nc_path.stat().st_size / 1e6)
        except Exception as exc:
            logger.warning("NetCDF export skipped: %s", exc)

    opf_note = (
        "Not run. Pass `--run-opf` to solve a min-shed DC OPF on the Case 1 graph "
        "(leaves `run_layer3_min_shed_opf.py` defaults untouched)."
    )
    if args.run_opf:
        opf_note = run_optional_opf(cases["topology_corrected"], cfg, out)

    write_markdown(out, cases, long_sn, ties, delta, excluded, gens, loads, opf_note)
    logger.info(
        "Case 0 satellite shed %.1f MW → Case 1 %.1f MW (interconnected-scope %.1f MW); "
        "sub-networks %d → %d. Outputs in %s",
        shed0,
        shed1,
        ic1,
        int(cases["as_built"].sub_networks.shape[0]),
        n_sn1,
        out,
    )
    print(f"Wrote problem I outputs to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
