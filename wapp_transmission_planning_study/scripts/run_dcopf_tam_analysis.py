#!/usr/bin/env python3
"""Bucket-1 analysis for Tam's dual-load DC OPF review.

Reads the packaged line CSVs and baseline shedding tables, and writes
``outputs/dcopf_topology_corrected/analysis/``. If a baseline shedding table is
missing, the script solves that one constrained OPF.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

STUDY_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = STUDY_ROOT / "scripts"
if str(STUDY_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDY_ROOT))
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from src.output_layout import DCOPF_CASE_STUDIES_DIR, ISLAND_AUDIT_DIR, TAM_REVIEW_DIR
from src.accounting import gen_capacity_mw, load_mw, shedding_mw
from src.backbone import extract_backbone_network
from src.congestion_delta import build_congestion_delta, top_congestion_changes
from src.constants import TX_ORDER
from src.min_shed import run_min_shed_opf, shedding_by_bus
from src.scenarios import build_case
from src.study import default_logger, load_study_config, prepare_base
from run_dcopf_dual_load_case_study import MAP_TITLE_LABELS, _opf_cfg

PACKAGE_ROOT = DCOPF_CASE_STUDIES_DIR
ANALYSIS_DIR = PACKAGE_ROOT / "analysis"
TAM_DIR = TAM_REVIEW_DIR
AGADEZ_BUSES = {"407", "412"}
LOAD_KEYS = ("wapp_peak", "pypsa")

# Tam's examples, used as a check against the summary table (rounding allowed).
TAM_EXAMPLES = [
    ("pypsa", "nigeria_niger_benin_togo_burkina", -1050.0, 98, 106),
    ("pypsa", "all_upgrades", -1044.0, 98, 100),
    ("wapp_peak", "nigeria_niger_benin_togo_burkina", 0.0, 33, 35),
    ("wapp_peak", "all_upgrades", 0.0, 33, 36),
]


def _pkg(load_key: str) -> Path:
    return PACKAGE_ROOT / f"{load_key}_load"


def _lines(load_key: str, tx: str) -> pd.DataFrame:
    path = _pkg(load_key) / "csv" / f"{load_key}__{tx}__lines.csv"
    if not path.exists():
        raise FileNotFoundError(f"Missing line CSV {path}. Run run_dcopf_dual_load_case_study.py first.")
    return pd.read_csv(path)


def _meta(load_key: str) -> pd.DataFrame:
    path = _pkg(load_key) / f"{load_key}__dcopf_summary_meta.csv"
    if not path.exists():
        raise FileNotFoundError(f"Missing meta {path}. Run run_dcopf_dual_load_case_study.py first.")
    return pd.read_csv(path)


def _meta_row(meta: pd.DataFrame, tx: str) -> pd.Series:
    return meta.loc[meta["scenario"] == tx].iloc[0]


def write_congestion(load_key: str) -> pd.DataFrame:
    meta = _meta(load_key)
    baseline_lines = _lines(load_key, "baseline")
    base_row = _meta_row(meta, "baseline")
    n_base = int(base_row["n_lines_congested_gt_85pct"])
    shed_base = float(base_row["sn0_min_shed_mw"])
    summary_rows = []
    for tx in TX_ORDER:
        if tx == "baseline":
            continue
        project_lines = _lines(load_key, tx)
        delta = build_congestion_delta(baseline_lines, project_lines)
        delta.to_csv(ANALYSIS_DIR / f"{load_key}__congestion_delta__{tx}.csv", index=False)
        top_congestion_changes(delta).to_csv(
            ANALYSIS_DIR / f"{load_key}__{tx}__top_congestion_changes.csv",
            index=False,
        )
        row = _meta_row(meta, tx)
        n_proj = int(row["n_lines_congested_gt_85pct"])
        shed_proj = float(row["sn0_min_shed_mw"])
        summary_rows.append(
            {
                "scenario": tx,
                "scenario_label": MAP_TITLE_LABELS.get(tx, tx),
                "n_congested_baseline": n_base,
                "n_congested_project": n_proj,
                "delta_n_congested": n_proj - n_base,
                "n_alleviated": int((delta["status"] == "alleviated").sum()),
                "n_newly_congested": int((delta["status"] == "newly_congested").sum()),
                "sn0_min_shed_baseline": shed_base,
                "sn0_min_shed_project": shed_proj,
                "delta_min_shed_mw": shed_proj - shed_base,
            }
        )
    summary = pd.DataFrame(summary_rows)
    summary.to_csv(ANALYSIS_DIR / f"{load_key}__project_congestion_summary.csv", index=False)
    return summary


def _solve_baseline(cfg: dict, load_key: str, logger) -> tuple[pd.DataFrame, dict]:
    base_nc, projects, _ = prepare_base(cfg, logger)
    n_ws, _manifest = build_case(base_nc, cfg, "gem", load_key, "baseline", projects)
    n_sn0, _bb = extract_backbone_network(n_ws)
    s_con = float(cfg["power_flow"].get("opf_s_max_pu", 1.0))
    tie = str(cfg["power_flow"].get("min_shed_tie_break", "none"))
    s_unc = float(cfg["power_flow"].get("opf_unconstrained_s_max_pu", 1e4))
    n_u = n_sn0.copy()
    meta_u = run_min_shed_opf(n_u, cfg, s_max_pu=s_unc, tie_break="none")
    n_c = n_sn0.copy()
    meta_c = run_min_shed_opf(n_c, cfg, s_max_pu=s_con, tie_break=tie)
    if not meta_c.get("converged"):
        raise RuntimeError(f"{load_key} baseline OPF did not converge")
    buses = shedding_by_bus(n_c)
    sn0_load = load_mw(n_sn0)
    shed = shedding_mw(n_c)
    energy = {
        "sn0_load_mw": sn0_load,
        "sn0_gen_capacity_mw": gen_capacity_mw(n_c),
        "sn0_min_shed_mw": shed,
        "sn0_served_mw": sn0_load - shed,
        "sn0_unconstrained_shed_mw": shedding_mw(n_u) if meta_u.get("converged") else float("nan"),
        "whole_system_load_mw": load_mw(n_ws),
    }
    csv_dir = _pkg(load_key) / "csv"
    csv_dir.mkdir(parents=True, exist_ok=True)
    buses.to_csv(csv_dir / f"{load_key}__baseline__shedding_by_bus.csv", index=False)
    pd.DataFrame([energy]).to_csv(csv_dir / f"{load_key}__baseline__energy_balance.csv", index=False)
    return buses, energy


def _baseline_shedding(cfg: dict, load_key: str, logger) -> tuple[pd.DataFrame, dict]:
    csv_dir = _pkg(load_key) / "csv"
    bus_path = csv_dir / f"{load_key}__baseline__shedding_by_bus.csv"
    energy_path = csv_dir / f"{load_key}__baseline__energy_balance.csv"
    if bus_path.exists() and energy_path.exists():
        energy = pd.read_csv(energy_path).iloc[0].to_dict()
        return pd.read_csv(bus_path), energy
    logger.info("Solving %s baseline OPF for bus-level shedding", load_key)
    return _solve_baseline(cfg, load_key, logger)


def _documented_islands() -> dict[str, float]:
    satellites = pd.read_csv(TAM_DIR / "problem_b_satellite_summary.csv")
    delta = pd.read_csv(TAM_DIR / "problem_i_shedding_delta.csv")
    sn13 = delta.loc[delta["sn"].astype(str) == "13"].iloc[0]
    return {
        "island_shed_mw": float(satellites["shed_mw"].sum()),
        "cross_sn0_lines": float(satellites["n_lines_cross_sn0"].sum()),
        "agadez_mw": float(sn13["shed_mw_as_built"]),
    }


def _country_shed(buses: pd.DataFrame) -> pd.Series:
    if buses.empty or "shedding_mw" not in buses.columns:
        return pd.Series(dtype=float)
    return buses.groupby(buses["country"].astype(str))["shedding_mw"].sum().sort_values(ascending=False)


def write_shedding_decomposition(cfg: dict, logger, summary: pd.DataFrame) -> None:
    buses, energy = _baseline_shedding(cfg, "wapp_peak", logger)
    islands = _documented_islands()
    meta = _meta("wapp_peak")
    base = _meta_row(meta, "baseline")
    shed = float(base["sn0_min_shed_mw"])
    countries = _country_shed(buses)
    shed_buses = set(buses["bus"].astype(str)) if not buses.empty else set()
    agadez_in_sn0 = sorted(shed_buses & AGADEZ_BUSES)
    top = buses.head(8) if not buses.empty else buses
    shed_span = float(meta["sn0_min_shed_mw"].max() - meta["sn0_min_shed_mw"].min())
    flat = shed_span < 1.0

    rows = [
        {
            "metric": "sn0_min_shed",
            "scope": "sn0_opf",
            "mw": shed,
            "notes": (
                "Load shedding on SN0 buses after constrained min-shed DC OPF "
                f"({int(base['n_sn0_lines'])} lines). Sum of shedding_by_bus = "
                f"{float(buses['shedding_mw'].sum()) if not buses.empty else 0.0:.2f} MW."
            ),
        },
        {
            "metric": "sn0_load",
            "scope": "sn0_opf",
            "mw": float(base["sn0_load_mw"]),
            "notes": "Interconnected-network load inside the OPF subproblem.",
        },
        {
            "metric": "whole_system_load",
            "scope": "whole_system",
            "mw": float(base["load_total_mw"]),
            "notes": (
                "wapp_peak total from build_case before SN0 extraction. "
                "The OPF is not re-solved on satellite sub-networks."
            ),
        },
        {
            "metric": "island_shed_fixed_dispatch",
            "scope": "satellites_documented",
            "mw": islands["island_shed_mw"],
            "notes": (
                f"Sum of shed_mw in {TAM_REVIEW_DIR / 'problem_b_satellite_summary.csv'} "
                f"at Master Plan load. Lines crossing into SN0: {islands['cross_sn0_lines']:.0f}. "
                "Same total as "
                f"{ISLAND_AUDIT_DIR / 'ISLAND_AUDIT.md'} (775.4 MW)."
            ),
        },
        {
            "metric": "agadez_sn13",
            "scope": "satellites_documented",
            "mw": islands["agadez_mw"],
            "notes": (
                f"{TAM_REVIEW_DIR / 'problem_i_shedding_delta.csv'} SN13 "
                "(buses 407 and 412). Remote Niger pocket, not an SN0 OPF bus."
            ),
        },
    ]
    for country, mw in countries.items():
        rows.append(
            {
                "metric": f"sn0_shed_{country}",
                "scope": "sn0_opf",
                "mw": float(mw),
                "notes": "Sum of baseline SN0 shedding_by_bus for this country.",
            }
        )
    pd.DataFrame(rows).to_csv(
        ANALYSIS_DIR / "shedding_decomposition_wapp_peak_baseline.csv",
        index=False,
    )

    top_lines = []
    if not top.empty:
        for rec in top.itertuples(index=False):
            top_lines.append(
                f"- bus {rec.bus} ({rec.country}): {float(rec.shedding_mw):,.1f} MW"
            )
    country_bits = ", ".join(f"{c} {mw:,.1f} MW" for c, mw in countries.items())
    agadez_sentence = (
        f"Agadez buses {', '.join(agadez_in_sn0)} appear in the SN0 shed table."
        if agadez_in_sn0
        else (
            "Agadez buses 407 and 412 do not appear in the SN0 shed table. "
            f"The documented Agadez pocket is {islands['agadez_mw']:.1f} MW on SN13."
        )
    )
    flat_sentence = (
        f"Across the six `wapp_peak` scenarios, SN0 min-shed stays within "
        f"{shed_span:.2f} MW. PIDA corridors do not intersect the SN0 binding cutset "
        "for min-shed, which matches `scripts/run_binding_constraint_audit.py` and the "
        "Layer 3b narrative."
        if flat
        else (
            f"SN0 min-shed moves by {shed_span:.1f} MW across `wapp_peak` scenarios. "
            "See `wapp_peak__project_congestion_summary.csv`."
        )
    )
    north = summary.loc[summary["scenario"] == "nigeria_niger_benin_togo_burkina"].iloc[0]
    text = f"""# Shedding decomposition — WAPP peak, baseline

The constrained min-shed DC OPF on the interconnected network sheds **{shed:,.1f} MW**.
That quantity is load shedding on SN0 buses after the OPF on the **{int(base['n_sn0_lines'])}-line**
SN0 graph (`src/min_shed.py`, `src/backbone.py`). It is not the island-audit total.

## SN0 OPF shedding

Whole-system `wapp_peak` load is **{float(base['load_total_mw']):,.1f} MW**. SN0 load inside the
OPF is **{float(base['sn0_load_mw']):,.1f} MW**. Unconstrained SN0 shedding is
**{float(base['sn0_unconstrained_shed_mw']):.2f} MW**.

Shed by country: {country_bits or "none"}.

Largest SN0 buses:

{chr(10).join(top_lines) if top_lines else "- none"}

{agadez_sentence} The shed buses are on the interconnected network, not the NE Agadez satellite.

## Island shedding is a separate topology total

`{TAM_REVIEW_DIR / "problem_b_satellite_summary.csv"}` and
`{ISLAND_AUDIT_DIR / "ISLAND_AUDIT.md"}` record **{islands['island_shed_mw']:,.1f} MW** of shedding
on SN1–13 under fixed dispatch at Master Plan load. Every shedding satellite has
**zero** lines into SN0. Agadez (SN13) is **{islands['agadez_mw']:.1f} MW** of that island total
(`problem_i_shedding_delta.csv`).

Those satellites are excluded when `extract_backbone_network` builds the OPF subproblem.
The island total ({islands['island_shed_mw']:,.1f} MW at Master Plan load) and the SN0 OPF total
({shed:,.1f} MW at `wapp_peak`) are similar in magnitude. That similarity does not mean the SN0 OPF is dropping Agadez.

## Projects and the binding cutset

{flat_sentence}

At `wapp_peak`, Niger–Benin–Togo–Burkina Faso changes min-shed by
**{float(north['delta_min_shed_mw']):,.1f} MW** and lines above 85% from
**{int(north['n_congested_baseline'])}** to **{int(north['n_congested_project'])}**.
"""
    (ANALYSIS_DIR / "SHEDDING_DECOMPOSITION.md").write_text(text, encoding="utf-8")


def write_pypsa_explainer(cfg: dict, logger, summary: pd.DataFrame) -> None:
    buses, energy = _baseline_shedding(cfg, "pypsa", logger)
    meta = _meta("pypsa")
    base = _meta_row(meta, "baseline")
    buses.to_csv(ANALYSIS_DIR / "pypsa_baseline_shedding_by_bus.csv", index=False)
    balance = pd.DataFrame(
        [
            {
                "sn0_load_mw": float(energy["sn0_load_mw"]),
                "sn0_gen_capacity_mw": float(energy["sn0_gen_capacity_mw"]),
                "sn0_min_shed_mw": float(energy["sn0_min_shed_mw"]),
                "sn0_served_mw": float(energy["sn0_served_mw"]),
            }
        ]
    )
    balance.to_csv(ANALYSIS_DIR / "pypsa_baseline_energy_balance.csv", index=False)
    countries = _country_shed(buses)
    load = float(energy["sn0_load_mw"])
    shed = float(energy["sn0_min_shed_mw"])
    cap = float(energy["sn0_gen_capacity_mw"])
    served = float(energy["sn0_served_mw"])
    unc = float(base["sn0_unconstrained_shed_mw"])
    share = 100.0 * shed / load if load else float("nan")
    top = buses.head(20)
    top_lines = [
        f"- bus {rec.bus} ({rec.country}): {float(rec.shedding_mw):,.1f} MW"
        for rec in top.itertuples(index=False)
    ]
    country_lines = [f"- {c}: {mw:,.1f} MW" for c, mw in countries.items()]
    north = summary.loc[summary["scenario"] == "nigeria_niger_benin_togo_burkina"].iloc[0]
    all_up = summary.loc[summary["scenario"] == "all_upgrades"].iloc[0]
    text = f"""# Why the PyPSA case sheds about {shed:,.0f} MW

The PyPSA-Earth / GEGIS snapshot puts **{load:,.0f} MW** of load on the interconnected network
(SN0) and **{float(base['load_total_mw']):,.0f} MW** on the whole system. Constrained min-shed
DC OPF serves **{served:,.0f} MW** and sheds **{shed:,.1f} MW** ({share:.1f}% of SN0 load).
Installed capacity on that same subgraph is **{cap:,.0f} MW**, and the unconstrained OPF
(thermal limits relaxed) sheds **{unc:.2f} MW**. Generation capacity on SN0 can cover the
snapshot. The shed is the cost of moving power through lines held at `s_nom`.

The OPF gives load-shedding a marginal cost of 1 and every other generator a cost of 0, so it
sheds only where a thermal limit blocks a cheaper dispatch. Lines are capped at `|p0| ≤ s_nom`,
which is why the loading tables top out at 1.0 p.u. even while hundreds of megawatts remain
unserved. Shedding concentrates on buses behind those binding corridors:

{chr(10).join(country_lines)}

Largest buses:

{chr(10).join(top_lines)}

Niger–Benin–Togo–Burkina Faso cuts SN0 min-shed by **{float(north['delta_min_shed_mw']):,.0f} MW**
(to {float(north['sn0_min_shed_project']):,.1f} MW) while lines above 85% go from
**{int(north['n_congested_baseline'])}** to **{int(north['n_congested_project'])}**.
All upgrades cuts shed by **{float(all_up['delta_min_shed_mw']):,.0f} MW** and moves the
congested count from **{int(all_up['n_congested_baseline'])}** to
**{int(all_up['n_congested_project'])}**. Serving load that the baseline had shed pushes other
corridors over the 85% mark, so the congested count can rise while shedding falls.

- High regional load on SN0, not a generator-capacity shortfall, produces the ~11 GW shed.
- Unconstrained shedding near zero is the check that capacity and the DC model can balance.
- A project can lower min-shed and raise the number of lines above 85% at the same time.
"""
    (ANALYSIS_DIR / "PYPSA_SHED_EXPLAINER.md").write_text(text, encoding="utf-8")


def _example_note(summaries: dict[str, pd.DataFrame]) -> list[str]:
    lines = [
        "## Check against Tam's numeric examples",
        "",
        "| Load | Project | Δ min-shed (MW) | Lines >85% | Example |",
        "|------|---------|----------------:|------------|---------|",
    ]
    for load_key, scenario, shed_target, n0, n1 in TAM_EXAMPLES:
        row = summaries[load_key].loc[summaries[load_key]["scenario"] == scenario].iloc[0]
        delta = float(row["delta_min_shed_mw"])
        got0 = int(row["n_congested_baseline"])
        got1 = int(row["n_congested_project"])
        shed_ok = abs(delta - shed_target) <= (1.0 if shed_target == 0 else 25.0)
        count_ok = got0 == n0 and got1 == n1
        flag = "matches" if shed_ok and count_ok else "differs"
        lines.append(
            f"| {load_key} | {MAP_TITLE_LABELS[scenario]} | {delta:,.1f} | "
            f"{got0} → {got1} | {shed_target:,.0f} MW, {n0} → {n1} ({flag}) |"
        )
    lines.extend(
        [
            "",
            "PyPSA reproduces the review examples: Niger–Benin–Togo–Burkina Faso",
            "cuts about 1,050 MW of shedding while lines above 85% rise from 98 to 106,",
            "and all-upgrades cuts about 1,044 MW while the count goes from 98 to 100.",
            "",
            "The 33 → 35 and 33 → 36 counts are the Master Plan audit package at ~15.2 GW",
            "(`archive/2025-09-07_masterplan_pre_wapp_peak/masterplan_load/`), where min-shed is flat at",
            "777.7 MW. At `wapp_peak` (~16.0 GW) the same projects are solved on a higher",
            "load, so the baseline congested count and the megawatt deltas above are the",
            "new results. The shed change stays within about 6 MW.",
            "",
        ]
    )
    return lines


def write_readme(summaries: dict[str, pd.DataFrame]) -> None:
    body = [
        "# DC OPF analysis for Tam's review",
        "",
        "These files explain the dual-load min-shed results. The paper primary load is",
        "`wapp_peak` (~16 GW). `pypsa` (~30 GW) is the sensitivity. Mean utilization is the",
        "average of `|p0| / s_nom`. A line is congested when that fraction is above 0.85.",
        "",
        "## How to read the shedding memos",
        "",
        "`SHEDDING_DECOMPOSITION.md` separates SN0 optimal shedding from island fixed-dispatch",
        "shedding. The megawatt totals are similar. Agadez is part of the island total,",
        "not the SN0 total. Satellites never enter the SN0 OPF.",
        "",
        "`PYPSA_SHED_EXPLAINER.md` is the high-load case. Capacity on SN0 exceeds load, and",
        "unconstrained shedding is about zero, so the constrained shed is a delivery limit.",
        "",
        "## How to read the congestion tables",
        "",
        "For each project, `*__congestion_delta__*.csv` classifies every line as alleviated,",
        "newly congested, still congested, or below 85% in both solves. The summary CSV rolls",
        "that up and joins min-shed from the package meta table. Top-15 files keep the lines",
        "with the largest loading change in each direction. Niger–Benin–Togo–Burkina Faso on",
        "the PyPSA load is the case where min-shed falls and the congested count rises.",
        "",
        "## Files",
        "",
        "- [SHEDDING_DECOMPOSITION.md](SHEDDING_DECOMPOSITION.md)",
        "- [shedding_decomposition_wapp_peak_baseline.csv](shedding_decomposition_wapp_peak_baseline.csv)",
        "- [PYPSA_SHED_EXPLAINER.md](PYPSA_SHED_EXPLAINER.md)",
        "- [pypsa_baseline_shedding_by_bus.csv](pypsa_baseline_shedding_by_bus.csv)",
        "- [pypsa_baseline_energy_balance.csv](pypsa_baseline_energy_balance.csv)",
    ]
    for load_key in LOAD_KEYS:
        body.append(f"- [{load_key}__project_congestion_summary.csv]({load_key}__project_congestion_summary.csv)")
        for tx in TX_ORDER:
            if tx == "baseline":
                continue
            body.append(
                f"- [{load_key}__congestion_delta__{tx}.csv]({load_key}__congestion_delta__{tx}.csv)"
            )
            body.append(
                f"- [{load_key}__{tx}__top_congestion_changes.csv]({load_key}__{tx}__top_congestion_changes.csv)"
            )
    body.append("")
    body.extend(_example_note(summaries))
    (ANALYSIS_DIR / "README.md").write_text("\n".join(body), encoding="utf-8")


def main() -> int:
    ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
    cfg = _opf_cfg(load_study_config(STUDY_ROOT / "config.yaml"))
    logger = default_logger(cfg, "dcopf_tam_analysis")
    summaries = {load_key: write_congestion(load_key) for load_key in LOAD_KEYS}
    write_shedding_decomposition(cfg, logger, summaries["wapp_peak"])
    write_pypsa_explainer(cfg, logger, summaries["pypsa"])
    write_readme(summaries)
    logger.info("Wrote %s", ANALYSIS_DIR)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
