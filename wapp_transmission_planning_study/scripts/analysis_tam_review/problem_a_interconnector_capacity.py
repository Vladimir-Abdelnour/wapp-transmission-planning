#!/usr/bin/env python3
"""
Problem A — Validate num_parallel correction against Power Africa / TBI
West Africa Power Trade Outlook reported transfer capacities (Table 1, 2017).

Compares raw vs corrected s_nom for documented WAPP interconnectors.
Does NOT change the main pipeline.
"""

from __future__ import annotations

import pandas as pd

from _common import (
    OUT_DIR,
    border_lines_table,
    ensure_out,
    line_capacity_mw,
    load_corrected_uncorrected_pair,
    write_md,
)

# Power Africa / TBI West Africa Power Trade Outlook — Table 1 (2017 operational transfer)
# Source: Power Africa / Tony Blair Institute, West African Power Trade Outlook. The PDF is not in this repository.
REFERENCE_INTERCONNECTORS = [
    {
        "id": "GH-TG",
        "report_name": "Ghana – Togo",
        "reported_mw": 216,
        "report_voltage": "161 kV ×2 (Akosombo – Aflao)",
        "pair": "GH-TG",
        "v_nom_kv": 161.0,
        "aggregate": "sum",
        "notes": "Operational transfer capacity, not necessarily thermal MVA",
    },
    {
        "id": "CI-GH",
        "report_name": "Côte d'Ivoire – Ghana",
        "reported_mw": 280,
        "report_voltage": "225 kV (Riviera – Prestea)",
        "pair": "GH-CI",
        "v_nom_kv": 225.0,
        "candidate_line_ids": ["325"],
    },
    {
        "id": "CI-BF",
        "report_name": "Côte d'Ivoire – Burkina Faso",
        "reported_mw": 113,
        "report_voltage": "225 kV (Ferké – Kodeni)",
        "pair": "BF-CI",
        "v_nom_kv": 225.0,
    },
    {
        "id": "CI-ML",
        "report_name": "Côte d'Ivoire – Mali",
        "reported_mw": 80,
        "report_voltage": "225 kV (Ferké – Sikasso)",
        "pair": "CI-ML",
        "v_nom_kv": 225.0,
    },
    {
        "id": "ML-SN",
        "report_name": "Mali – Senegal",
        "reported_mw": 250,
        "report_voltage": "225 kV (Manantali – Matam)",
        "pair": "ML-SN",
        "v_nom_kv": 225.0,
    },
    {
        "id": "NG-NE",
        "report_name": "Nigeria – Niger",
        "reported_mw": 80,
        "report_voltage": "132 kV zone",
        "pair": "NE-NG",
        "v_nom_kv": 132.0,
    },
    {
        "id": "NG-BJ",
        "report_name": "Nigeria – Benin",
        "reported_mw": 210,
        "report_voltage": "330 kV (Ikeja West – Sakété)",
        "pair": "BJ-NG",
        "v_nom_kv": 330.0,
    },
    {
        "id": "GH-BF",
        "report_name": "Ghana – Burkina Faso",
        "reported_mw": 182,
        "report_voltage": "150 kV (inaugurated Oct 2018; outlook lists existing)",
        "pair": "BF-GH",
        "v_nom_kv": 225.0,
        "notes": "Outlook table lists 150 kV / 990 km / 182 MW — model may use 225 kV proxy",
    },
]


def line_row(raw, corrected, lid: str) -> dict | None:
    if lid not in raw.lines.index:
        return None
    r0, r1 = raw.lines.loc[lid], corrected.lines.loc[lid]
    return {
        "line_id": lid,
        "bus0": str(r0.bus0),
        "bus1": str(r1.bus1),
        "v_nom_kv": float(r0.v_nom),
        "length_km": float(r0.length),
        "num_parallel_before": float(r0.num_parallel),
        "num_parallel_after": float(r1.num_parallel),
        "s_nom_mva_before": float(r0.s_nom),
        "s_nom_mva_after": float(r1.s_nom),
        "approx_mw_before": line_capacity_mw(float(r0.s_nom)),
        "approx_mw_after": line_capacity_mw(float(r1.s_nom)),
        "line_type": str(r0.type),
    }


def summarise_pair(raw, corrected, pair: str, v_nom: float | None = None) -> pd.DataFrame:
    bl = border_lines_table(corrected)
    sub = bl[bl["pair"] == pair]
    if v_nom is not None:
        sub = sub[sub["v_nom_kv"] == v_nom]
    if sub.empty:
        return sub
    rows = []
    for lid in sub["line_id"]:
        lr = line_row(raw, corrected, lid)
        if lr:
            rows.append(lr)
    return pd.DataFrame(rows)


def main() -> int:
    out = ensure_out()
    raw, corrected, _ = load_corrected_uncorrected_pair()

    summary_rows = []
    detail_frames = []

    for ref in REFERENCE_INTERCONNECTORS:
        pair = ref["pair"]
        v = ref.get("v_nom_kv")
        lines_df = summarise_pair(raw, corrected, pair, v)

        # If specific line ids given, prefer those
        cids = ref.get("candidate_line_ids") or []
        if cids:
            picked = []
            for lid in cids:
                lr = line_row(raw, corrected, lid)
                if lr:
                    picked.append(lr)
            if picked:
                lines_df = pd.DataFrame(picked)

        # De-duplicate mirrored parallel representations (same endpoints + voltage)
        if not lines_df.empty and "bus0" in lines_df.columns:
            lines_df = lines_df.copy()
            lines_df["endpoints"] = lines_df.apply(
                lambda r: tuple(sorted([str(r.get("bus0", "")), str(r.get("bus1", ""))]))
                + (float(r["v_nom_kv"]),),
                axis=1,
            )
            lines_df = lines_df.drop_duplicates(subset=["endpoints"], keep="first")

        if lines_df.empty:
            summary_rows.append(
                {
                    **ref,
                    "n_model_lines": 0,
                    "model_mw_before_sum": None,
                    "model_mw_after_sum": None,
                    "ratio_after_to_reported": None,
                    "ratio_before_to_reported": None,
                    "verdict": "NO_MATCHING_LINE",
                }
            )
            continue

        before_sum = float(lines_df["approx_mw_before"].sum())
        after_sum = float(lines_df["approx_mw_after"].sum())
        reported = float(ref["reported_mw"])
        ratio_b = before_sum / reported
        ratio_a = after_sum / reported

        if 0.7 <= ratio_a <= 1.5:
            verdict = "CORRECTED_NEAR_REPORT"
        elif ratio_a > 1.5 and ratio_b > 2.0:
            verdict = "CORRECTION_REDUCES_OVERESTIMATE"
        elif ratio_a < 0.7:
            verdict = "CORRECTED_UNDER_REPORT"
        elif 0.7 <= ratio_b <= 1.5:
            verdict = "RAW_NEAR_REPORT"
        else:
            verdict = "REVIEW_MANUALLY"

        summary_rows.append(
            {
                "id": ref["id"],
                "report_name": ref["report_name"],
                "reported_mw": reported,
                "report_voltage": ref["report_voltage"],
                "n_model_lines": len(lines_df),
                "model_mw_before_sum": round(before_sum, 1),
                "model_mw_after_sum": round(after_sum, 1),
                "ratio_before_to_reported": round(ratio_b, 2),
                "ratio_after_to_reported": round(ratio_a, 2),
                "verdict": verdict,
                "notes": ref.get("notes", ""),
            }
        )
        tagged = lines_df.copy()
        tagged["interconnector_id"] = ref["id"]
        detail_frames.append(tagged)

    summary = pd.DataFrame(summary_rows)
    details = pd.concat(detail_frames, ignore_index=True) if detail_frames else pd.DataFrame()

    summary.to_csv(out / "problem_a_interconnector_summary.csv", index=False)
    details.to_csv(out / "problem_a_interconnector_lines.csv", index=False)

    # Global num_parallel stats
    np_stats = pd.DataFrame(
        [
            {
                "metric": "total_s_nom_mva",
                "before": float(raw.lines.s_nom.sum()),
                "after": float(corrected.lines.s_nom.sum()),
            },
            {
                "metric": "lines_with_num_parallel_3",
                "before": int((raw.lines.num_parallel == 3).sum()),
                "after": int((corrected.lines.num_parallel == 3).sum()),
            },
            {
                "metric": "lines_with_num_parallel_6",
                "before": int((raw.lines.num_parallel == 6).sum()),
                "after": int((corrected.lines.num_parallel == 6).sum()),
            },
        ]
    )
    np_stats.to_csv(out / "problem_a_global_num_parallel_stats.csv", index=False)

    md_lines = [
        "Tam asked whether blanket `num_parallel` 3→1 / 6→2 underestimates capacity.",
        "This script compares **model thermal limits** (s_nom × 0.95) to **reported operational transfer MW** "
        "from the Power Africa / TBI *West Africa Power Trade Outlook* (Table 1, 2017).",
        "",
        "**Important:** reported MW is often an operational/commercial transfer limit, not conductor MVA. "
        "Voltage level alone does not determine transfer capability (Tam's point is valid).",
        "",
        "## Global correction impact",
        "",
        np_stats.to_markdown(index=False),
        "",
        "## Per-interconnector summary",
        "",
        summary.to_markdown(index=False),
        "",
        "## Interpretation guide",
        "",
        "- `CORRECTED_NEAR_REPORT` — after correction, model ≈ reported MW (within ~±50%).",
        "- `RAW_NEAR_REPORT` — uncorrected OSM num_parallel already near reported MW.",
        "- `CORRECTION_REDUCES_OVERESTIMATE` — correction moves model closer to reported MW from above.",
        "- `CORRECTED_UNDER_REPORT` — after correction, model thermal limit below reported transfer.",
        "",
        "Next step: OSM `circuits`/`cables` spot-check on flagged lines (see `num_parallel_osm_check.csv`).",
    ]
    write_md(out / "PROBLEM_A_INTERCONNECTOR_CAPACITY.md", "Problem A — Interconnector capacity validation", "\n".join(md_lines))
    print(f"Wrote problem A outputs to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
