#!/usr/bin/env python3
"""Hydrate Problem D country sanity table and focus-bus load cases (D0/D1/D2)."""

from __future__ import annotations

import pandas as pd

from _common import OUT_DIR, RESEARCH_DIR, ensure_out, write_md
D2_FACTOR = 16.0 / 15.2

EXTERNAL_PEAKS = {
    "BJ": ("", "", ""),
    "BF": ("", "", "Supplied D1/D0 ~0.11 — native allocation likely high vs Master Plan"),
    "CI": ("", "", ""),
    "GM": ("", "", ""),
    "GH": ("", "", ""),
    "GN": (829.0, "https://edg.com.gn/wp-content/uploads/2025/07/2024_Rapport-Annuel-A4.pdf", "EDG max peak Nov 2024; D1/D0 ~0.10"),
    "GW": (24.0, "https://documents1.worldbank.org/curated/en/099648212012363315/pdf/IDU178756441176ad143af18dbe1a2eb6ca2b3ef.pdf", "Served peak ~23-25 MW; D1/D0 ~0.03 (~32× native/MP)"),
    "LR": (100.0, "https://www.lerc.gov.lr/pg_img/LERC_Annual_Report_2024_Final.pdf", "LEC 94 + JEP 5.5 + TEC 0.05 MW (2024); D1/D0 ~0.05"),
    "ML": ("", "", "Supplied D1/D0 ~0.19 — review native allocation"),
    "NE": ("", "", ""),
    "NG": (5801.84, "https://www.tcnnews.ng/2025/04/tcn-records-peak-transmission-of.html", "TCN transmitted peak Mar 2025 — served grid floor, not 2030 latent"),
    "SL": ("", "", ""),
    "SN": ("", "", ""),
    "TG": ("", "", ""),
}

FOCUS_BUSES = {
    102: ("Iseyin 132/33 kV", "NG", "Orphan/satellite load concentration — topology corrected in Problem I"),
    336: ("Amuwo-Odofin / Ojo Lagos", "NG", "Single-bus urban load concentration — redistributed in Problem I Case 2"),
}


def main() -> int:
    out = ensure_out()
    sf_path = out / "problem_d_masterplan_scale_factors.csv"
    loads_path = out / "problem_d_bus_loads.csv"
    if not sf_path.exists() or not loads_path.exists():
        raise SystemExit("Run problem_d_load_spatial.py first")

    sf = pd.read_csv(sf_path)
    loads = pd.read_csv(loads_path)

    country_rows = []
    for _, row in sf.iterrows():
        c = str(row["country"])
        ext_mw, ext_url, ext_flag = EXTERNAL_PEAKS.get(c, ("", "", ""))
        d0 = float(row["pypsa_native_mw"])
        d1 = float(row["masterplan_peak_mw"])
        ratio = float(row["scale_factor"]) if pd.notna(row.get("scale_factor")) else None
        flag = ext_flag
        if ratio is not None and ratio < 0.15:
            flag = (flag + "; " if flag else "") + f"SEVERE D1/D0 scale-down {ratio:.3f}"
        elif ratio is not None and ratio < 0.5:
            flag = (flag + "; " if flag else "") + f"CHECK D1/D0 scale-down {ratio:.3f}"
        country_rows.append(
            {
                "country": c,
                "pypsa_native_mw_d0": round(d0, 2),
                "masterplan_mw_d1": round(d1, 2),
                "scale_factor_d1_over_d0": round(ratio, 4) if ratio is not None else "",
                "external_peak_mw_if_found": ext_mw,
                "external_source": ext_url,
                "flag": flag.strip("; "),
            }
        )
    country_df = pd.DataFrame(country_rows)
    country_df.to_csv(out / "problem_d_country_sanity_check.csv", index=False)

    # Top-5 countries by D0 and D1
    top_d0 = country_df.nlargest(5, "pypsa_native_mw_d0")[["country", "pypsa_native_mw_d0"]]
    top_d1 = country_df.nlargest(5, "masterplan_mw_d1")[["country", "masterplan_mw_d1"]]

    focus_rows = []
    for bus_id, (label, country, note) in FOCUS_BUSES.items():
        sub = loads[loads["bus"].astype(int) == bus_id]
        d0 = float(sub.loc[sub["case"] == "pypsa", "load_mw"].iloc[0])
        d1 = float(sub.loc[sub["case"] == "masterplan", "load_mw"].iloc[0])
        d2 = d1 * D2_FACTOR
        focus_rows.append(
            {
                "bus": bus_id,
                "label": label,
                "country": country,
                "load_mw_d0_pypsa": round(d0, 2),
                "load_mw_d1_masterplan": round(d1, 2),
                "load_mw_d2_operational_16gw": round(d2, 2),
                "d2_method": f"D1 × {D2_FACTOR:.6f} (16.0/15.2 WAPP operational anchor)",
                "notes": note,
            }
        )
    focus_df = pd.DataFrame(focus_rows)
    focus_df.to_csv(out / "problem_d_focus_bus_load_cases.csv", index=False)

    # Copy research markdown
    for name in ("PROBLEM_D_LOAD_CASE_RESEARCH.md", "problem_d_load_case_comparison.csv", "problem_d_peak_demand_sources.csv"):
        src = RESEARCH_DIR / name
        if src.exists():
            (out / name).write_text(src.read_text(encoding="utf-8"), encoding="utf-8")

    md = [
        "## Country totals",
        "",
        f"- **D0 (PyPSA native):** {country_df['pypsa_native_mw_d0'].sum():,.1f} MW",
        f"- **D1 (Master Plan):** {country_df['masterplan_mw_d1'].sum():,.1f} MW",
        f"- **D2 (provisional):** {country_df['masterplan_mw_d1'].sum() * D2_FACTOR:,.1f} MW (= D1 × {D2_FACTOR:.4f})",
        "",
        "## Top 5 countries by D0 (PyPSA native)",
        "",
        top_d0.to_markdown(index=False),
        "",
        "## Top 5 countries by D1 (Master Plan)",
        "",
        top_d1.to_markdown(index=False),
        "",
        "## Focus buses (spatial QA)",
        "",
        focus_df.to_markdown(index=False),
        "",
        "See `PROBLEM_D_LOAD_CASE_RESEARCH.md` for case definitions and external sources.",
    ]
    write_md(out / "PROBLEM_D_LOAD_CASE_HYDRATE.md", "Problem D — Hydrated load case comparison", "\n".join(md))
    print(f"Wrote hydrated Problem D tables to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
