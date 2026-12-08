#!/usr/bin/env python3
"""Audit electrically isolated sub-networks for the primary WAPP case."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pypsa

CASE = Path(__file__).resolve().parents[2] / "wapp_dc_pf_study/outputs/cases/gen_gem__load_masterplan__tx_baseline"
OUT_JSON = Path(__file__).resolve().parents[2] / "wapp_dc_pf_study/outputs/tables/island_audit.json"
OUT_MD = Path(__file__).resolve().parents[1] / "ISLAND_AUDIT.md"


def haversine_km(lat0: float, lon0: float, lat1: float, lon1: float) -> float:
    r = 6371.0
    p0, p1 = math.radians(lat0), math.radians(lat1)
    dp, dl = math.radians(lat1 - lat0), math.radians(lon1 - lon0)
    a = math.sin(dp / 2) ** 2 + math.cos(p0) * math.cos(p1) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(min(1.0, a)))


def disposition(r: dict) -> str:
    sn = r["sn"]
    if sn == "0":
        return "BACKBONE"
    if r["shed_mw"] < 0.01:
        notes = {
            "2": "EXCLUDE — ALSCON captive smelter (NG industrial island)",
            "5": "EXCLUDE — Badaguichiri cement captive plant (NE)",
            "6": "VERIFY/EXCLUDE — Sheikh Mohamed solar mini-grid (TG)",
            "7": "EXCLUDE — Doğan Bey PowerShip (SL floating asset)",
        }
        return notes.get(sn, "EXCLUDE — self-sufficient satellite")
    if r["n_lines_internal"] == 0 and r["n_lines_cross_sn0"] == 0:
        return "FIX or REDISTRIBUTE LOAD — orphan bus, zero lines"
    if r["n_lines_cross_sn0"] == 0 and r["gen_mw"] > 0:
        return "VERIFY TIE — local gen but no link to SN0"
    if r["n_lines_cross_sn0"] == 0:
        return "FIX TIE or EXCLUDE — load pocket, no SN0 connection"
    return "INVESTIGATE — cross-SN0 line exists but island still sheds"


def island_audit(n: pypsa.Network, sn_id: str, main: set[str]) -> dict:
    bs = list(n.buses.index[n.buses.sub_network.astype(str) == str(sn_id)])
    bs_set = set(bs)
    snap = n.snapshots[0]

    loads = n.loads[n.loads.bus.isin(bs)]
    load_mw = float(n.loads_t.p_set.loc[snap, loads.index].sum()) if len(loads) else 0.0

    gens = n.generators[n.generators.bus.isin(bs) & ~n.generators.index.str.startswith("load_shedding")]
    gem = gens[gens.index.str.startswith("gem_")]
    gen_mw = float(gens.p_nom.sum()) if len(gens) else 0.0
    storage = n.storage_units[n.storage_units.bus.isin(bs)] if len(n.storage_units) else n.storage_units
    stor_mw = float(storage.p_nom.sum()) if len(storage) else 0.0

    shed_gens = n.generators[n.generators.bus.isin(bs) & n.generators.index.str.startswith("load_shedding")]
    if len(shed_gens):
        p_set = n.generators_t.p_set.loc[snap].reindex(shed_gens.index, fill_value=0.0)
        shed_mw = float(p_set.sum())
    else:
        shed_mw = 0.0

    lines = n.lines[(n.lines.bus0.isin(bs)) | (n.lines.bus1.isin(bs))]
    internal = lines[(lines.bus0.isin(bs)) & (lines.bus1.isin(bs))]
    cross_sn0 = lines[
        ((n.lines.bus0.isin(bs)) & (n.lines.bus1.isin(main)))
        | ((n.lines.bus1.isin(bs)) & (n.lines.bus0.isin(main)))
    ]
    trans = n.transformers[(n.transformers.bus0.isin(bs)) | (n.transformers.bus1.isin(bs))]

    countries = {str(k): int(v) for k, v in n.buses.loc[bs, "country"].value_counts().items()}
    v_levels = sorted(float(v) for v in n.buses.loc[bs, "v_nom"].unique())
    lat = float(n.buses.loc[bs, "y"].mean())
    lon = float(n.buses.loc[bs, "x"].mean())

    nearest_bus, nearest_km = None, None
    if str(sn_id) != "0" and main:
        dists = [
            (mb, haversine_km(lat, lon, float(n.buses.at[mb, "y"]), float(n.buses.at[mb, "x"])))
            for mb in main
        ]
        nearest_bus, nearest_km = min(dists, key=lambda x: x[1])

    load_detail = sorted(
        [(str(l), str(n.loads.at[l, "bus"]), float(n.loads_t.p_set.loc[snap, l])) for l in loads.index],
        key=lambda x: -x[2],
    )
    gem_detail = [(str(g), float(gem.at[g, "p_nom"]), str(gem.at[g, "carrier"])) for g in gem.index]

    internal_lines = [
        {
            "name": str(row.name),
            "bus0": str(row.bus0),
            "bus1": str(row.bus1),
            "v_nom": float(row.v_nom),
            "length_km": float(row.length),
            "s_nom": float(row.s_nom),
        }
        for _, row in internal.iterrows()
    ]

    bus_coords = {
        b: {
            "country": str(n.buses.at[b, "country"]),
            "v_nom": float(n.buses.at[b, "v_nom"]),
            "lat": float(n.buses.at[b, "y"]),
            "lon": float(n.buses.at[b, "x"]),
        }
        for b in bs
    }

    row = {
        "sn": str(sn_id),
        "n_buses": len(bs),
        "buses": bs,
        "bus_coords": bus_coords,
        "countries": countries,
        "v_nom_kV": v_levels,
        "centroid_lat": lat,
        "centroid_lon": lon,
        "load_mw": load_mw,
        "gen_mw": gen_mw,
        "stor_mw": stor_mw,
        "shed_mw": shed_mw,
        "n_lines_internal": len(internal),
        "n_lines_cross_sn0": len(cross_sn0),
        "n_transformers": len(trans),
        "nearest_sn0_bus": nearest_bus,
        "nearest_sn0_km": nearest_km,
        "load_detail": load_detail,
        "gem_detail": gem_detail,
        "internal_lines": internal_lines,
        "disposition": "",
    }
    row["disposition"] = disposition(row)
    return row


def write_markdown(audit: list[dict], out: Path) -> None:
    total_sat = sum(r["load_mw"] for r in audit if r["sn"] != "0")
    total_shed = sum(r["shed_mw"] for r in audit)
    shedding = [r for r in audit if r["shed_mw"] > 0.01]
    ok_sat = [r for r in audit if r["sn"] != "0" and r["shed_mw"] <= 0.01]

    lines = [
        "# Island topology audit",
        "",
        "**Case:** `gen_gem__load_masterplan__tx_baseline`  ",
        "**Generated by:** `scripts/run_island_audit.py`",
        "",
        "## Summary",
        "",
        "| Metric | Value |",
        "|--------|------:|",
        f"| Sub-networks | {len(audit)} (SN0 main + {len(audit)-1} satellites) |",
        f"| Satellite load (SN1–13) | {total_sat:.1f} MW |",
        f"| **Total shedding** | **{total_shed:.1f} MW** |",
        f"| Shedding islands | {len(shedding)} |",
        f"| Self-sufficient satellites | {len(ok_sat)} |",
        "",
        "**Reconciliation:** `n_islands = 14` counts all sub-networks. Nine shed; four satellites are adequate locally.",
        "",
        "## Disposition summary",
        "",
        "| SN | Country | Shed (MW) | Internal lines | Cross SN0 | Nearest SN0 (km) | Recommendation |",
        "|----|---------|----------:|----------------:|----------:|----------------:|----------------|",
    ]
    for r in audit:
        if r["sn"] == "0":
            continue
        cc = next(iter(r["countries"]), "?")
        nk = f"{r['nearest_sn0_km']:.1f}" if r["nearest_sn0_km"] is not None else "—"
        lines.append(
            f"| {r['sn']} | {cc} | {r['shed_mw']:.1f} | {r['n_lines_internal']} | "
            f"{r['n_lines_cross_sn0']} | {nk} | {r['disposition']} |"
        )

    lines += ["", "## Shedding islands (detail)", ""]
    for r in shedding:
        cc = ", ".join(f"{k}×{v}" for k, v in r["countries"].items())
        lines += [
            f"### SN{r['sn']} — {r['shed_mw']:.1f} MW shed ({cc})",
            "",
            f"- **Centroid:** {r['centroid_lat']:.3f}°N, {r['centroid_lon']:.3f}°E",
            f"- **Buses:** {', '.join(r['buses'])}",
            f"- **Load / gen / storage:** {r['load_mw']:.1f} / {r['gen_mw']:.1f} / {r['stor_mw']:.1f} MW",
            f"- **Topology:** {r['n_lines_internal']} internal lines, {r['n_lines_cross_sn0']} lines to SN0, {r['n_transformers']} transformers",
            f"- **Nearest SN0 bus:** {r['nearest_sn0_bus']} @ {r['nearest_sn0_km']:.1f} km" if r["nearest_sn0_bus"] else "- **Nearest SN0:** —",
            f"- **Disposition:** {r['disposition']}",
            "",
        ]
        if r["gem_detail"]:
            lines.append("**GEM on island:**")
            for g, p, c in r["gem_detail"]:
                lines.append(f"- `{g}` — {p:.1f} MW ({c})")
            lines.append("")
        if r["load_detail"]:
            lines.append("**Loads:**")
            for l, bus, mw in r["load_detail"]:
                bc = r["bus_coords"][bus]
                lines.append(f"- `{l}` @ bus {bus}: {mw:.1f} MW ({bc['lat']:.3f}N, {bc['lon']:.3f}E, {bc['v_nom']:.0f} kV)")
            lines.append("")
        if r["internal_lines"]:
            lines.append("**Internal lines:**")
            for ln in r["internal_lines"]:
                lines.append(
                    f"- `{ln['name']}`: {ln['bus0']}—{ln['bus1']}, {ln['v_nom']:.0f} kV, "
                    f"{ln['length_km']:.1f} km, s_nom={ln['s_nom']:.0f} MVA"
                )
            lines.append("")
        elif r["n_buses"] == 1:
            lines.append("**No lines** — single orphan bus.")
            lines.append("")

    lines += ["## Self-sufficient satellites", ""]
    for r in ok_sat:
        cc = next(iter(r["countries"]), "?")
        lines += [
            f"### SN{r['sn']} ({cc}) — {r['load_mw']:.1f} MW load, {r['gen_mw']:.1f} MW gen",
            "",
        ]
        for g, p, c in r["gem_detail"]:
            lines.append(f"- `{g}` — {p:.1f} MW ({c})")
        lines.append(f"- **Disposition:** {r['disposition']}")
        lines.append("")

    lines += [
        "## Implications for backbone analysis",
        "",
        "- All nine shedding islands have **zero lines to SN0** — the 775 MW floor is purely topological, not a transmission bottleneck on the main grid.",
        "- PIDA projects cannot reduce this floor without new ties or load/generation fixes on these buses.",
        "- For min-shedding OPF and N-1: run on **SN0 only**; treat SN1–13 as out of scope unless evidence-based ties are added.",
        "",
    ]
    out.write_text("\n".join(lines))


def main() -> int:
    if not (CASE / "network_case.nc").exists():
        print(f"Missing case network: {CASE / 'network_case.nc'}", file=sys.stderr)
        return 1

    n = pypsa.Network(str(CASE / "network_case.nc"))
    n.determine_network_topology()
    main_buses = set(n.buses.index[n.buses.sub_network.astype(str) == "0"])

    audit = [island_audit(n, sn_id, main_buses) for sn_id in sorted(n.sub_networks.index, key=lambda x: int(x))]

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(audit, indent=2))
    write_markdown(audit, OUT_MD)

    total_shed = sum(r["shed_mw"] for r in audit)
    print(f"Audit complete: {len(audit)} sub-networks, {total_shed:.1f} MW shedding")
    print(f"  JSON: {OUT_JSON}")
    print(f"  MD:   {OUT_MD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
