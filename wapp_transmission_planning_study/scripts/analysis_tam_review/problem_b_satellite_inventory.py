#!/usr/bin/env python3
"""
Problem B — Detailed inventory of satellite sub-networks SN1–SN13.

Tam asked for country, buses, load, generation, voltage levels per satellite,
and whether 775 MW shedding reflects real isolation vs OSM/topology errors.
"""

from __future__ import annotations

import pandas as pd
import pypsa

from _common import OUT_DIR, build_primary_case, ensure_out, write_md
from src.island_audit import run_audit


def satellite_tables(n: pypsa.Network, audit: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    snap = n.snapshots[0]
    sat_summary = []
    bus_rows = []
    load_rows = []

    for r in audit:
        if r["sn"] == "0":
            continue
        sat_summary.append(
            {
                "sn": r["sn"],
                "handling_class": r["handling_class"],
                "disposition": r["disposition"],
                "countries": ";".join(f"{k}:{v}" for k, v in r["countries"].items()),
                "n_buses": r["n_buses"],
                "v_nom_kV": ";".join(str(v) for v in r["v_nom_kV"]),
                "load_mw": round(r["load_mw"], 2),
                "gen_mw": round(r["gen_mw"], 2),
                "stor_mw": round(r["stor_mw"], 2),
                "shed_mw": round(r["shed_mw"], 2),
                "n_lines_internal": r["n_lines_internal"],
                "n_lines_cross_sn0": r["n_lines_cross_sn0"],
                "nearest_sn0_bus": r["nearest_sn0_bus"],
                "nearest_sn0_km": r["nearest_sn0_km"],
                "centroid_lat": round(r["centroid_lat"], 4),
                "centroid_lon": round(r["centroid_lon"], 4),
            }
        )
        for b, info in r["bus_coords"].items():
            bus_rows.append(
                {
                    "sn": r["sn"],
                    "bus": b,
                    "country": info["country"],
                    "v_nom_kv": info["v_nom"],
                    "lat": info["lat"],
                    "lon": info["lon"],
                }
            )
        for lid, bus, mw in r["load_detail"]:
            load_rows.append({"sn": r["sn"], "load_id": lid, "bus": bus, "load_mw": round(mw, 3)})

    return (
        pd.DataFrame(sat_summary).sort_values("sn", key=lambda s: s.astype(int)),
        pd.DataFrame(bus_rows),
        pd.DataFrame(load_rows),
    )


def wapp_sync_context() -> str:
    return """
## WAPP synchronization context (from Tam's email + public reports)

- WAPP operates in synchronous **areas** (Zone A/B/C historically).
- Areas 2 and 3 synchronized in **2023**; Area 1 (Nigeria, Niger, parts of Benin/Togo) lagged.
- **November 2025:** WAPP operated all three areas synchronously during a regional test.

**Implication for PyPSA:** Electrical connectivity in the model is built from **OSM transmission lines**
embedded in `elec.nc`, not from WAPP operational sync status. A satellite sub-network means
**no graph path** through modelled lines/transformers to SN0 — not necessarily that the real country
is nationally isolated.

Satellites with large load and zero generation are the highest-priority topology review targets.
""".strip()


def main() -> int:
    out = ensure_out()
    n = build_primary_case()
    n.determine_network_topology()
    audit = run_audit(n)
    summary, buses, loads = satellite_tables(n, audit)

    summary.to_csv(out / "problem_b_satellite_summary.csv", index=False)
    buses.to_csv(out / "problem_b_satellite_buses.csv", index=False)
    loads.to_csv(out / "problem_b_satellite_loads.csv", index=False)

    shedding = summary[summary["shed_mw"] > 0.01]
    md = [
        wapp_sync_context(),
        "",
        f"**Total satellite load:** {summary['load_mw'].sum():.1f} MW",
        f"**Total satellite shedding:** {summary['shed_mw'].sum():.1f} MW",
        f"**Shedding satellites:** {len(shedding)}",
        "",
        "## Summary table (SN1–SN13)",
        "",
        summary.to_markdown(index=False),
        "",
        "## Shedding satellites only",
        "",
        shedding.to_markdown(index=False) if len(shedding) else "_None_",
        "",
        "## Cross-reference to documented WAPP corridors",
        "",
        "If a shedding satellite centroid lies near CLSG / OMVG / Coastal Backbone / North Core "
        "but has `n_lines_cross_sn0 = 0`, flag as **likely OSM or construction gap**.",
        "",
        "See `problem_b_satellite_buses.csv` and `problem_b_satellite_loads.csv` for full bus/load lists.",
    ]
    write_md(out / "PROBLEM_B_SATELLITE_INVENTORY.md", "Problem B — Satellite sub-network inventory", "\n".join(md))
    print(f"Wrote problem B outputs to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
