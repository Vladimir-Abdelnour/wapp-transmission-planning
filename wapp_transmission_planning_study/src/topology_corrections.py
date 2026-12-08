"""Field-validated WAPP satellite topology patches (analysis layer).

Not wired into the default PIDA pipeline. ``config.yaml`` topology_corrections
flags stay off; ``src/topology.py`` is unchanged. Call
``apply_topology_case`` from Tam-review Problem I (or later, with sign-off).

Tie method (preferred over Problem B centroid → nearest SN0):
    For each satellite, add **one** synthetic branch on the shortest
    same-voltage, same-country gap between a satellite bus and the current
    backbone (the component that contains original SN0). Named anchors from
    field validation override the search when they exist and match voltage.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from typing import Any

import numpy as np
import pandas as pd
import pypsa

from .island_audit import haversine_km
from .prepare import add_load_shedding, assign_slack_and_pv, distribute_dispatch_for_pf
from .projects import _line_params_from_type

logger = logging.getLogger(__name__)

CASES = ("as_built", "topology_corrected", "topology_spatial_qa")

# Original elec.nc satellite membership (Problem B). Frozen because
# determine_network_topology() re-numbers components after each tie.
SATELLITE_BUSES: dict[str, tuple[str, ...]] = {
    "1": ("23",),
    "2": ("81", "96"),
    "3": ("102",),
    "4": ("120", "331", "492"),
    "5": ("164", "165"),
    "6": ("223",),
    "7": ("254", "255", "256", "470", "471"),
    "8": ("300", "301", "302", "303", "483"),
    "9": ("310", "312", "485", "486"),
    "10": ("336", "337", "338", "339"),
    "11": ("369", "380", "381", "503"),
    "12": ("386",),
    "13": ("407", "412"),
}

TIE_SNS = ("3", "10", "11", "1", "6", "7", "4", "9", "12", "8")
EXCLUDE_CAPTIVE_SNS = ("2", "5")
KEEP_ISOLATED_SNS = ("13",)

# Field-validated sites. sn0_bus / sat_bus are preferred anchors; the
# resolver falls back to min-gap if a named bus is missing.
TIE_PLAN: dict[str, dict[str, Any]] = {
    "1": {
        "site": "Botota CLSG 225 kV, Liberia",
        "sat_bus": "23",
        "sn0_bus": "22",
        "treatment": "TIE",
        "confidence": "medium",
        "source": "field_validation",
        "note": (
            "CLSG Yekepa–Botota–Buchanan chain. Single 225 kV OSM gap; "
            "centroid nearest SN0 (bus 22 @ 105 km) matches min-gap pair."
        ),
    },
    "3": {
        "site": "Iseyin 132/33 kV, Oyo",
        "sat_bus": "102",
        "sn0_bus": "295",
        "treatment": "TIE",
        "confidence": "medium",
        "source": "field_validation",
        "note": (
            "Same-voltage Ibadan/Iwo 132 kV bus 295 preferred over Problem B "
            "330 kV bus 480 (63 km, would need a transformer)."
        ),
    },
    "4": {
        "site": "Ibadan–Iwo–Ede/Osogbo corridor",
        "sat_bus": "492",
        "sn0_bus": "292",
        "treatment": "TIE",
        "confidence": "high",
        "source": "field_validation",
        "note": "Min-gap 132 kV pair 492–292 (~5.6 km), not centroid bus 291 @ 21 km.",
    },
    "6": {
        "site": "Sokodé CEB 161 kV (not Blitta mini-grid)",
        "sat_bus": "223",
        "sn0_bus": "217",
        "treatment": "TIE",
        "confidence": "high",
        "source": "field_validation",
        "note": (
            "Sokodé is a CEB 161 kV node. Tie 223–217 (Kara/CEB backbone). "
            "Sheikh Mohamed solar is relocated in Case 2, not here."
        ),
    },
    "7": {
        "site": "Freetown / Kingtom Karpowership cluster",
        "sat_bus": "470",
        "sn0_bus": "13",
        "treatment": "TIE",
        "confidence": "high",
        "source": "field_validation",
        "note": (
            "No SN0 bus within 5 km of Kingtom (bus 254). The cluster is already "
            "internally connected; the OSM gap is ~6 km at 161 kV between bus 470 "
            "and SN0 bus 13 (Bumbuna side). A 160 km Freetown–inland fake corridor "
            "is not added."
        ),
    },
    "8": {
        "site": "Barkin Ladi / Riyom, Plateau",
        "sat_bus": "303",
        "sn0_bus": "290",
        "treatment": "TIE",
        "confidence": "high",
        "source": "field_validation",
        "note": "Min-gap 132 kV pair 303–290 (~7.1 km), not centroid @ 37 km.",
    },
    "9": {
        "site": "Gombe/Yobe, Ashaka–Potiskum corridor",
        "sat_bus": "485",
        "sn0_bus": "477",
        "treatment": "TIE",
        "confidence": "high",
        "source": "field_validation",
        "note": "Min-gap 132 kV pair 485–477 (~8.7 km). Do not attach Dadin Kowa HPP.",
    },
    "10": {
        "site": "Amuwo-Odofin / Ojo, Lagos",
        "sat_bus": "337",
        "sn0_bus": "51",
        "treatment": "TIE",
        "confidence": "high",
        "source": "field_validation",
        "note": "Min-gap 132 kV pair 337–51 (~7.1 km); internal lines merge 336–339.",
    },
    "11": {
        "site": "Abrobakro / Bonoua–Ayamé, Côte d'Ivoire",
        "sat_bus": "380",
        "sn0_bus": "505",
        "treatment": "TIE",
        "confidence": "high",
        "source": "field_validation",
        "note": (
            "Named SN0 anchor 505 (field/Problem B). Closest SN11 bus is 380 "
            "(~15 km, same 90 kV); centroid 6 km was a centroid artefact."
        ),
    },
    "12": {
        "site": "Hiré / Divo–Taabo, Côte d'Ivoire",
        "sat_bus": "386",
        "sn0_bus": "400",
        "treatment": "TIE",
        "confidence": "high",
        "source": "field_validation",
        "note": "Orphan 90 kV bus; do not drop the 4 MW load.",
    },
}

# Problem B centroid fallback (used only if the named pair cannot be resolved).
PROBLEM_B_NEAREST_SN0: dict[str, str] = {
    "1": "22",
    "3": "480",
    "4": "291",
    "6": "217",
    "7": "13",
    "8": "290",
    "9": "477",
    "10": "51",
    "11": "505",
    "12": "400",
    "13": "173",
}

BLITTA_COORDS = (8.3078, 1.0103)  # Sheikh Mohamed solar (GEM)
AYAME_COORDS = (5.605, -3.168)
KINGTOM_COORDS = (8.49123, -13.2045)
SONICHAR_MW = 37.6
AYAME_HYDRO_MW = 50.22
NESCO_HYDRO_MW = 24.0
SN10_PROPOSED_GEN_SUBSTRING = "Snake_Island"
PLACEHOLDER_S_NOM_MVA = 500.0
DEFAULT_VOLL = 8000.0

LINE_TYPE_BY_VOLTAGE: dict[float, str] = {
    90.0: "243-AL1/39-ST1A 20.0",
    132.0: "243-AL1/39-ST1A 20.0",
    161.0: "243-AL1/39-ST1A 20.0",
    225.0: "Al/St 240/40 2-bundle 220.0",
    330.0: "Al/St 240/40 3-bundle 300.0",
}


def routing_factor_km(haversine: float) -> float:
    """Short hops get a small detour; long corridors get 1.3×."""
    if haversine < 20.0:
        return 1.20
    if haversine < 80.0:
        return 1.25
    return 1.30


def original_sn0_buses(n: pypsa.Network) -> set[str]:
    """Buses that were SN0 on the unpatched network (not currently SN0)."""
    sat = {b for buses in SATELLITE_BUSES.values() for b in buses}
    return {str(b) for b in n.buses.index if str(b) not in sat}


def current_backbone_buses(n: pypsa.Network) -> set[str]:
    n.determine_network_topology()
    seeds = [b for b in original_sn0_buses(n) if b in n.buses.index]
    if not seeds:
        raise RuntimeError("No original SN0 buses found")
    sn_id = str(n.buses.at[seeds[0], "sub_network"])
    return set(n.buses.index[n.buses.sub_network.astype(str) == sn_id].astype(str))


def original_sn_of_bus(bus: str) -> str:
    bus = str(bus)
    for sn, buses in SATELLITE_BUSES.items():
        if bus in buses:
            return sn
    return "0"


def representative_line_type(n: pypsa.Network, v_nom: float, country: str | None = None) -> str:
    lines = n.lines[np.isclose(n.lines.v_nom.astype(float), float(v_nom))]
    if country is not None and not lines.empty:
        bc = n.buses.country.astype(str)
        in_cc = lines[
            bc.reindex(lines.bus0.astype(str)).values == country
        ]
        if not in_cc.empty:
            lines = in_cc
    if not lines.empty and "type" in lines.columns:
        types = lines["type"].astype(str)
        types = types[types.ne("") & types.ne("nan")]
        if not types.empty:
            return str(types.value_counts().idxmax())
    nearest_key = min(LINE_TYPE_BY_VOLTAGE, key=lambda v: abs(v - float(v_nom)))
    return LINE_TYPE_BY_VOLTAGE[nearest_key]


def representative_s_nom_mva(
    n: pypsa.Network, v_nom: float, country: str | None = None
) -> tuple[float, str]:
    """Median s_nom of existing same-voltage lines; 500 MVA only as last resort."""
    lines = n.lines[np.isclose(n.lines.v_nom.astype(float), float(v_nom))]
    if country is not None and not lines.empty:
        bc = n.buses.country.astype(str)
        in_cc = lines[bc.reindex(lines.bus0.astype(str)).values == country]
        if not in_cc.empty:
            lines = in_cc
    if not lines.empty:
        return float(lines.s_nom.median()), "median_same_voltage_in_country_or_class"
    return PLACEHOLDER_S_NOM_MVA, "placeholder_500_mva_hypothetical"


def _min_gap_pair(
    n: pypsa.Network,
    sat_buses: list[str],
    backbone: set[str],
    prefer_same_voltage: bool = True,
) -> tuple[str, str, float, bool]:
    best: tuple[str, str, float, bool] | None = None
    for sb in sat_buses:
        if sb not in n.buses.index:
            continue
        country = str(n.buses.at[sb, "country"])
        v_sat = float(n.buses.at[sb, "v_nom"])
        lat0, lon0 = float(n.buses.at[sb, "y"]), float(n.buses.at[sb, "x"])
        for bb in backbone:
            if bb not in n.buses.index:
                continue
            if str(n.buses.at[bb, "country"]) != country:
                continue
            v_bb = float(n.buses.at[bb, "v_nom"])
            same_v = abs(v_sat - v_bb) < 0.5
            if prefer_same_voltage and not same_v:
                continue
            dist = haversine_km(lat0, lon0, float(n.buses.at[bb, "y"]), float(n.buses.at[bb, "x"]))
            if best is None or dist < best[2] - 1e-9 or (
                abs(dist - best[2]) < 1e-6 and same_v and not best[3]
            ):
                best = (sb, bb, dist, same_v)
    if best is not None:
        return best
    if prefer_same_voltage:
        return _min_gap_pair(n, sat_buses, backbone, prefer_same_voltage=False)
    raise RuntimeError(f"No backbone pair for satellite buses {sat_buses}")


def resolve_tie_pair(
    n: pypsa.Network,
    sn: str,
    backbone: set[str],
    warnings: list[str],
) -> dict[str, Any]:
    plan = TIE_PLAN[sn]
    sat_all = [b for b in SATELLITE_BUSES[sn] if b in n.buses.index]
    pref_sat = str(plan["sat_bus"])
    pref_sn0 = str(plan["sn0_bus"])
    source = str(plan["source"])
    note = str(plan["note"])
    confidence = str(plan["confidence"])

    def _ok_pair(a: str, b: str) -> bool:
        return a in n.buses.index and b in n.buses.index and b in backbone

    if _ok_pair(pref_sat, pref_sn0):
        v0 = float(n.buses.at[pref_sat, "v_nom"])
        v1 = float(n.buses.at[pref_sn0, "v_nom"])
        same_v = abs(v0 - v1) < 0.5
        dist = haversine_km(
            float(n.buses.at[pref_sat, "y"]),
            float(n.buses.at[pref_sat, "x"]),
            float(n.buses.at[pref_sn0, "y"]),
            float(n.buses.at[pref_sn0, "x"]),
        )
        bus_a, bus_b = pref_sat, pref_sn0
        if not same_v:
            alt = _min_gap_pair(n, sat_all, backbone, prefer_same_voltage=True)
            if alt[3] and alt[2] <= dist * 1.2:
                warnings.append(
                    f"SN{sn}: named pair {pref_sat}–{pref_sn0} is voltage-mismatched "
                    f"({v0:.0f}/{v1:.0f} kV); using min-gap {alt[0]}–{alt[1]} "
                    f"({alt[2]:.1f} km, same voltage)."
                )
                bus_a, bus_b, dist, same_v = alt
                source = "field_validation_min_gap_override"
    else:
        fallback = PROBLEM_B_NEAREST_SN0.get(sn)
        if fallback is None or fallback not in n.buses.index or fallback not in backbone:
            warnings.append(
                f"SN{sn}: named SN0 anchor {pref_sn0!r} not on backbone; "
                f"Problem B fallback {fallback!r} also unusable. Using min-gap search."
            )
            bus_a, bus_b, dist, same_v = _min_gap_pair(n, sat_all, backbone, True)
            source = "min_gap_search"
            confidence = "heuristic"
        else:
            warnings.append(
                f"SN{sn}: named SN0 anchor {pref_sn0!r} missing or not on backbone; "
                f"using Problem B nearest_sn0_bus={fallback}."
            )
            sat_bus = pref_sat if pref_sat in sat_all else sat_all[0]
            bus_a, bus_b = sat_bus, fallback
            dist = haversine_km(
                float(n.buses.at[bus_a, "y"]),
                float(n.buses.at[bus_a, "x"]),
                float(n.buses.at[bus_b, "y"]),
                float(n.buses.at[bus_b, "x"]),
            )
            same_v = abs(float(n.buses.at[bus_a, "v_nom"]) - float(n.buses.at[bus_b, "v_nom"])) < 0.5
            source = "nearest_sn0_heuristic"
            confidence = "heuristic"
            note = plan["note"] + " [FALLBACK: Problem B nearest_sn0_bus]"

    v_a = float(n.buses.at[bus_a, "v_nom"])
    v_b = float(n.buses.at[bus_b, "v_nom"])
    country = str(n.buses.at[bus_a, "country"])
    return {
        "sn": sn,
        "site": plan["site"],
        "bus_a": bus_a,
        "bus_b": bus_b,
        "v_nom_a": v_a,
        "v_nom_b": v_b,
        "same_voltage": bool(same_v),
        "haversine_km": float(dist),
        "country": country,
        "source": source,
        "confidence": confidence,
        "note": note,
        "treatment": plan["treatment"],
    }


def add_synthetic_tie(n: pypsa.Network, spec: dict[str, Any]) -> dict[str, Any]:
    """Add a same-voltage line, or a transformer if voltages differ."""
    bus_a = str(spec["bus_a"])
    bus_b = str(spec["bus_b"])
    dist = float(spec["haversine_km"])
    factor = routing_factor_km(dist)
    length = dist * factor
    v_a = float(n.buses.at[bus_a, "v_nom"])
    v_b = float(n.buses.at[bus_b, "v_nom"])
    country = str(n.buses.at[bus_a, "country"])
    name = f"tie_sn{spec['sn']}_{bus_a}_{bus_b}"
    if name in n.lines.index or name in n.transformers.index:
        name = name + "_x"

    out = dict(spec)
    out["line_id"] = name
    out["routing_factor"] = factor
    out["length_km"] = length
    out["branch_kind"] = "line"

    if abs(v_a - v_b) < 0.5:
        v_nom = v_a
        line_type = representative_line_type(n, v_nom, country)
        s_nom, s_src = representative_s_nom_mva(n, v_nom, country)
        if line_type in n.line_types.index:
            r, x, type_s_nom = _line_params_from_type(n, line_type, length, 1.0, v_nom)
            # Keep thermal rating conservative vs type formula (use the smaller).
            s_nom = min(s_nom, float(type_s_nom)) if s_src != "placeholder_500_mva_hypothetical" else float(type_s_nom)
        else:
            # ~0.3 Ω/km x, tiny r — documented fallback if type table misses.
            x = 0.3 * length
            r = 0.03 * length
        n.add(
            "Line",
            name,
            bus0=bus_a,
            bus1=bus_b,
            type=line_type if line_type in n.line_types.index else "",
            length=length,
            num_parallel=1.0,
            v_nom=v_nom,
            r=r,
            x=x,
            s_nom=s_nom,
            s_max_pu=1.0,
        )
        n.lines.at[name, "r"] = r
        n.lines.at[name, "x"] = x
        n.lines.at[name, "s_nom"] = s_nom
        out.update(
            {
                "v_nom": v_nom,
                "line_type": line_type,
                "s_nom_mva": float(s_nom),
                "s_nom_source": s_src,
                "r_ohm": float(r),
                "x_ohm": float(x),
            }
        )
    else:
        # Voltage mismatch: transformer, not a fake AC line.
        s_nom = 2000.0
        x = 0.1
        tx_name = f"tie_tx_sn{spec['sn']}_{bus_a}_{bus_b}"
        n.add(
            "Transformer",
            tx_name,
            bus0=bus_a,
            bus1=bus_b,
            x=x,
            s_nom=s_nom,
            type="",
        )
        out.update(
            {
                "line_id": tx_name,
                "branch_kind": "transformer",
                "v_nom": v_a,
                "line_type": "transformer",
                "s_nom_mva": s_nom,
                "s_nom_source": "copied_existing_transformer_2000_mva",
                "r_ohm": 0.0,
                "x_ohm": x,
                "note": spec["note"] + " [voltage mismatch → transformer]",
            }
        )
    return out


def get_tie_spec(n: pypsa.Network | None = None) -> pd.DataFrame:
    """Return the tie-line manifest.

    Without a network, returns the planned named-anchor table.
    With a network, resolves actual bus pairs against the current backbone.
    """
    if n is None:
        rows = []
        for sn in TIE_SNS:
            p = TIE_PLAN[sn]
            rows.append(
                {
                    "sn": sn,
                    "site": p["site"],
                    "bus_a": p["sat_bus"],
                    "bus_b": p["sn0_bus"],
                    "v_nom": np.nan,
                    "length_km": np.nan,
                    "source": p["source"],
                    "confidence": p["confidence"],
                    "note": p["note"],
                    "resolved": False,
                }
            )
        return pd.DataFrame(rows)

    warnings: list[str] = []
    backbone = current_backbone_buses(n)
    rows = []
    for sn in TIE_SNS:
        spec = resolve_tie_pair(n, sn, backbone, warnings)
        spec["length_km"] = spec["haversine_km"] * routing_factor_km(spec["haversine_km"])
        spec["v_nom"] = spec["v_nom_a"] if spec["same_voltage"] else spec["v_nom_a"]
        spec["resolved"] = True
        rows.append(spec)
    df = pd.DataFrame(rows)
    df.attrs["warnings"] = warnings
    return df


def exclude_captive_subnetworks(n: pypsa.Network, sn_ids: list[str] | None = None) -> pypsa.Network:
    """Zero loads on captive islands (SN2, SN5) without deleting buses or lines."""
    sn_ids = [str(s) for s in (sn_ids if sn_ids is not None else EXCLUDE_CAPTIVE_SNS)]
    snap = n.snapshots[0]
    report: list[dict[str, Any]] = []
    for sn in sn_ids:
        buses = [b for b in SATELLITE_BUSES.get(sn, ()) if b in n.buses.index]
        loads = n.loads[n.loads.bus.astype(str).isin(buses)]
        load_mw = 0.0
        if len(loads):
            load_mw = float(n.loads_t.p_set.loc[snap, loads.index].sum())
            n.loads_t.p_set.loc[snap, loads.index] = 0.0
            if hasattr(n.loads_t, "q_set") and not n.loads_t.q_set.empty:
                shared = [c for c in loads.index if c in n.loads_t.q_set.columns]
                if shared:
                    n.loads_t.q_set.loc[snap, shared] = 0.0
        gens = n.generators[
            n.generators.bus.astype(str).isin(buses)
            & ~n.generators.index.str.startswith("load_shedding")
        ]
        gen_mw = float(gens.p_nom.sum()) if len(gens) else 0.0
        report.append(
            {
                "sn": sn,
                "n_buses": len(buses),
                "buses": ";".join(buses),
                "load_mw_zeroed": round(load_mw, 3),
                "gen_mw_retained": round(gen_mw, 3),
                "action": "zero_loads_keep_buses_gens",
                "reason": (
                    "ALSCON captive smelter (grid ties incomplete)"
                    if sn == "2"
                    else "Badaguichiri cement captive (future export only)"
                    if sn == "5"
                    else "excluded_captive"
                ),
            }
        )
    n.meta = dict(n.meta or {})
    n.meta["excluded_captive"] = report
    return n


def _add_or_increment_load(n: pypsa.Network, bus: str, add_mw: float, new_id: str) -> str:
    """Add MW to an existing load on ``bus``, or create a load with p_set time series."""
    snap = n.snapshots[0]
    existing = n.loads.index[n.loads.bus.astype(str) == str(bus)]
    if len(existing):
        tgt_id = existing[0]
        n.loads_t.p_set.at[snap, tgt_id] = float(n.loads_t.p_set.at[snap, tgt_id]) + add_mw
        return str(tgt_id)
    n.add("Load", new_id, bus=str(bus), p_set=add_mw)
    if new_id not in n.loads_t.p_set.columns:
        n.loads_t.p_set[new_id] = 0.0
    n.loads_t.p_set.at[snap, new_id] = add_mw
    if hasattr(n.loads_t, "q_set") and not n.loads_t.q_set.empty:
        if new_id not in n.loads_t.q_set.columns:
            n.loads_t.q_set[new_id] = 0.0
    return new_id


def redistribute_concentrated_loads(n: pypsa.Network, rules: dict[str, Any] | None = None) -> pypsa.Network:
    """Case 2: SN3 cap-and-spread; SN10 split of bus 336 across 336–339."""
    rules = rules or {}
    snap = n.snapshots[0]
    changes: list[dict[str, Any]] = []
    # Spread onto original SN0 only — not onto other just-tied satellite buses.
    backbone = original_sn0_buses(n)

    # --- SN3: cap Iseyin, spread excess to nearest in-country backbone loads ---
    bus_102 = "102"
    if bus_102 in n.loads.bus.astype(str).values:
        load_ids = n.loads.index[n.loads.bus.astype(str) == bus_102]
        current = float(n.loads_t.p_set.loc[snap, load_ids].sum())
        country = str(n.buses.at[bus_102, "country"])
        lat, lon = float(n.buses.at[bus_102, "y"]), float(n.buses.at[bus_102, "x"])
        candidates = []
        for b in backbone:
            if str(n.buses.at[b, "country"]) != country or b == bus_102:
                continue
            d = haversine_km(lat, lon, float(n.buses.at[b, "y"]), float(n.buses.at[b, "x"]))
            bus_loads = n.loads[n.loads.bus.astype(str) == str(b)]
            mw = float(n.loads_t.p_set.loc[snap, bus_loads.index].sum()) if len(bus_loads) else 0.0
            candidates.append((d, b, mw))
        candidates.sort()
        n_near = int(rules.get("sn3_n_neighbors", 5))
        with_load = [c for c in candidates if c[2] > 1e-6]
        neighbors = (with_load or candidates)[:n_near]
        neighbor_loads = [mw for _, _, mw in neighbors if mw > 1e-6]
        median_mw = float(np.median(neighbor_loads)) if neighbor_loads else 20.0
        keep = float(rules.get("sn3_keep_mw", median_mw))
        keep = max(5.0, min(current, keep))
        excess = current - keep
        if excess > 1e-6 and neighbors:
            weights = np.array([max(mw, 1.0) for _, _, mw in neighbors], dtype=float)
            weights = weights / weights.sum()
            # Scale down loads on bus 102
            scale = keep / current if current > 0 else 1.0
            n.loads_t.p_set.loc[snap, load_ids] = n.loads_t.p_set.loc[snap, load_ids] * scale
            for (dist, tgt, mw0), w in zip(neighbors, weights):
                add_mw = excess * float(w)
                tgt_id = _add_or_increment_load(n, str(tgt), add_mw, f"redistributed_sn3_{tgt}")
                changes.append(
                    {
                        "rule": "sn3_iseyin_cap_and_spread",
                        "from_bus": bus_102,
                        "to_bus": tgt,
                        "to_load_id": str(tgt_id),
                        "mw_moved": round(add_mw, 3),
                        "neighbor_distance_km": round(dist, 2),
                        "neighbor_load_before_mw": round(mw0, 3),
                    }
                )
            changes.append(
                {
                    "rule": "sn3_iseyin_cap_and_spread",
                    "from_bus": bus_102,
                    "to_bus": bus_102,
                    "to_load_id": ";".join(str(x) for x in load_ids),
                    "mw_moved": round(keep - current, 3),
                    "neighbor_distance_km": 0.0,
                    "neighbor_load_before_mw": round(current, 3),
                    "keep_mw": round(keep, 3),
                    "excess_mw": round(excess, 3),
                    "method": f"median of {len(neighbors)} nearest {country} backbone bus loads",
                }
            )

    # --- SN10: split bus 336 load equally across 336–339 ---
    cluster = [b for b in SATELLITE_BUSES["10"] if b in n.buses.index]
    bus_336 = "336"
    if bus_336 in n.loads.bus.astype(str).values and cluster:
        load_ids = n.loads.index[n.loads.bus.astype(str) == bus_336]
        current = float(n.loads_t.p_set.loc[snap, load_ids].sum())
        share = current / len(cluster)
        scale = share / current if current > 0 else 1.0
        n.loads_t.p_set.loc[snap, load_ids] = n.loads_t.p_set.loc[snap, load_ids] * scale
        changes.append(
            {
                "rule": "sn10_equal_split_bus336",
                "from_bus": bus_336,
                "to_bus": bus_336,
                "to_load_id": ";".join(str(x) for x in load_ids),
                "mw_moved": round(share - current, 3),
                "neighbor_distance_km": 0.0,
                "neighbor_load_before_mw": round(current, 3),
            }
        )
        for tgt in cluster:
            if tgt == bus_336:
                continue
            tgt_id = _add_or_increment_load(n, str(tgt), share, f"redistributed_sn10_{tgt}")
            changes.append(
                {
                    "rule": "sn10_equal_split_bus336",
                    "from_bus": bus_336,
                    "to_bus": tgt,
                    "to_load_id": str(tgt_id),
                    "mw_moved": round(share, 3),
                    "neighbor_distance_km": round(
                        haversine_km(
                            float(n.buses.at[bus_336, "y"]),
                            float(n.buses.at[bus_336, "x"]),
                            float(n.buses.at[tgt, "y"]),
                            float(n.buses.at[tgt, "x"]),
                        ),
                        2,
                    ),
                    "neighbor_load_before_mw": np.nan,
                }
            )

    n.meta = dict(n.meta or {})
    n.meta["load_redistribution"] = changes
    return n


def _nearest_bus(
    n: pypsa.Network,
    lat: float,
    lon: float,
    country: str | None = None,
    allowed: set[str] | None = None,
    max_km: float | None = None,
) -> tuple[str, float]:
    best = None
    for b, row in n.buses.iterrows():
        bs = str(b)
        if allowed is not None and bs not in allowed:
            continue
        if country is not None and str(row.country) != country:
            continue
        d = haversine_km(lat, lon, float(row.y), float(row.x))
        if max_km is not None and d > max_km:
            continue
        if best is None or d < best[1]:
            best = (bs, d)
    if best is None:
        raise RuntimeError(f"No bus near ({lat},{lon}) country={country}")
    return best


def relocate_misplaced_generators(n: pypsa.Network, moves: list[dict[str, Any]] | None = None) -> pypsa.Network:
    """Case 2 generator QA: SN6 Blitta snap, SN11 Ayamé restore, SN10 proposed flag, optionals."""
    report: list[dict[str, Any]] = []
    original_backbone = original_sn0_buses(n)

    # SN6: Sheikh Mohamed 50 MW is on Sokodé (223), plant is near Blitta.
    # Search original SN0 buses only — after the Sokodé tie, bus 223 is on the
    # backbone but is still the wrong geographic snap.
    sheikh = [
        g
        for g in n.generators.index
        if "Sheikh_Mohamed" in str(g)
    ]
    try:
        target, dist = _nearest_bus(
            n,
            BLITTA_COORDS[0],
            BLITTA_COORDS[1],
            country="TG",
            allowed=original_backbone,
            max_km=15.0,
        )
        method = "sn0_within_15km_of_plant"
    except RuntimeError:
        target, dist = _nearest_bus(
            n,
            BLITTA_COORDS[0],
            BLITTA_COORDS[1],
            country="TG",
            allowed=original_backbone,
        )
        method = "nearest_original_sn0_tg_bus_no_bus_within_15km"
        logger.warning(
            "SN6: no original SN0 bus within 15 km of Blitta (8.31N, 1.01E); "
            "moving Sheikh Mohamed to nearest original SN0 TG bus %s (%.1f km).",
            target,
            dist,
        )
    for g in sheikh:
        old_bus = str(n.generators.at[g, "bus"])
        n.generators.at[g, "bus"] = target
        report.append(
            {
                "generator": g,
                "action": "relocate",
                "from_bus": old_bus,
                "to_bus": target,
                "p_nom_mw": float(n.generators.at[g, "p_nom"]),
                "distance_km": round(dist, 2),
                "status": "operating_mislocated",
                "reason": (
                    f"GEM snapped Sheikh Mohamed (Blitta {BLITTA_COORDS}) onto Sokodé bus 223; "
                    f"{method}"
                ),
            }
        )

    # SN10: Snake Island / Amuwo-area 20 MW solar — proposed, not operating.
    sn10_buses = set(SATELLITE_BUSES["10"])
    for g in list(n.generators.index):
        if str(g).startswith("load_shedding"):
            continue
        if SN10_PROPOSED_GEN_SUBSTRING not in str(g):
            continue
        if str(n.generators.at[g, "bus"]) not in sn10_buses and original_sn_of_bus(
            str(n.generators.at[g, "bus"])
        ) not in {"10", "0"}:
            continue
        old_p = float(n.generators.at[g, "p_nom"])
        n.generators.at[g, "p_nom"] = 0.0
        report.append(
            {
                "generator": g,
                "action": "zero_p_nom",
                "from_bus": str(n.generators.at[g, "bus"]),
                "to_bus": str(n.generators.at[g, "bus"]),
                "p_nom_mw": old_p,
                "distance_km": 0.0,
                "status": "proposed_not_operating",
                "reason": "Snake Island / Amuwo IPP-class solar treated as non-operating in Case 2",
            }
        )

    # SN11: native Ayamé I+II (~50 MW ror) was on bus 369 and dropped by GEM.
    ayame_bus = "369" if "369" in n.buses.index else None
    if ayame_bus is None:
        try:
            ayame_bus, _ = _nearest_bus(n, AYAME_COORDS[0], AYAME_COORDS[1], country="CI")
        except RuntimeError:
            ayame_bus = None
    already = any("Ayame" in str(g) or "Ayamé" in str(g) for g in n.generators.index)
    if ayame_bus is not None and not already:
        gname = "restored_Ayame_I_II_hydro"
        n.add(
            "Generator",
            gname,
            bus=str(ayame_bus),
            p_nom=AYAME_HYDRO_MW,
            carrier="hydro",
            marginal_cost=0.0,
            p_nom_extendable=False,
            control="PQ",
        )
        d = haversine_km(
            AYAME_COORDS[0],
            AYAME_COORDS[1],
            float(n.buses.at[ayame_bus, "y"]),
            float(n.buses.at[ayame_bus, "x"]),
        )
        report.append(
            {
                "generator": gname,
                "action": "restore_native_hydro",
                "from_bus": "native:16 hydro @ 369 (dropped by GEM)",
                "to_bus": ayame_bus,
                "p_nom_mw": AYAME_HYDRO_MW,
                "distance_km": round(d, 2),
                "status": "operating_restored",
                "reason": "Native elec.nc has 50.22 MW ror hydro on bus 369 (Ayamé I+II); GEM omitted it",
            }
        )

    # SN8 optional NESCO hydro (field suggestion 20–26 MW).
    nesco_bus = "303" if "303" in n.buses.index else SATELLITE_BUSES["8"][0]
    n.add(
        "Generator",
        "optional_nesco_plateau_hydro",
        bus=str(nesco_bus),
        p_nom=NESCO_HYDRO_MW,
        carrier="hydro",
        marginal_cost=0.0,
        p_nom_extendable=False,
        control="PQ",
    )
    report.append(
        {
            "generator": "optional_nesco_plateau_hydro",
            "action": "add_optional",
            "from_bus": "",
            "to_bus": nesco_bus,
            "p_nom_mw": NESCO_HYDRO_MW,
            "distance_km": 0.0,
            "status": "optional_field_suggestion",
            "reason": "NESCO Plateau hydro ~20–26 MW (midpoint 24 MW); not in GEM extract",
        }
    )

    # SN13: SONICHAR ~37.6 MW on Zone Nord only (never tie to SN0).
    sonichar_bus = "407" if "407" in n.buses.index else SATELLITE_BUSES["13"][0]
    n.add(
        "Generator",
        "optional_sonichar_zone_nord",
        bus=str(sonichar_bus),
        p_nom=SONICHAR_MW,
        carrier="coal",
        marginal_cost=50.0,
        p_nom_extendable=False,
        control="PQ",
    )
    report.append(
        {
            "generator": "optional_sonichar_zone_nord",
            "action": "add_optional",
            "from_bus": "native C49 coal 37.60 MW @ 407 (dropped by GEM)",
            "to_bus": sonichar_bus,
            "p_nom_mw": SONICHAR_MW,
            "distance_km": 0.0,
            "status": "optional_zone_nord_only",
            "reason": "SONICHAR / Anou Araren ~37.6 MW restored on SN13; must not connect to SN0",
        }
    )

    if moves:
        for mv in moves:
            report.append(dict(mv))

    n.meta = dict(n.meta or {})
    n.meta["gen_relocation"] = report
    return n


def refresh_island_dispatch(n: pypsa.Network, voll: float = DEFAULT_VOLL) -> dict[str, Any]:
    """Recompute topology, shedding generators, proportional p_set, slack."""
    n.determine_network_topology()
    add_load_shedding(n, voll)
    snap = n.snapshots[0]
    if n.generators_t.p_set.empty:
        n.generators_t.p_set = pd.DataFrame(0.0, index=n.snapshots, columns=n.generators.index)
    else:
        missing = [g for g in n.generators.index if g not in n.generators_t.p_set.columns]
        for g in missing:
            n.generators_t.p_set[g] = 0.0
        n.generators_t.p_set.loc[snap] = 0.0
    dispatch = distribute_dispatch_for_pf(n)
    slack = assign_slack_and_pv(n)
    n.calculate_dependent_values()
    return {"dispatch": dispatch, "slack": slack}


def apply_ties(n: pypsa.Network) -> tuple[pypsa.Network, pd.DataFrame, list[str]]:
    """Add field-validated ties in the documented priority order."""
    warnings: list[str] = []
    rows: list[dict[str, Any]] = []
    for sn in TIE_SNS:
        backbone = current_backbone_buses(n)
        sat = set(SATELLITE_BUSES[sn])
        if sat & backbone:
            warnings.append(f"SN{sn} already on backbone before its tie; skipping.")
            continue
        spec = resolve_tie_pair(n, sn, backbone, warnings)
        added = add_synthetic_tie(n, spec)
        n.determine_network_topology()
        backbone_after = current_backbone_buses(n)
        merged = bool(sat & backbone_after)
        added["merged_into_backbone"] = merged
        if not merged:
            warnings.append(f"SN{sn} did not merge into backbone after tie {added['line_id']}.")
        n_sn = int(n.sub_networks.shape[0])
        added["n_sub_networks_after_tie"] = n_sn
        rows.append(added)
        logger.info(
            "Tied SN%s %s–%s (%.1f km, %s); sub_networks now %d; merged=%s",
            sn,
            added["bus_a"],
            added["bus_b"],
            added["length_km"],
            added["branch_kind"],
            n_sn,
            merged,
        )
    return n, pd.DataFrame(rows), warnings


def assert_expected_components(n: pypsa.Network, case: str) -> dict[str, Any]:
    n.determine_network_topology()
    backbone = current_backbone_buses(n)
    sn13 = set(SATELLITE_BUSES["13"])
    sn2 = set(SATELLITE_BUSES["2"])
    sn5 = set(SATELLITE_BUSES["5"])
    sn6 = set(SATELLITE_BUSES["6"])
    sn7 = set(SATELLITE_BUSES["7"])
    n_sn = int(n.sub_networks.shape[0])
    info = {
        "case": case,
        "n_sub_networks": n_sn,
        "sn13_isolated": not bool(sn13 & backbone),
        "sn2_not_backbone": not bool(sn2 & backbone),
        "sn5_not_backbone": not bool(sn5 & backbone),
        "sn6_on_backbone": bool(sn6 & backbone),
        "sn7_on_backbone": bool(sn7 & backbone),
        "bus_223_on_backbone": "223" in backbone,
        "bus_254_on_backbone": "254" in backbone,
        "bus_471_on_backbone": "471" in backbone,
    }
    if case in {"topology_corrected", "topology_spatial_qa"}:
        if not info["sn13_isolated"]:
            raise AssertionError("SN13 (Agadez) was tied to SN0 — forbidden")
        if not info["sn6_on_backbone"] or not info["bus_223_on_backbone"]:
            raise AssertionError("SN6 / bus 223 did not merge into the backbone")
        if not info["sn7_on_backbone"] or not info["bus_254_on_backbone"]:
            raise AssertionError("SN7 / bus 254 cluster did not merge into the backbone")
        if not info["sn2_not_backbone"] or not info["sn5_not_backbone"]:
            raise AssertionError("SN2/SN5 should remain separate captive pockets")
        # Original SN0 + SN2 + SN5 + SN13 = 4. Extra fragments would be a bug.
        if n_sn > 4:
            logger.warning("Case %s has %d sub-networks (expected 4).", case, n_sn)
    return info


def apply_topology_case(n: pypsa.Network, case: str) -> pypsa.Network:
    """Apply a named topology case. Returns a copy; does not mutate ``n``."""
    if case not in CASES:
        raise ValueError(f"case must be one of {CASES}, got {case!r}")
    out = n.copy()
    report: dict[str, Any] = {"case": case, "warnings": [], "ties": None}

    if case == "as_built":
        refresh_island_dispatch(out)
        report["component_check"] = assert_expected_components(out, case)
        out.meta = dict(out.meta or {})
        out.meta["topology_case"] = report
        return out

    out, ties, warnings = apply_ties(out)
    report["ties"] = ties.to_dict(orient="records") if not ties.empty else []
    report["warnings"].extend(warnings)
    exclude_captive_subnetworks(out, list(EXCLUDE_CAPTIVE_SNS))
    if case == "topology_spatial_qa":
        redistribute_concentrated_loads(out)
        relocate_misplaced_generators(out)
    refresh_island_dispatch(out)
    report["component_check"] = assert_expected_components(out, case)
    out.meta = dict(out.meta or {})
    out.meta["topology_case"] = report
    for w in report["warnings"]:
        logger.warning("%s", w)
    return out


def shedding_by_original_sn(n: pypsa.Network) -> pd.DataFrame:
    """Island-floor shedding mapped back onto original SN1–13 bus sets."""
    snap = n.snapshots[0]
    n.determine_network_topology()
    shed_gens = n.generators[n.generators.index.str.startswith("load_shedding")]
    if n.generators_t.p_set.empty:
        shed_p = pd.Series(0.0, index=shed_gens.index)
    else:
        shed_p = n.generators_t.p_set.loc[snap].reindex(shed_gens.index, fill_value=0.0)
    shed_by_bus = pd.Series(0.0, index=n.buses.index.astype(str), dtype=float)
    for g, mw in shed_p.items():
        bus = str(n.generators.at[g, "bus"])
        if bus in shed_by_bus.index:
            shed_by_bus.at[bus] += float(mw)

    load = n.loads_t.p_set.loc[snap]
    gen = n.generators[~n.generators.index.str.startswith("load_shedding")]
    rows = []
    backbone = current_backbone_buses(n)
    for sn in ["0"] + [str(i) for i in range(1, 14)]:
        if sn == "0":
            buses = [b for b in original_sn0_buses(n) if b in n.buses.index]
        else:
            buses = [b for b in SATELLITE_BUSES[sn] if b in n.buses.index]
        load_ids = n.loads.index[n.loads.bus.astype(str).isin(buses)]
        load_mw = float(load.reindex(load_ids, fill_value=0.0).sum()) if len(load_ids) else 0.0
        gens = gen[gen.bus.astype(str).isin(buses)]
        gen_mw = float(gens.p_nom.sum()) if len(gens) else 0.0
        stor_mw = 0.0
        if len(n.storage_units):
            st = n.storage_units[n.storage_units.bus.astype(str).isin(buses)]
            stor_mw = float(st.p_nom.sum()) if len(st) else 0.0
        sn_now = (
            str(n.buses.at[buses[0], "sub_network"]) if buses else ""
        )
        on_bb = bool(set(buses) & backbone) if buses else False
        rows.append(
            {
                "sn": sn,
                "n_buses": len(buses),
                "current_sub_network": sn_now,
                "on_backbone": on_bb,
                "load_mw": round(load_mw, 3),
                "gen_mw": round(gen_mw, 3),
                "stor_mw": round(stor_mw, 3),
                "shed_mw": round(float(shed_by_bus.reindex(buses, fill_value=0.0).sum()), 3),
            }
        )
    return pd.DataFrame(rows)


def graph_component_count(n: pypsa.Network, include_transformers: bool = True) -> int:
    adj: dict[str, set[str]] = defaultdict(set)
    for _, row in n.lines.iterrows():
        b0, b1 = str(row.bus0), str(row.bus1)
        adj[b0].add(b1)
        adj[b1].add(b0)
    if include_transformers:
        for _, row in n.transformers.iterrows():
            b0, b1 = str(row.bus0), str(row.bus1)
            adj[b0].add(b1)
            adj[b1].add(b0)
    seen: set[str] = set()
    n_comp = 0
    for bus in n.buses.index.astype(str):
        if bus in seen:
            continue
        n_comp += 1
        stack = [bus]
        while stack:
            b = stack.pop()
            if b in seen:
                continue
            seen.add(b)
            stack.extend(adj.get(b, set()))
    return n_comp
