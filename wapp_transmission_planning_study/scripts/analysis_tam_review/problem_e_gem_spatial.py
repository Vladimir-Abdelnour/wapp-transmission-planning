#!/usr/bin/env python3
"""
Problem E — GEM plant-to-bus spatial allocation audit.

Documents nearest-bus assignment distances and flags weak mappings.
"""

from __future__ import annotations

import math

import pandas as pd

from _common import OUT_DIR, REPO_ROOT, ensure_out, write_md


def haversine_km(lat0, lon0, lat1, lon1) -> float:
    r = 6371.0
    p0, p1 = math.radians(lat0), math.radians(lat1)
    dp = math.radians(lat1 - lat0)
    dl = math.radians(lon1 - lon0)
    a = math.sin(dp / 2) ** 2 + math.cos(p0) * math.cos(p1) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(min(1.0, a)))


def main() -> int:
    out = ensure_out()
    from _common import build_primary_case

    n = build_primary_case()
    plants = pd.read_csv(REPO_ROOT / "model_inputs_bundle" / "custom_powerplants.csv")

    rows = []
    skipped = []
    max_km = 150.0

    for i, row in plants.iterrows():
        country = str(row["Country"])
        cap = float(row["Capacity"])
        lat, lon = float(row["lat"]), float(row["lon"])
        name = str(row["Name"])
        fuel = str(row.get("Fueltype", ""))

        buses = n.buses[n.buses.country == country]
        if buses.empty:
            skipped.append({"name": name, "reason": f"no buses in {country}"})
            continue

        dists = buses.apply(lambda r: haversine_km(lat, lon, float(r.y), float(r.x)), axis=1)
        bus = str(dists.idxmin())
        dist_km = float(dists.loc[bus])
        if dist_km > max_km:
            skipped.append({"name": name, "reason": f"{dist_km:.1f} km > {max_km}"})
            continue

        gen_name = f"gem_{i}_{name[:40]}".replace(" ", "_")
        matched = n.generators.index[n.generators.index.str.startswith(f"gem_{i}_")]
        actual_bus = str(n.generators.at[matched[0], "bus"]) if len(matched) else bus

        rows.append(
            {
                "plant_index": i,
                "plant_name": name,
                "country": country,
                "fuel": fuel,
                "capacity_mw": cap,
                "plant_lat": lat,
                "plant_lon": lon,
                "assigned_bus": actual_bus,
                "bus_lat": float(n.buses.at[actual_bus, "y"]),
                "bus_lon": float(n.buses.at[actual_bus, "x"]),
                "bus_v_nom_kv": float(n.buses.at[actual_bus, "v_nom"]),
                "distance_km": round(dist_km, 2),
                "sub_network": str(n.buses.at[actual_bus, "sub_network"]),
                "flag_gt_50km": dist_km > 50,
                "flag_gt_100km": dist_km > 100,
                "flag_satellite_sn": str(n.buses.at[actual_bus, "sub_network"]) != "0",
            }
        )

    assigned = pd.DataFrame(rows)
    assigned.to_csv(out / "problem_e_gem_assignments.csv", index=False)
    pd.DataFrame(skipped).to_csv(out / "problem_e_gem_skipped.csv", index=False)

    by_country = (
        assigned.groupby("country")
        .agg(
            n_plants=("capacity_mw", "count"),
            capacity_mw=("capacity_mw", "sum"),
            median_dist_km=("distance_km", "median"),
            max_dist_km=("distance_km", "max"),
            n_on_satellite=("flag_satellite_sn", "sum"),
        )
        .reset_index()
        .sort_values("capacity_mw", ascending=False)
    )
    by_country.to_csv(out / "problem_e_gem_by_country.csv", index=False)

    far = assigned[assigned["distance_km"] > 50].sort_values("distance_km", ascending=False)
    on_sat = assigned[assigned["flag_satellite_sn"]]

    md = [
        "## GEM assignment method (current code)",
        "",
        "- Remove ordinary PyPSA-Earth generators; keep storage.",
        "- For each GEM plant: assign to **nearest in-country bus** within **150 km** (haversine).",
        "- Skip plant if no bus within 150 km.",
        "",
        f"**Assigned:** {len(assigned)} plants, {assigned['capacity_mw'].sum():.0f} MW",
        f"**Skipped:** {len(skipped)} plants",
        f"**On satellite SN (not SN0):** {len(on_sat)} plants, {on_sat['capacity_mw'].sum() if len(on_sat) else 0:.0f} MW",
        "",
        "## By country",
        "",
        by_country.to_markdown(index=False),
        "",
        "## Plants assigned >50 km from nearest bus (review substation proximity)",
        "",
        (far.head(30).to_markdown(index=False) if len(far) else "_None_"),
        "",
        "## Plants on satellite sub-networks",
        "",
        (on_sat.to_markdown(index=False) if len(on_sat) else "_None_"),
    ]
    write_md(out / "PROBLEM_E_GEM_SPATIAL.md", "Problem E — GEM spatial allocation", "\n".join(md))
    print(f"Wrote problem E outputs to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
