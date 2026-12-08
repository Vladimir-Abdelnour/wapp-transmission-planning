#!/usr/bin/env python3
"""
Problem J — Visual diagnostics for Problem E GEM plant-to-bus spatial allocation.

Maps and GeoJSON make weak assignments obvious at a glance. Analysis only; does not
modify GEM assignment logic or the primary pipeline.
"""

from __future__ import annotations

import json
import math

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D

from _common import OUT_DIR, REPO_ROOT, build_primary_case, ensure_out, write_md

SUBSTATION_PATH = REPO_ROOT / "model_inputs_bundle" / "all_clean_substations.geojson"
ASSIGNMENTS_PATH = OUT_DIR / "problem_e_gem_assignments.csv"
RELOCATION_PATH = OUT_DIR / "problem_i_gen_relocation.csv"

DIST_BANDS = [
    ("<10 km", 0, 10),
    ("10–25 km", 10, 25),
    ("25–50 km", 25, 50),
    ("50–100 km", 50, 100),
    (">100 km", 100, float("inf")),
]

PROBLEM_I_CALLOUTS = {
    "Sheikh Mohamed Bin Zayed solar farm": "Blitta plant snapped to Sokodé bus 223 (~82 km); Case 2 relocates to bus 460",
    "Bonthe District solar project": "Plant at Bonthe snapped to Kingtom bus 254 (~134 km)",
    "Badaguichiri Cement Plant power station": "Cement plant snapped to captive SN5 bus 165 (~62 km)",
    "Fekola Mine power station": "Fekola cluster snapped to Manantali bus 232 (~126 km)",
    "Fekola Gold Mine solar farm": "Fekola cluster snapped to Manantali bus 232 (~105 km)",
    "Loulo-Gounkoto complex solar farm": "Loulo cluster snapped to Manantali bus 232 (~93 km)",
}


def haversine_km(lat0: float, lon0: float, lat1: float, lon1: float) -> float:
    r = 6371.0
    p0, p1 = math.radians(lat0), math.radians(lat1)
    dp = math.radians(lat1 - lat0)
    dl = math.radians(lon1 - lon0)
    a = math.sin(dp / 2) ** 2 + math.cos(p0) * math.cos(p1) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(min(1.0, a)))


def link_color(dist_km: float) -> str:
    if dist_km < 25:
        return "#1a9850"
    if dist_km <= 50:
        return "#fdae61"
    return "#d73027"


def mw_size(mw: float, scale: float = 3.0) -> float:
    return (max(float(mw), 0.5) ** 0.5) * scale


def plot_sn0_lines(ax, n, alpha: float = 0.35, lw: float = 0.35) -> None:
    for _, row in n.lines.iterrows():
        b0, b1 = str(row.bus0), str(row.bus1)
        if str(n.buses.at[b0, "sub_network"]) != "0" or str(n.buses.at[b1, "sub_network"]) != "0":
            continue
        ax.plot(
            [n.buses.at[b0, "x"], n.buses.at[b1, "x"]],
            [n.buses.at[b0, "y"], n.buses.at[b1, "y"]],
            color="#bbbbbb",
            linewidth=lw,
            alpha=alpha,
            zorder=1,
        )


def load_assignments() -> pd.DataFrame:
    df = pd.read_csv(ASSIGNMENTS_PATH)
    for col in ("flag_gt_50km", "flag_gt_100km", "flag_satellite_sn"):
        if col in df.columns:
            df[col] = df[col].astype(str).str.lower().map({"true": True, "false": False}).fillna(False)
    return df


def load_problem_i_notes() -> dict[str, str]:
    notes: dict[str, str] = dict(PROBLEM_I_CALLOUTS)
    if not RELOCATION_PATH.exists():
        return notes
    reloc = pd.read_csv(RELOCATION_PATH)
    for _, row in reloc.iterrows():
        gen = str(row.get("generator", ""))
        reason = str(row.get("reason", ""))
        if not reason:
            continue
        for name in notes:
            token = name.replace(" ", "_")[:20]
            if token.lower() in gen.lower():
                notes[name] = reason
    return notes


def review_priority(row: pd.Series) -> str:
    if row.get("problem_i_note"):
        return "high"
    if row["flag_gt_50km"] or row["flag_satellite_sn"] or row["distance_km"] > 75:
        return "high"
    if row["distance_km"] >= 25:
        return "medium"
    return "low"


def augment_summary(df: pd.DataFrame, i_notes: dict[str, str]) -> pd.DataFrame:
    out = df.copy()
    out["problem_i_note"] = out["plant_name"].map(lambda n: i_notes.get(str(n), ""))
    out["review_priority"] = out.apply(review_priority, axis=1)
    out["review_queue"] = (
        out["flag_gt_50km"]
        | out["flag_satellite_sn"]
        | (out["distance_km"] > 75)
    )
    return out


    features = []
    for _, r in df.iterrows():
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "plant_index": int(r["plant_index"]),
                    "name": r["plant_name"],
                    "country": r["country"],
                    "capacity_mw": float(r["capacity_mw"]),
                    "fuel": r["fuel"],
                    "assigned_bus": str(r["assigned_bus"]),
                    "distance_km": float(r["distance_km"]),
                    "sub_network": str(r["sub_network"]),
                    "flag_gt_50km": bool(r["flag_gt_50km"]),
                    "flag_satellite_sn": bool(r["flag_satellite_sn"]),
                    "review_priority": r.get("review_priority", ""),
                },
                "geometry": {
                    "type": "Point",
                    "coordinates": [float(r["plant_lon"]), float(r["plant_lat"])],
                },
            }
        )
    return features


def geojson_links(df: pd.DataFrame) -> list[dict]:
    features = []
    for _, r in df.iterrows():
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "plant_index": int(r["plant_index"]),
                    "name": r["plant_name"],
                    "assigned_bus": str(r["assigned_bus"]),
                    "distance_km": float(r["distance_km"]),
                    "capacity_mw": float(r["capacity_mw"]),
                    "sub_network": str(r["sub_network"]),
                },
                "geometry": {
                    "type": "LineString",
                    "coordinates": [
                        [float(r["plant_lon"]), float(r["plant_lat"])],
                        [float(r["bus_lon"]), float(r["bus_lat"])],
                    ],
                },
            }
        )
    return features


def write_geojson(path, features: list[dict]) -> None:
    path.write_text(
        json.dumps({"type": "FeatureCollection", "features": features}, indent=2),
        encoding="utf-8",
    )


def figure_full_map(n, df: pd.DataFrame, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(14, 16), dpi=130)
    plot_sn0_lines(ax, n)

    ax.scatter(
        n.buses.x,
        n.buses.y,
        s=4,
        c="#cccccc",
        alpha=0.4,
        linewidths=0,
        zorder=2,
        label="All buses",
    )

    bus_mw = (
        df.groupby("assigned_bus", as_index=False)
        .agg(bus_lat=("bus_lat", "first"), bus_lon=("bus_lon", "first"), gen_mw=("capacity_mw", "sum"))
    )
    ax.scatter(
        bus_mw["bus_lon"],
        bus_mw["bus_lat"],
        s=[mw_size(m, 2.8) for m in bus_mw["gen_mw"]],
        marker="^",
        c="#1a9850",
        alpha=0.75,
        edgecolors="black",
        linewidths=0.25,
        zorder=4,
        label="Assigned bus (gen MW)",
    )

    ax.scatter(
        df["plant_lon"],
        df["plant_lat"],
        s=[mw_size(m, 2.5) for m in df["capacity_mw"]],
        marker="o",
        c="#fc8d59",
        alpha=0.85,
        edgecolors="#b2182b",
        linewidths=0.3,
        zorder=5,
        label="GEM plant site",
    )

    flagged = df[df["flag_gt_50km"] | df["flag_satellite_sn"]]
    for _, r in df.iterrows():
        color = link_color(float(r["distance_km"]))
        lw = 0.6
        alpha = 0.45
        if r.name in flagged.nlargest(15, "distance_km").index:
            lw = 1.4
            alpha = 0.9
        ax.plot(
            [r["plant_lon"], r["bus_lon"]],
            [r["plant_lat"], r["bus_lat"]],
            color=color,
            linewidth=lw,
            alpha=alpha,
            linestyle="--",
            zorder=3,
        )

    worst = flagged.nlargest(15, "distance_km").drop_duplicates(subset=["plant_name"])
    for _, r in worst.iterrows():
        label = f"{r['plant_name'][:28]}\n{r['distance_km']:.0f} km"
        ax.annotate(
            label,
            xy=(r["plant_lon"], r["plant_lat"]),
            xytext=(6, 6),
            textcoords="offset points",
            fontsize=6,
            color="#4d004b",
            bbox={"boxstyle": "round,pad=0.2", "fc": "white", "alpha": 0.75, "lw": 0.3},
            zorder=6,
        )

    legend_elems = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor="#fc8d59", markeredgecolor="#b2182b", markersize=8, label="GEM plant (true site)"),
        Line2D([0], [0], marker="^", color="w", markerfacecolor="#1a9850", markeredgecolor="black", markersize=8, label="Model bus (assigned gen)"),
        Line2D([0], [0], color="#1a9850", linestyle="--", label="Link <25 km"),
        Line2D([0], [0], color="#fdae61", linestyle="--", label="Link 25–50 km"),
        Line2D([0], [0], color="#d73027", linestyle="--", label="Link >50 km"),
        Line2D([0], [0], marker=".", color="#cccccc", markersize=10, linestyle="None", label="All buses"),
    ]
    ax.legend(handles=legend_elems, loc="upper left", fontsize=7)
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.set_title(
        "Problem J — GEM plant site vs assigned bus\n"
        "Dashed lines = nearest-bus assignment; bold labels = top flagged plants"
    )
    ax.set_aspect("equal", adjustable="box")
    fig.tight_layout()
    fig.savefig(out / "problem_j_gem_assignment_map.png")
    plt.close(fig)


def figure_satellite_and_mislocation(n, df: pd.DataFrame, out: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(18, 14), dpi=130)

    sat = df[df["flag_satellite_sn"]].copy()
    ax = axes[0]
    plot_sn0_lines(ax, n, alpha=0.25, lw=0.3)
    sat_lines = n.lines[
        n.lines.bus0.isin(sat["assigned_bus"].astype(str))
        | n.lines.bus1.isin(sat["assigned_bus"].astype(str))
    ]
    for _, row in sat_lines.iterrows():
        b0, b1 = str(row.bus0), str(row.bus1)
        ax.plot(
            [n.buses.at[b0, "x"], n.buses.at[b1, "x"]],
            [n.buses.at[b0, "y"], n.buses.at[b1, "y"]],
            color="#888888",
            linewidth=0.5,
            alpha=0.55,
            zorder=2,
        )
    ax.scatter(
        sat["plant_lon"],
        sat["plant_lat"],
        s=[mw_size(m, 3.5) for m in sat["capacity_mw"]],
        c="#fc8d59",
        edgecolors="black",
        linewidths=0.3,
        zorder=4,
        label="Plant site",
    )
    ax.scatter(
        sat["bus_lon"],
        sat["bus_lat"],
        s=[mw_size(m, 3.5) for m in sat["capacity_mw"]],
        marker="^",
        c="#762a83",
        edgecolors="black",
        linewidths=0.3,
        zorder=5,
        label="Satellite bus",
    )
    for _, r in sat.drop_duplicates(subset=["plant_name"]).iterrows():
        ax.plot(
            [r["plant_lon"], r["bus_lon"]],
            [r["plant_lat"], r["bus_lat"]],
            color="#762a83",
            linestyle="--",
            linewidth=0.8,
            alpha=0.7,
            zorder=3,
        )
        short = r["plant_name"][:22]
        ax.annotate(
            f"{short}\nSN{r['sub_network']}",
            xy=(r["plant_lon"], r["plant_lat"]),
            fontsize=6,
            xytext=(4, 4),
            textcoords="offset points",
            bbox={"fc": "white", "alpha": 0.7, "pad": 0.2, "lw": 0.2},
        )
    ax.set_title(f"Satellite SN assignments\n{len(sat)} rows, {sat['capacity_mw'].sum():.0f} MW")
    ax.set_aspect("equal", adjustable="box")
    ax.legend(fontsize=7, loc="upper left")

    mis_mask = df["distance_km"] > 50
    for name in PROBLEM_I_CALLOUTS:
        mis_mask = mis_mask | (df["plant_name"] == name)
    mis = df[mis_mask].copy()
    ax = axes[1]
    plot_sn0_lines(ax, n)
    for _, r in mis.iterrows():
        color = link_color(float(r["distance_km"]))
        ax.plot(
            [r["plant_lon"], r["bus_lon"]],
            [r["plant_lat"], r["bus_lat"]],
            color=color,
            linestyle="--",
            linewidth=1.2,
            alpha=0.85,
            zorder=3,
        )
    ax.scatter(
        mis["plant_lon"],
        mis["plant_lat"],
        s=[mw_size(m, 4) for m in mis["capacity_mw"]],
        c="#fc8d59",
        edgecolors="#b2182b",
        linewidths=0.4,
        zorder=5,
    )
    ax.scatter(
        mis["bus_lon"],
        mis["bus_lat"],
        s=[mw_size(m, 4) for m in mis["capacity_mw"]],
        marker="^",
        c="#1a9850",
        edgecolors="black",
        linewidths=0.3,
        zorder=5,
    )
    for _, r in mis.drop_duplicates(subset=["plant_name"]).iterrows():
        ax.annotate(
            f"{r['plant_name'][:24]}\n{r['distance_km']:.0f} km → bus {r['assigned_bus']}",
            xy=(r["plant_lon"], r["plant_lat"]),
            fontsize=6,
            xytext=(5, 5),
            textcoords="offset points",
            color="#4d004b",
            bbox={"fc": "white", "alpha": 0.8, "pad": 0.25, "lw": 0.3},
        )
    ax.set_title("Mislocated assignments (>50 km or Problem I callouts)")
    ax.set_aspect("equal", adjustable="box")

    fig.suptitle("Problem J — Satellite vs mislocated GEM assignments", y=0.98)
    fig.tight_layout()
    fig.savefig(out / "problem_j_gem_satellite_and_mislocation.png")
    plt.close(fig)


def nearest_substation_and_bus(
    lat: float,
    lon: float,
    country: str,
    substations: pd.DataFrame,
    buses: pd.DataFrame,
    max_sub_km: float = 50.0,
) -> tuple[dict | None, float, str | None, float]:
    subs = substations[substations["country"] == country]
    if subs.empty:
        return None, float("nan"), None, float("nan")
    sub_d = subs.apply(lambda s: haversine_km(lat, lon, s["lat"], s["lon"]), axis=1)
    sub_idx = sub_d.idxmin()
    sub_row = subs.loc[sub_idx]
    sub_dist = float(sub_d.loc[sub_idx])

    bus_d = buses.apply(lambda b: haversine_km(lat, lon, b["y"], b["x"]), axis=1)
    bus_idx = bus_d.idxmin()
    bus_dist = float(bus_d.loc[bus_idx])

    sub_feat = None
    if sub_dist <= max_sub_km:
        sub_feat = {
            "lon": float(sub_row["lon"]),
            "lat": float(sub_row["lat"]),
            "distance_km": sub_dist,
            "voltage_v": float(sub_row.get("voltage", 0)),
        }
    return sub_feat, sub_dist, str(bus_idx), bus_dist


def load_substations() -> pd.DataFrame | None:
    if not SUBSTATION_PATH.exists():
        return None
    with SUBSTATION_PATH.open(encoding="utf-8") as fh:
        gj = json.load(fh)
    rows = []
    for feat in gj.get("features", []):
        props = feat.get("properties", {})
        geom = feat.get("geometry", {})
        if geom.get("type") != "Point":
            continue
        lon, lat = geom["coordinates"][:2]
        rows.append(
            {
                "country": str(props.get("country", "")),
                "lon": float(lon),
                "lat": float(lat),
                "voltage": float(props.get("voltage", 0)),
            }
        )
    return pd.DataFrame(rows) if rows else None


def figure_substation_hypothesis(n, df: pd.DataFrame, out: Path) -> bool:
    substations = load_substations()
    if substations is None or substations.empty:
        return False

    buses = n.buses[n.buses.country.isin(df["country"].unique())]
    flagged = df[df["flag_gt_50km"] | df["flag_satellite_sn"]].drop_duplicates(subset=["plant_name"])

    fig, ax = plt.subplots(figsize=(14, 16), dpi=130)
    plot_sn0_lines(ax, n, alpha=0.2, lw=0.25)

    wapp_subs = substations[substations["country"].isin(df["country"].unique())]
    ax.scatter(
        wapp_subs["lon"],
        wapp_subs["lat"],
        s=6,
        c="#969696",
        alpha=0.35,
        linewidths=0,
        label="Transmission substations",
        zorder=2,
    )

    for _, r in flagged.iterrows():
        country = str(r["country"])
        country_buses = buses[buses.country == country]
        sub_feat, sub_dist, near_bus, bus_dist = nearest_substation_and_bus(
            float(r["plant_lat"]),
            float(r["plant_lon"]),
            country,
            substations,
            country_buses,
        )
        ax.scatter(
            r["plant_lon"],
            r["plant_lat"],
            s=mw_size(r["capacity_mw"], 4),
            c="#fc8d59",
            edgecolors="#b2182b",
            linewidths=0.4,
            zorder=5,
        )
        ax.scatter(
            r["bus_lon"],
            r["bus_lat"],
            s=mw_size(r["capacity_mw"], 4),
            marker="^",
            c="#1a9850",
            edgecolors="black",
            linewidths=0.3,
            zorder=5,
        )
        ax.plot(
            [r["plant_lon"], r["bus_lon"]],
            [r["plant_lat"], r["bus_lat"]],
            color="#d73027",
            linestyle="--",
            linewidth=0.9,
            alpha=0.7,
            zorder=3,
        )
        if sub_feat:
            ax.scatter(
                sub_feat["lon"],
                sub_feat["lat"],
                s=40,
                marker="s",
                c="#2166ac",
                edgecolors="white",
                linewidths=0.3,
                zorder=4,
            )
            ax.plot(
                [r["plant_lon"], sub_feat["lon"]],
                [r["plant_lat"], sub_feat["lat"]],
                color="#2166ac",
                linestyle=":",
                linewidth=0.8,
                alpha=0.8,
                zorder=3,
            )

    legend_elems = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor="#fc8d59", markeredgecolor="#b2182b", markersize=8, label="GEM plant"),
        Line2D([0], [0], marker="^", color="w", markerfacecolor="#1a9850", markeredgecolor="black", markersize=8, label="Assigned model bus"),
        Line2D([0], [0], marker="s", color="w", markerfacecolor="#2166ac", markeredgecolor="white", markersize=7, label="Nearest substation ≤50 km"),
        Line2D([0], [0], color="#d73027", linestyle="--", label="Plant → bus (current)"),
        Line2D([0], [0], color="#2166ac", linestyle=":", label="Plant → substation"),
        Line2D([0], [0], marker=".", color="#969696", markersize=10, linestyle="None", label="All substations"),
    ]
    ax.legend(handles=legend_elems, loc="upper left", fontsize=7)
    ax.set_title(
        "Substation snap hypothesis — flagged GEM plants\n"
        "Blue square = nearest transmission substation within 50 km"
    )
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.set_aspect("equal", adjustable="box")
    fig.tight_layout()
    fig.savefig(out / "problem_j_gem_substation_snap_hypothesis.png")
    plt.close(fig)
    return True


def distance_band_table(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for label, lo, hi in DIST_BANDS:
        mask = (df["distance_km"] >= lo) & (df["distance_km"] < hi)
        sub = df[mask]
        rows.append(
            {
                "distance_band": label,
                "n_plants": len(sub),
                "capacity_mw": round(sub["capacity_mw"].sum(), 1),
            }
        )
    return pd.DataFrame(rows)


def build_markdown(
    df: pd.DataFrame,
    band_tbl: pd.DataFrame,
    substation_fig: bool,
    out: Path,
) -> None:
    worst = df.nlargest(10, "distance_km")[
        [
            "plant_name",
            "country",
            "capacity_mw",
            "distance_km",
            "assigned_bus",
            "sub_network",
            "flag_satellite_sn",
            "review_priority",
        ]
    ]
    sat = df[df["flag_satellite_sn"]]
    sl_sat = sat[sat["country"] == "SL"]
    ng_sat = sat[sat["country"] == "NG"]
    tg_blitta = df[df["plant_name"].str.contains("Sheikh Mohamed", na=False)]

    review_order = df[df["review_priority"] == "high"].sort_values(
        ["distance_km", "capacity_mw"], ascending=[False, False]
    )
    review_names = review_order["plant_name"].drop_duplicates().head(12).tolist()

    lines = [
        "## Purpose",
        "",
        "Visual complement to **Problem E** (`PROBLEM_E_GEM_SPATIAL.md`). "
        "Shows GEM plant true coordinates vs PyPSA bus assignments so weak mappings "
        "are obvious on a map.",
        "",
        "## Figures",
        "",
        "### Figure 1 — `problem_j_gem_assignment_map.png`",
        "",
        "Full WAPP map: grey SN0 lines, all buses as faint dots, green triangles at "
        "assigned buses (size ∝ gen MW), orange/red circles at GEM plant sites, dashed "
        "plant→bus links coloured by distance (<25 / 25–50 / >50 km). Top 15 flagged "
        "plants (distance >50 km or satellite SN) labelled.",
        "",
        "### Figure 2 — `problem_j_gem_satellite_and_mislocation.png`",
        "",
        "**Left:** 17 plants on satellite sub-networks (692 MW) — SL (6), NG (6), NE (3), TG (2).",
        "**Right:** Mislocated assignments (>50 km or Problem I callouts): Bonthe→254, "
        "Sheikh Mohamed→223, Badaguichiri→165, Fekola/Loulo→232.",
        "",
    ]
    if substation_fig:
        lines.extend(
            [
                "### Figure 3 — `problem_j_gem_substation_snap_hypothesis.png`",
                "",
                "Flagged plants overlaid with `all_clean_substations.geojson`. Blue squares = "
                "nearest transmission substation within 50 km; tests whether bus snapping vs "
                "coarse bus clustering is the bottleneck.",
                "",
            ]
        )
    else:
        lines.extend(
            [
                "### Figure 3",
                "",
                "_Skipped — substation GeoJSON not found._",
                "",
            ]
        )

    lines.extend(
        [
            "## Distance bands",
            "",
            band_tbl.to_markdown(index=False),
            "",
            f"**Total assigned:** {len(df)} plants, {df['capacity_mw'].sum():.0f} MW",
            "",
            "## Top 10 worst assignments",
            "",
            worst.to_markdown(index=False),
            "",
            "## Country callouts for Tam",
            "",
            f"- **Sierra Leone:** {len(sl_sat)} plants on satellite SN7 ({sl_sat['capacity_mw'].sum():.0f} MW). "
            "Doğan Bey PowerShip and Bonthe solar are far from their assigned Kingtom bus.",
            f"- **Nigeria:** {len(ng_sat)} plants on satellites SN2/SN10 (ALSCON, Ibom, Snake Island).",
            f"- **Togo:** Sheikh Mohamed Blitta solar at ({tg_blitta['plant_lat'].iloc[0]:.4f}, "
            f"{tg_blitta['plant_lon'].iloc[0]:.4f}) snapped to Sokodé bus 223 "
            f"({tg_blitta['distance_km'].iloc[0]:.0f} km) — Problem I Case 2 relocates to bus 460.",
            "",
            "## Recommended review order",
            "",
        ]
    )
    for i, name in enumerate(review_names, 1):
        row = df[df["plant_name"] == name].iloc[0]
        note = row.get("problem_i_note", "")
        extra = f" — {note}" if note else ""
        lines.append(
            f"{i}. **{name}** ({row['country']}, {row['distance_km']:.0f} km, "
            f"bus {row['assigned_bus']}, SN{row['sub_network']}){extra}"
        )

    lines.extend(
        [
            "",
            "## GeoJSON exports",
            "",
            "| File | Content |",
            "|------|---------|",
            "| `problem_j_gem_plants.geojson` | Plant points with assignment metadata |",
            "| `problem_j_gem_assignment_links.geojson` | LineString plant→bus for each assignment |",
            "| `problem_j_gem_review_queue.geojson` | Subset: >50 km, satellite SN, or >75 km |",
            "",
            "## CSV",
            "",
            "- `problem_j_gem_map_summary.csv` — augmented assignments with `review_priority` and Problem I notes",
            "",
            "Open GeoJSON in QGIS or [geojson.io](https://geojson.io).",
        ]
    )
    write_md(out / "PROBLEM_J_GEM_VISUAL.md", "Problem J — GEM assignment visual diagnostics", "\n".join(lines))


def main() -> int:
    out = ensure_out()
    if not ASSIGNMENTS_PATH.exists():
        raise FileNotFoundError(
            f"Missing {ASSIGNMENTS_PATH}; run problem_e_gem_spatial.py first."
        )

    n = build_primary_case()
    n.determine_network_topology()

    df = load_assignments()
    i_notes = load_problem_i_notes()
    df = augment_summary(df, i_notes)

    write_geojson(out / "problem_j_gem_plants.geojson", geojson_plants(df))
    write_geojson(out / "problem_j_gem_assignment_links.geojson", geojson_links(df))
    queue = df[df["review_queue"]]
    write_geojson(out / "problem_j_gem_review_queue.geojson", geojson_plants(queue))

    summary_cols = [
        "plant_index",
        "plant_name",
        "country",
        "capacity_mw",
        "plant_lat",
        "plant_lon",
        "assigned_bus",
        "bus_lat",
        "bus_lon",
        "distance_km",
        "sub_network",
        "flag_gt_50km",
        "flag_satellite_sn",
        "review_priority",
        "problem_i_note",
    ]
    df[summary_cols].to_csv(out / "problem_j_gem_map_summary.csv", index=False)

    figure_full_map(n, df, out)
    figure_satellite_and_mislocation(n, df, out)
    substation_fig = figure_substation_hypothesis(n, df, out)

    band_tbl = distance_band_table(df)
    build_markdown(df, band_tbl, substation_fig, out)

    print(f"Wrote problem J outputs to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
