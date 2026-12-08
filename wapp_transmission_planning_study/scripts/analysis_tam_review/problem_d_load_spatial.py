#!/usr/bin/env python3
"""
Problem D — Load spatial allocation (Master Plan vs PyPSA native).

Documents how demand is distributed across buses and countries.
"""

from __future__ import annotations

import pandas as pd
import yaml

from _common import OUT_DIR, REPO_ROOT, build_load_variant, ensure_out, write_md


def bus_load_table(n, label: str) -> pd.DataFrame:
    snap = n.snapshots[0]
    rows = []
    for lid in n.loads.index:
        bus = str(n.loads.at[lid, "bus"])
        mw = float(n.loads_t.p_set.loc[snap, lid])
        if mw <= 0:
            continue
        rows.append(
            {
                "case": label,
                "load_id": str(lid),
                "bus": bus,
                "country": str(n.buses.at[bus, "country"]),
                "v_nom_kv": float(n.buses.at[bus, "v_nom"]),
                "lat": float(n.buses.at[bus, "y"]),
                "lon": float(n.buses.at[bus, "x"]),
                "load_mw": mw,
            }
        )
    return pd.DataFrame(rows)


def country_summary(df: pd.DataFrame) -> pd.DataFrame:
    g = df.groupby(["case", "country"], as_index=False).agg(
        load_mw=("load_mw", "sum"),
        n_load_points=("load_mw", "count"),
        n_buses=("bus", "nunique"),
    )
    return g.sort_values(["case", "load_mw"], ascending=[True, False])


def within_country_shares(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (case, country), sub in df.groupby(["case", "country"]):
        total = sub["load_mw"].sum()
        if total <= 0:
            continue
        for _, r in sub.sort_values("load_mw", ascending=False).iterrows():
            rows.append(
                {
                    "case": case,
                    "country": country,
                    "bus": r["bus"],
                    "load_mw": r["load_mw"],
                    "share_of_country": r["load_mw"] / total,
                    "lat": r["lat"],
                    "lon": r["lon"],
                }
            )
    return pd.DataFrame(rows)


def masterplan_scaling_factors() -> pd.DataFrame:
    path = REPO_ROOT / "model_inputs_bundle" / "national_peak_mw.yaml"
    data = yaml.safe_load(path.read_text())
    peaks = data["peak_mw"]
    pypsa = build_load_variant("pypsa")
    snap = pypsa.snapshots[0]
    load = pypsa.loads_t.p_set.loc[snap]
    countries = pypsa.buses.loc[pypsa.loads.bus, "country"]
    before = load.groupby(countries).sum()
    rows = []
    for c, target in peaks.items():
        b = float(before.get(c, 0))
        rows.append(
            {
                "country": c,
                "pypsa_native_mw": round(b, 2),
                "masterplan_peak_mw": float(target),
                "scale_factor": round(float(target) / b, 4) if b > 0 else None,
            }
        )
    return pd.DataFrame(rows).sort_values("pypsa_native_mw", ascending=False)


def pypsa_earth_method_note() -> str:
    return """
## How PyPSA-Earth builds spatial load weights

From `WAPP_topology_and_load_verification.md` and PyPSA-Earth `build_demand_profiles.py`:

1. **Country totals** come from GEGIS SSP2-2.6 projections (`prediction_year: 2030`), not metered 2018 demand.
2. **Within-country distribution** uses GDP + population (`upsample()`), **not** electrification rate or grid access.
3. Low-access countries (Guinea-Bissau, Liberia, Guinea, Burkina, Mali) receive disproportionate nodal load.

## How Master Plan scaling works in our code (`demand.py`)

For each country `c`: `scale_factor = masterplan_peak[c] / pypsa_native_total[c]`, applied uniformly to **every load bus in that country**. Spatial **shares** are unchanged; only the national total moves.

## Tam's point on 16 GW current peak

Master Plan totals ~15.2 GW; PyPSA native ~29.8 GW. Neither is automatically "correct" — choice must be documented. Tam suggests ~16 GW operational peak may be a reasonable target; that sits between the two.
""".strip()


def main() -> int:
    out = ensure_out()
    mp = build_load_variant("masterplan")
    py = build_load_variant("pypsa")

    mp_bus = bus_load_table(mp, "masterplan")
    py_bus = bus_load_table(py, "pypsa")
    all_bus = pd.concat([mp_bus, py_bus], ignore_index=True)
    all_bus.to_csv(out / "problem_d_bus_loads.csv", index=False)

    csum = country_summary(all_bus)
    csum.to_csv(out / "problem_d_country_totals.csv", index=False)

    shares = within_country_shares(all_bus)
    shares.to_csv(out / "problem_d_within_country_shares.csv", index=False)

    factors = masterplan_scaling_factors()
    factors.to_csv(out / "problem_d_masterplan_scale_factors.csv", index=False)

    top_py = py_bus.sort_values("load_mw", ascending=False).head(25)
    top_mp = mp_bus.sort_values("load_mw", ascending=False).head(25)

    md = [
        pypsa_earth_method_note(),
        "",
        "## Country totals (MW)",
        "",
        csum.to_markdown(index=False),
        "",
        "## Master Plan scale factors vs PyPSA native",
        "",
        factors.to_markdown(index=False),
        "",
        "## Top 25 load buses — PyPSA native",
        "",
        top_py.to_markdown(index=False),
        "",
        "## Top 25 load buses — Master Plan scaled",
        "",
        top_mp.to_markdown(index=False),
        "",
        f"Full bus-level tables: `problem_d_bus_loads.csv`, `problem_d_within_country_shares.csv`",
    ]
    write_md(out / "PROBLEM_D_LOAD_SPATIAL.md", "Problem D — Load spatial allocation", "\n".join(md))
    print(f"Wrote problem D outputs to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
