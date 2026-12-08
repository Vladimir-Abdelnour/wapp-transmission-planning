#!/usr/bin/env python3
"""
Hydrate Problem A OSM spot-check from Overpass + repo line/bus tables.

Merges wapp_tam_review_research OSM way IDs with problem_a_interconnector_lines.csv
and bus coordinates from the primary network.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request

import pandas as pd
import pypsa

from _common import OUT_DIR, RESEARCH_DIR, build_primary_case, ensure_out, write_md

# interconnector_id -> list of OSM way ids from research / OSM wiki cross-border index
INTERCONNECTOR_WAYS: dict[str, list[int]] = {
    "GH-TG": [302155695, 557271381, 672503070, 672635540],
    "CI-GH": [340024643],
    "CI-BF": [275997839],
    "CI-ML": [194922070],
    "ML-SN": [199113247, 1165379044],
    "NG-NE": [564410484, 565169231],
    "NG-BJ": [224381271],
    "GH-BF": [930744194],
}

OVERPASS_URL = "https://overpass-api.de/api/interpreter"


def fetch_osm_ways(way_ids: list[int]) -> dict[int, dict]:
    if not way_ids:
        return {}
    ids = ",".join(str(i) for i in sorted(set(way_ids)))
    query = f"[out:json][timeout:90];way(id:{ids});out tags center;"
    data = urllib.parse.urlencode({"data": query}).encode()
    req = urllib.request.Request(
        OVERPASS_URL,
        data=data,
        method="POST",
        headers={
            "User-Agent": "wapp-transmission-planning-study/1.0 (Tam review analysis)",
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        payload = json.loads(resp.read().decode())
    out: dict[int, dict] = {}
    for el in payload.get("elements", []):
        if el.get("type") != "way":
            continue
        wid = int(el["id"])
        tags = el.get("tags", {})
        center = el.get("center") or {}
        out[wid] = {
            "osm_way_id": wid,
            "osm_circuits": tags.get("circuits", ""),
            "osm_cables": tags.get("cables", ""),
            "osm_voltage": tags.get("voltage", ""),
            "osm_name": tags.get("name", ""),
            "osm_ref": tags.get("ref", ""),
            "osm_operator": tags.get("operator", ""),
            "center_lat": center.get("lat"),
            "center_lon": center.get("lon"),
        }
    return out


def infer_recommended_num_parallel(circuits: str, cables: str, model_before: float, model_after: float) -> tuple[float, str]:
    """Suggest num_parallel from OSM tags; note blanket correction alignment."""
    if circuits:
        try:
            c = float(circuits)
            note = f"osm_circuits={circuits}"
            if model_after == c:
                note += "; matches model after blanket correction"
            elif model_before == c * 3 or (model_before / max(c, 1)) == 3:
                note += "; model before may have tripled circuits"
            return c, note
        except ValueError:
            pass
    if cables:
        try:
            cab = float(cables)
            inferred = cab / 3.0 if cab >= 3 else cab
            return inferred, f"inferred from cables={cables} as cables/3 (AC 3-phase)"
        except ValueError:
            pass
    return float("nan"), "no osm circuits/cables tag"


def main() -> int:
    out = ensure_out()
    lines_path = out / "problem_a_interconnector_lines.csv"
    if not lines_path.exists():
        raise SystemExit("Run problem_a_interconnector_capacity.py first")

    lines_df = pd.read_csv(lines_path)
    n = build_primary_case()
    buses = n.buses[["x", "y", "v_nom"]].copy()
    buses.index = buses.index.astype(str)

    all_way_ids = [wid for wids in INTERCONNECTOR_WAYS.values() for wid in wids]
    osm_by_way = fetch_osm_ways(all_way_ids)

    research_path = RESEARCH_DIR / "problem_a_osm_spotcheck.csv"
    if research_path.exists():
        base = pd.read_csv(research_path)
    else:
        base = pd.DataFrame(columns=["interconnector_id"])

    rows = []
    for ic_id, way_ids in INTERCONNECTOR_WAYS.items():
        ic_lines = lines_df[lines_df["interconnector_id"] == ic_id]
        primary_line = ic_lines.iloc[0] if len(ic_lines) else None
        for wid in way_ids:
            osm = osm_by_way.get(wid, {})
            line_id = ""
            bus0 = bus1 = lat0 = lon0 = lat1 = lon1 = ""
            np_before = np_after = ""
            if primary_line is not None and pd.isna(ic_lines.get("line_id", pd.Series()).iloc[0] if len(ic_lines) else True):
                pass
            if len(ic_lines) == 1:
                row = ic_lines.iloc[0]
                line_id = str(row["line_id"])
                b0, b1 = str(row["bus0"]), str(row["bus1"])
                bus0, bus1 = b0, b1
                lat0, lon0 = float(buses.at[b0, "y"]), float(buses.at[b0, "x"])
                lat1, lon1 = float(buses.at[b1, "y"]), float(buses.at[b1, "x"])
                np_before = row["num_parallel_before"]
                np_after = row["num_parallel_after"]
            elif len(ic_lines) >= 1 and wid == way_ids[0]:
                row = ic_lines.iloc[0]
                line_id = str(row["line_id"])
                b0, b1 = str(row["bus0"]), str(row["bus1"])
                bus0, bus1 = b0, b1
                lat0, lon0 = float(buses.at[b0, "y"]), float(buses.at[b0, "x"])
                lat1, lon1 = float(buses.at[b1, "y"]), float(buses.at[b1, "x"])
                np_before = row["num_parallel_before"]
                np_after = row["num_parallel_after"]

            rec_np, rec_note = infer_recommended_num_parallel(
                osm.get("osm_circuits", ""),
                osm.get("osm_cables", ""),
                float(np_before) if np_before != "" else float("nan"),
                float(np_after) if np_after != "" else float("nan"),
            )
            rows.append(
                {
                    "interconnector_id": ic_id,
                    "line_id": line_id,
                    "bus0": bus0,
                    "bus1": bus1,
                    "lat0": lat0,
                    "lon0": lon0,
                    "lat1": lat1,
                    "lon1": lon1,
                    "model_num_parallel_before": np_before,
                    "model_num_parallel_after": np_after,
                    "osm_circuits": osm.get("osm_circuits", "not retrieved"),
                    "osm_cables": osm.get("osm_cables", "not retrieved"),
                    "osm_voltage": osm.get("osm_voltage", "not retrieved"),
                    "osm_way_id": wid,
                    "osm_name": osm.get("osm_name", ""),
                    "recommended_num_parallel": rec_np,
                    "confidence": "high" if osm.get("osm_circuits") or osm.get("osm_cables") else "low",
                    "source_url": "https://overpass-api.de/api/interpreter",
                    "notes": rec_note,
                }
            )

    hydrated = pd.DataFrame(rows)
    hydrated.to_csv(out / "problem_a_osm_spotcheck.csv", index=False)

    # Copy research markdown if present
    for name in (
        "PROBLEM_A_OSM_AND_OPERATIONS_RESEARCH.md",
        "problem_a_rating_recommendations.csv",
        "PROBLEM_D_LOAD_CASE_RESEARCH.md",
        "problem_d_load_case_comparison.csv",
        "problem_d_peak_demand_sources.csv",
    ):
        src = RESEARCH_DIR / name
        if src.exists():
            (out / name).write_text(src.read_text(encoding="utf-8"), encoding="utf-8")

    summary_lines = [
        f"Fetched **{len(osm_by_way)}** OSM ways via Overpass ({len(all_way_ids)} requested).",
        "",
        "## Sample OSM tags",
        "",
        hydrated[["interconnector_id", "osm_way_id", "osm_circuits", "osm_cables", "osm_voltage", "recommended_num_parallel"]]
        .head(12)
        .to_markdown(index=False),
        "",
        "Full table: `problem_a_osm_spotcheck.csv`. Narrative: `PROBLEM_A_OSM_AND_OPERATIONS_RESEARCH.md`.",
    ]
    write_md(out / "PROBLEM_A_OSM_HYDRATE.md", "Problem A — OSM Overpass hydration", "\n".join(summary_lines))
    print(f"Wrote hydrated OSM spot-check to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
