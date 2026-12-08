#!/usr/bin/env python3
"""
Problem H — Map classifying each bus as load bus, generation bus, or both.

Uses primary case (GEM + Master Plan). Marker size reflects MW at bus.
"""

from __future__ import annotations

import json

import matplotlib.pyplot as plt
import pandas as pd

from _common import OUT_DIR, build_primary_case, ensure_out, write_md


def bus_role_table(n) -> pd.DataFrame:
    snap = n.snapshots[0]
    load_mw = (
        n.loads_t.p_set.loc[snap]
        .groupby(n.loads.bus.astype(str))
        .sum()
        .rename("load_mw")
    )
    gen = n.generators[~n.generators.index.str.startswith("load_shedding")]
    gen_mw = gen.groupby(gen.bus.astype(str))["p_nom"].sum().rename("gen_mw")

    stor_mw = pd.Series(dtype=float)
    if len(n.storage_units):
        stor_mw = n.storage_units.groupby(n.storage_units.bus.astype(str))["p_nom"].sum().rename("stor_mw")

    buses = pd.DataFrame(index=n.buses.index.astype(str))
    buses["country"] = n.buses["country"].astype(str).values
    buses["v_nom_kv"] = n.buses["v_nom"].astype(float).values
    buses["sub_network"] = n.buses["sub_network"].astype(str).values
    buses["lat"] = n.buses["y"].astype(float).values
    buses["lon"] = n.buses["x"].astype(float).values

    df = buses.join(load_mw, how="left").join(gen_mw, how="left").join(stor_mw, how="left")
    df[["load_mw", "gen_mw", "stor_mw"]] = df[["load_mw", "gen_mw", "stor_mw"]].fillna(0.0)

    def role(row) -> str:
        has_l = row["load_mw"] > 0.01
        has_g = (row["gen_mw"] + row["stor_mw"]) > 0.01
        if has_l and has_g:
            return "load_and_gen"
        if has_l:
            return "load_only"
        if has_g:
            return "gen_only"
        return "transmission_only"

    df["bus_role"] = df.apply(role, axis=1)
    df["total_inj_mw"] = df["load_mw"] + df["gen_mw"] + df["stor_mw"]
    return df.reset_index(names="bus")


def main() -> int:
    out = ensure_out()
    n = build_primary_case()
    n.determine_network_topology()
    df = bus_role_table(n)
    df.to_csv(out / "problem_h_bus_roles.csv", index=False)

    role_counts = df.groupby(["sub_network", "bus_role"]).size().unstack(fill_value=0)
    role_counts.to_csv(out / "problem_h_role_counts_by_sn.csv")

    # GeoJSON points coloured by role
    features = []
    for _, r in df.iterrows():
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "bus": r["bus"],
                    "bus_role": r["bus_role"],
                    "load_mw": r["load_mw"],
                    "gen_mw": r["gen_mw"],
                    "stor_mw": r["stor_mw"],
                    "sub_network": r["sub_network"],
                    "country": r["country"],
                },
                "geometry": {"type": "Point", "coordinates": [r["lon"], r["lat"]]},
            }
        )
    (out / "problem_h_bus_roles.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": features}, indent=2),
        encoding="utf-8",
    )

    # --- Figure 1: all buses by role ---
    fig, ax = plt.subplots(figsize=(15, 16), dpi=130)
    for _, row in n.lines.iterrows():
        b0, b1 = str(row.bus0), str(row.bus1)
        ax.plot(
            [n.buses.at[b0, "x"], n.buses.at[b1, "x"]],
            [n.buses.at[b0, "y"], n.buses.at[b1, "y"]],
            color="#cccccc",
            linewidth=0.35,
            alpha=0.45,
            zorder=1,
        )

    styles = {
        "load_only": {"c": "#d73027", "marker": "o", "label": "Load bus"},
        "gen_only": {"c": "#1a9850", "marker": "^", "label": "Generation bus"},
        "load_and_gen": {"c": "#762a83", "marker": "s", "label": "Load + generation bus"},
        "transmission_only": {"c": "#bdbdbd", "marker": ".", "label": "Transmission-only bus"},
    }
    for role, sty in styles.items():
        sub = df[df["bus_role"] == role]
        if sub.empty:
            continue
        if role == "transmission_only":
            sizes = 8
        else:
            sizes = (sub["total_inj_mw"].clip(lower=1) ** 0.5) * 4
        ax.scatter(
            sub["lon"],
            sub["lat"],
            s=sizes,
            c=sty["c"],
            marker=sty["marker"],
            alpha=0.75 if role != "transmission_only" else 0.35,
            edgecolors="white" if role != "transmission_only" else "none",
            linewidths=0.2,
            label=sty["label"],
            zorder=2 if role != "transmission_only" else 1,
        )

    ax.set_title("Bus roles — GEM + Master Plan\n(red=load, green=gen, purple=both, grey=transmission-only)")
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.legend(loc="upper left", fontsize=8)
    ax.set_aspect("equal", adjustable="box")
    fig.tight_layout()
    fig.savefig(out / "problem_h_gen_load_bus_map.png")
    plt.close(fig)

    # --- Figure 2: SN0 vs satellites, load vs gen emphasis ---
    fig, axes = plt.subplots(1, 2, figsize=(18, 14), dpi=120)
    for ax, sn_filter, title in [
        (axes[0], "0", "SN0 (backbone)"),
        (axes[1], "!=0", "Satellites SN1–13"),
    ]:
        sub_df = df if sn_filter == "0" else df[df["sub_network"] != "0"]
        sub_lines = n.lines[
            n.lines.bus0.isin(sub_df["bus"]) & n.lines.bus1.isin(sub_df["bus"])
        ]
        for _, row in sub_lines.iterrows():
            b0, b1 = str(row.bus0), str(row.bus1)
            ax.plot(
                [n.buses.at[b0, "x"], n.buses.at[b1, "x"]],
                [n.buses.at[b0, "y"], n.buses.at[b1, "y"]],
                color="#888888",
                linewidth=0.4,
                alpha=0.5,
            )
        for role, color, marker in [
            ("load_only", "#d73027", "o"),
            ("gen_only", "#1a9850", "^"),
            ("load_and_gen", "#762a83", "s"),
        ]:
            s = sub_df[sub_df["bus_role"] == role]
            if s.empty:
                continue
            ax.scatter(
                s["lon"],
                s["lat"],
                s=(s["total_inj_mw"].clip(1) ** 0.5) * 5,
                c=color,
                marker=marker,
                alpha=0.8,
                edgecolors="black",
                linewidths=0.15,
                label=role,
            )
        ax.set_title(title)
        ax.set_aspect("equal", adjustable="box")
    axes[0].legend(fontsize=7, loc="upper left")
    fig.suptitle("Load buses vs generation buses", y=0.98)
    fig.tight_layout()
    fig.savefig(out / "problem_h_gen_load_bus_map_split.png")
    plt.close(fig)

    summary = df["bus_role"].value_counts()
    md = [
        "## Bus role counts",
        "",
        summary.to_frame("n_buses").to_markdown(),
        "",
        "## Outputs",
        "",
        "- `problem_h_gen_load_bus_map.png` — full WAPP, buses coloured by role",
        "- `problem_h_gen_load_bus_map_split.png` — SN0 vs satellites side-by-side",
        "- `problem_h_bus_roles.csv` — per-bus load MW, gen MW, role",
        "- `problem_h_bus_roles.geojson` — for QGIS / geojson.io",
        "",
        "**Legend:** red circle = load bus; green triangle = generation bus; purple square = both; grey dot = transmission-only.",
    ]
    write_md(out / "PROBLEM_H_GEN_LOAD_BUS_MAP.md", "Problem H — Generation vs load bus map", "\n".join(md))
    print(f"Wrote problem H outputs to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
