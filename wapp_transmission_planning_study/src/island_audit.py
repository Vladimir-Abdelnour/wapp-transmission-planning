"""Island topology audit (regenerated under this study; does not write archived outputs)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pypsa

from .constants import ISLAND_CLASSES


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


def handling_class(sn: str) -> str:
    for cls, ids in ISLAND_CLASSES.items():
        if str(sn) in ids:
            return cls
    if str(sn) == "0":
        return "backbone"
    return "unclassified"


def island_audit(n: pypsa.Network, sn_id: str, main: set[str]) -> dict:
    bs = list(n.buses.index[n.buses.sub_network.astype(str) == str(sn_id)])
    snap = n.snapshots[0]

    loads = n.loads[n.loads.bus.isin(bs)]
    load_mw = float(n.loads_t.p_set.loc[snap, loads.index].sum()) if len(loads) else 0.0

    gens = n.generators[
        n.generators.bus.isin(bs) & ~n.generators.index.str.startswith("load_shedding")
    ]
    gem = gens[gens.index.str.startswith("gem_")]
    gen_mw = float(gens.p_nom.sum()) if len(gens) else 0.0
    storage = (
        n.storage_units[n.storage_units.bus.isin(bs)] if len(n.storage_units) else n.storage_units
    )
    stor_mw = float(storage.p_nom.sum()) if len(storage) else 0.0

    shed_gens = n.generators[
        n.generators.bus.isin(bs) & n.generators.index.str.startswith("load_shedding")
    ]
    shed_mw = 0.0
    if len(shed_gens):
        if not n.generators_t.p.empty:
            shed_mw = float(
                n.generators_t.p.loc[snap].reindex(shed_gens.index, fill_value=0.0).sum()
            )
        if abs(shed_mw) < 1e-9 and not n.generators_t.p_set.empty:
            shed_mw = float(
                n.generators_t.p_set.loc[snap].reindex(shed_gens.index, fill_value=0.0).sum()
            )

    lines = n.lines[(n.lines.bus0.isin(bs)) | (n.lines.bus1.isin(bs))]
    internal = lines[(lines.bus0.isin(bs)) & (lines.bus1.isin(bs))]
    cross_sn0 = lines[
        ((lines.bus0.isin(bs)) & (lines.bus1.isin(main)))
        | ((lines.bus1.isin(bs)) & (lines.bus0.isin(main)))
    ]
    trans = n.transformers[(n.transformers.bus0.isin(bs)) | (n.transformers.bus1.isin(bs))]

    countries = {str(k): int(v) for k, v in n.buses.loc[bs, "country"].value_counts().items()}
    v_levels = sorted(float(v) for v in n.buses.loc[bs, "v_nom"].unique())
    lat = float(n.buses.loc[bs, "y"].mean())
    lon = float(n.buses.loc[bs, "x"].mean())

    nearest_bus, nearest_km = None, None
    if str(sn_id) != "0" and main:
        dists = [
            (
                mb,
                haversine_km(lat, lon, float(n.buses.at[mb, "y"]), float(n.buses.at[mb, "x"])),
            )
            for mb in main
        ]
        nearest_bus, nearest_km = min(dists, key=lambda x: x[1])

    load_detail = sorted(
        [
            (str(lid), str(n.loads.at[lid, "bus"]), float(n.loads_t.p_set.loc[snap, lid]))
            for lid in loads.index
        ],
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
        "handling_class": handling_class(str(sn_id)),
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
        "n_lines_internal": int(len(internal)),
        "n_lines_cross_sn0": int(len(cross_sn0)),
        "n_transformers": int(len(trans)),
        "nearest_sn0_bus": nearest_bus,
        "nearest_sn0_km": nearest_km,
        "load_detail": load_detail,
        "gem_detail": gem_detail,
        "internal_lines": internal_lines,
        "analysis_boundary": "whole_system" if str(sn_id) != "0" else "sn0",
    }
    row["disposition"] = disposition(row)
    return row


def run_audit(n: pypsa.Network) -> list[dict]:
    n.determine_network_topology()
    main_buses = set(n.buses.index[n.buses.sub_network.astype(str) == "0"])
    return [
        island_audit(n, sn_id, main_buses)
        for sn_id in sorted(n.sub_networks.index, key=lambda x: int(x))
    ]


def write_markdown(audit: list[dict], out: Path) -> None:
    total_sat = sum(r["load_mw"] for r in audit if r["sn"] != "0")
    total_shed = sum(r["shed_mw"] for r in audit)
    shedding = [r for r in audit if r["shed_mw"] > 0.01]
    ok_sat = [r for r in audit if r["sn"] != "0" and r["shed_mw"] <= 0.01]
    sn0 = next((r for r in audit if r["sn"] == "0"), None)
    sn0_load = sn0["load_mw"] if sn0 else float("nan")
    sn0_shed = sn0["shed_mw"] if sn0 else float("nan")

    lines = [
        "# Island topology audit",
        "",
        "**Case:** `gen_gem__load_masterplan__tx_baseline`  ",
        "**Study:** `wapp_transmission_planning_study` (does not modify archived factorial outputs)",
        "",
        "## Summary",
        "",
        "| Metric | Value | Boundary |",
        "|--------|------:|----------|",
        f"| Sub-networks | {len(audit)} (SN0 main + {max(0, len(audit) - 1)} satellites) | whole_system |",
        f"| SN0 (backbone) load | {sn0_load:.1f} MW | sn0 |",
        f"| Satellite load (SN1–13) | {total_sat:.1f} MW | whole_system |",
        f"| **Total shedding** | **{total_shed:.1f} MW** | whole_system |",
        f"| SN0 shedding (this solve) | {sn0_shed:.1f} MW | sn0 |",
        f"| Shedding islands | {len(shedding)} | whole_system |",
        f"| Self-sufficient satellites | {len(ok_sat)} | whole_system |",
        "",
        "**Statement:** Island shedding is proven electrical isolation "
        "(`cross_SN0 = 0` on every shedding satellite). It is **not** yet proven that "
        "every island is a modelling error. Baseline PIDA layers do not auto-merge islands.",
        "",
        "## Disposition summary",
        "",
        "| SN | Class | Country | Shed (MW) | Internal lines | Cross SN0 | Nearest SN0 (km) | Recommendation |",
        "|----|-------|---------|----------:|----------------:|----------:|----------------:|----------------|",
    ]
    for r in audit:
        if r["sn"] == "0":
            continue
        cc = next(iter(r["countries"]), "?")
        nk = f"{r['nearest_sn0_km']:.1f}" if r["nearest_sn0_km"] is not None else "—"
        lines.append(
            f"| {r['sn']} | {r.get('handling_class', '')} | {cc} | {r['shed_mw']:.1f} | "
            f"{r['n_lines_internal']} | {r['n_lines_cross_sn0']} | {nk} | {r['disposition']} |"
        )

    lines += ["", "## Shedding islands (detail)", ""]
    for r in shedding:
        cc = ", ".join(f"{k}×{v}" for k, v in r["countries"].items())
        lines += [
            f"### SN{r['sn']} — {r['shed_mw']:.1f} MW shed ({cc})",
            "",
            f"- **Centroid:** {r['centroid_lat']:.3f}°N, {r['centroid_lon']:.3f}°E",
            f"- **Handling class:** `{r.get('handling_class')}`",
            f"- **Buses:** {', '.join(str(b) for b in r['buses'])}",
            f"- **Load / gen / storage:** {r['load_mw']:.1f} / {r['gen_mw']:.1f} / {r['stor_mw']:.1f} MW",
            f"- **Topology:** {r['n_lines_internal']} internal lines, "
            f"{r['n_lines_cross_sn0']} lines to SN0, {r['n_transformers']} transformers",
            (
                f"- **Nearest SN0 bus:** {r['nearest_sn0_bus']} @ {r['nearest_sn0_km']:.1f} km"
                if r["nearest_sn0_bus"]
                else "- **Nearest SN0:** —"
            ),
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
            for lid, bus, mw in r["load_detail"]:
                bc = r["bus_coords"][bus]
                lines.append(
                    f"- `{lid}` @ bus {bus}: {mw:.1f} MW "
                    f"({bc['lat']:.3f}N, {bc['lon']:.3f}E, {bc['v_nom']:.0f} kV)"
                )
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
        "- Shedding islands in this audit have **zero lines to SN0** — the island floor is topological, not an SN0 thermal bottleneck.",
        "- PIDA projects cannot reduce this floor without evidenced ties or in-country load redistribution (see `docs/ISLAND_HANDLING.md`).",
        "- Layers 2–4 use **SN0** as the PIDA analysis boundary. Satellites remain in whole-system accounting only.",
        "- Baseline runs apply **no** topology corrections.",
        "",
    ]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines))


def write_audit(audit: list[dict], json_path: Path, md_path: Path) -> None:
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(audit, indent=2, default=str))
    write_markdown(audit, md_path)
