#!/usr/bin/env python3
"""
Problem F — Spatial map of transmission, load, and generation.

Tam requested a map with marker size ∝ MW, SN0 vs satellites distinguished.
Outputs PNG + GeoJSON layers for external GIS.
"""

from __future__ import annotations

import json

import matplotlib.pyplot as plt
import pandas as pd

from _common import OUT_DIR, build_primary_case, ensure_out, write_md


def sn_color(sn: str) -> str:
    return "#2166ac" if str(sn) == "0" else "#d6604d"


def main() -> int:
    out = ensure_out()
    n = build_primary_case()
    n.determine_network_topology()
    snap = n.snapshots[0]

    # --- GeoJSON-style exports ---
    line_features = []
    for lid, row in n.lines.iterrows():
        b0, b1 = str(row.bus0), str(row.bus1)
        line_features.append(
            {
                "type": "Feature",
                "properties": {
                    "line_id": str(lid),
                    "v_nom_kv": float(row.v_nom),
                    "s_nom_mva": float(row.s_nom),
                    "sn0_only": str(n.buses.at[b0, "sub_network"]) == "0"
                    and str(n.buses.at[b1, "sub_network"]) == "0",
                },
                "geometry": {
                    "type": "LineString",
                    "coordinates": [
                        [float(n.buses.at[b0, "x"]), float(n.buses.at[b0, "y"])],
                        [float(n.buses.at[b1, "x"]), float(n.buses.at[b1, "y"])],
                    ],
                },
            }
        )

    load_pts = []
    for lid in n.loads.index:
        bus = str(n.loads.at[lid, "bus"])
        mw = float(n.loads_t.p_set.loc[snap, lid])
        if mw <= 0:
            continue
        load_pts.append(
            {
                "type": "Feature",
                "properties": {
                    "load_id": str(lid),
                    "load_mw": mw,
                    "country": str(n.buses.at[bus, "country"]),
                    "sub_network": str(n.buses.at[bus, "sub_network"]),
                },
                "geometry": {
                    "type": "Point",
                    "coordinates": [float(n.buses.at[bus, "x"]), float(n.buses.at[bus, "y"])],
                },
            }
        )

    gen_pts = []
    for gid in n.generators.index:
        if str(gid).startswith("load_shedding"):
            continue
        bus = str(n.generators.at[gid, "bus"])
        mw = float(n.generators.at[gid, "p_nom"])
        gen_pts.append(
            {
                "type": "Feature",
                "properties": {
                    "generator": str(gid),
                    "p_nom_mw": mw,
                    "carrier": str(n.generators.at[gid, "carrier"]),
                    "country": str(n.buses.at[bus, "country"]),
                    "sub_network": str(n.buses.at[bus, "sub_network"]),
                },
                "geometry": {
                    "type": "Point",
                    "coordinates": [float(n.buses.at[bus, "x"]), float(n.buses.at[bus, "y"])],
                },
            }
        )

    for name, feats in [
        ("problem_f_lines.geojson", line_features),
        ("problem_f_loads.geojson", load_pts),
        ("problem_f_generators.geojson", gen_pts),
    ]:
        (out / name).write_text(
            json.dumps({"type": "FeatureCollection", "features": feats}, indent=2),
            encoding="utf-8",
        )

    # --- Matplotlib figure ---
    fig, ax = plt.subplots(figsize=(14, 16), dpi=120)

    for lid, row in n.lines.iterrows():
        b0, b1 = str(row.bus0), str(row.bus1)
        sn0 = str(n.buses.at[b0, "sub_network"]) == "0" and str(n.buses.at[b1, "sub_network"]) == "0"
        color = "#4d4d4d" if sn0 else "#ffb84d"
        lw = 0.6 if sn0 else 1.2
        ax.plot(
            [n.buses.at[b0, "x"], n.buses.at[b1, "x"]],
            [n.buses.at[b0, "y"], n.buses.at[b1, "y"]],
            color=color,
            linewidth=lw,
            alpha=0.5,
            zorder=1,
        )

    # Loads
    load_rows = []
    for lid in n.loads.index:
        bus = str(n.loads.at[lid, "bus"])
        mw = float(n.loads_t.p_set.loc[snap, lid])
        if mw <= 0:
            continue
        sn = str(n.buses.at[bus, "sub_network"])
        load_rows.append((n.buses.at[bus, "x"], n.buses.at[bus, "y"], mw, sn))
    ldf = pd.DataFrame(load_rows, columns=["lon", "lat", "mw", "sn"])
    for sn, sub in ldf.groupby("sn"):
        sizes = (sub["mw"].clip(lower=1) ** 0.5) * 3
        ax.scatter(
            sub["lon"],
            sub["lat"],
            s=sizes,
            c=sn_color(sn),
            alpha=0.55,
            edgecolors="white",
            linewidths=0.2,
            label=f"Load SN{sn}",
            zorder=2,
        )

    # GEM generators
    gens = n.generators[~n.generators.index.str.startswith("load_shedding")]
    gx, gy, gs, gsn = [], [], [], []
    for gid in gens.index:
        bus = str(gens.at[gid, "bus"])
        mw = float(gens.at[gid, "p_nom"])
        gx.append(n.buses.at[bus, "x"])
        gy.append(n.buses.at[bus, "y"])
        gs.append((max(mw, 1) ** 0.5) * 2.5)
        gsn.append(str(n.buses.at[bus, "sub_network"]))
    gdf = pd.DataFrame({"lon": gx, "lat": gy, "mw": gs, "sn": gsn})
    for sn, sub in gdf.groupby("sn"):
        ax.scatter(
            sub["lon"],
            sub["lat"],
            s=sub["mw"],
            marker="^",
            c="#1a9850" if sn == "0" else "#762a83",
            alpha=0.7,
            edgecolors="black",
            linewidths=0.2,
            label=f"Gen SN{sn}",
            zorder=3,
        )

    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.set_title("WAPP network — GEM + Master Plan load\nBlue=SN0 load, Red=satellite load; triangles=generation")
    ax.legend(loc="upper left", fontsize=7, ncol=2)
    ax.set_aspect("equal", adjustable="box")
    fig.tight_layout()
    fig.savefig(out / "problem_f_spatial_map.png")
    plt.close(fig)

    md = [
        "## Map outputs",
        "",
        "- `problem_f_spatial_map.png` — quick-look matplotlib map",
        "- `problem_f_lines.geojson` — transmission lines (dark = both ends in SN0)",
        "- `problem_f_loads.geojson` — load buses sized by MW in properties",
        "- `problem_f_generators.geojson` — GEM generators",
        "",
        "**Legend:** Blue load markers = SN0 (backbone); red = satellite sub-networks. "
        "Green/purple triangles = generation on SN0 / satellites.",
        "",
        "Open GeoJSON in QGIS or geojson.io for interactive inspection.",
    ]
    write_md(out / "PROBLEM_F_SPATIAL_MAP.md", "Problem F — Spatial map", "\n".join(md))
    print(f"Wrote problem F outputs to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
