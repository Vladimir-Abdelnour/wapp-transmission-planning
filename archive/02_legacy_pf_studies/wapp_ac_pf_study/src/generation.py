"""Generation-dataset mapping: keep PyPSA-Earth gens or replace with GEM inventory."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pypsa

from .util import evidence


def _haversine_km(lat0, lon0, lat1, lon1) -> float:
    r = 6371.0
    p0, p1 = np.radians(lat0), np.radians(lat1)
    dp = np.radians(lat1 - lat0)
    dl = np.radians(lon1 - lon0)
    a = np.sin(dp / 2) ** 2 + np.cos(p0) * np.cos(p1) * np.sin(dl / 2) ** 2
    return float(2 * r * np.arcsin(np.sqrt(min(1.0, a))))


_FUEL_TO_CARRIER = {
    "gas": "gas",
    "fossil gas": "gas",
    "natural gas": "gas",
    "oil": "oil",
    "coal": "coal",
    "hydro": "hydro",
    "conventional storage": "hydro",
    "solar": "solar",
    "wind": "onwind",
    "onshore": "onwind",
    "biomass": "biomass",
    "bioenergy": "biomass",
}


def _carrier_from_fuel(fuel: str) -> str:
    s = (fuel or "").strip().lower()
    for k, v in _FUEL_TO_CARRIER.items():
        if k in s:
            return v
    if "gas" in s:
        return "gas"
    if "oil" in s or "diesel" in s or "liquid" in s:
        return "oil"
    if "pv" in s or "solar" in s:
        return "solar"
    if "hydro" in s or "storage" in s:
        return "hydro"
    return "other"


def apply_generation_dataset(
    n: pypsa.Network,
    dataset: str,
    cfg: dict[str, Any],
    plants_csv: str | None = None,
) -> dict[str, Any]:
    """
    dataset='pypsa': keep generators/storage from base network (fact_from_source).
    dataset='gem': remove ordinary generators; keep storage; add GEM plants.
    """
    meta: dict[str, Any] = {
        "dataset": dataset,
        "evidence": [],
        "p_nom_mw_before": float(n.generators.p_nom.sum()),
        "storage_p_nom_mw": float(n.storage_units.p_nom.sum()) if len(n.storage_units) else 0.0,
        "n_generators_before": int(len(n.generators)),
    }

    if dataset == "pypsa":
        meta["evidence"].append(
            evidence(
                cfg["evidence_tags"]["source_data"],
                "Retained PyPSA-Earth generators and storage units from elec.nc.",
            )
        )
        meta["p_nom_mw_after"] = float(n.generators.p_nom.sum())
        return meta

    if dataset != "gem":
        raise ValueError(f"Unknown generation dataset {dataset!r}")

    from pathlib import Path

    csv_path = Path(plants_csv or cfg["paths"]["custom_powerplants_csv"])
    if not csv_path.is_absolute():
        from .config import study_root

        csv_path = study_root(cfg) / csv_path
    plants = pd.read_csv(csv_path)
    meta["evidence"].append(
        evidence(
            cfg["evidence_tags"]["source_data"],
            "GEM custom_powerplants.csv replaces ordinary generators; storage retained.",
            source=str(csv_path),
        )
    )
    meta["evidence"].append(
        evidence(
            cfg["evidence_tags"]["notebook_impl"],
            "Nearest in-country bus ≤150 km assignment inherited from corrected WAPP study "
            "(not the paper's Sadeghian statistical assignment).",
        )
    )

    # Drop ordinary generators; keep load_shedding if present
    drop = [g for g in n.generators.index if not str(g).startswith("load_shedding")]
    for g in drop:
        n.remove("Generator", g)

    gem_cfg = cfg.get("gem", {})
    max_km = float(gem_cfg.get("max_bus_distance_km", 150.0))
    mc_vre = float(gem_cfg.get("marginal_cost_vre", 0.0))
    mc_th = float(gem_cfg.get("marginal_cost_thermal", 50.0))

    assigned = 0
    skipped = []
    added_mw = 0.0
    for i, row in plants.iterrows():
        country = str(row["Country"])
        cap = float(row["Capacity"])
        lat, lon = float(row["lat"]), float(row["lon"])
        buses = n.buses[n.buses.country == country]
        if buses.empty:
            skipped.append({"name": row["Name"], "reason": f"no buses in {country}"})
            continue
        dist = buses.apply(
            lambda r: _haversine_km(lat, lon, float(r.y), float(r.x)), axis=1
        )
        bus = str(dist.idxmin())
        if float(dist.loc[bus]) > max_km:
            skipped.append(
                {
                    "name": row["Name"],
                    "reason": f"nearest bus {float(dist.loc[bus]):.1f} km > {max_km}",
                }
            )
            continue
        carrier = _carrier_from_fuel(str(row.get("Fueltype", "")))
        mc = mc_vre if carrier in ("hydro", "solar", "onwind") else mc_th
        name = f"gem_{i}_{str(row['Name'])[:40]}".replace(" ", "_")
        while name in n.generators.index:
            name = name + "_x"
        n.add(
            "Generator",
            name,
            bus=bus,
            p_nom=cap,
            p_nom_extendable=False,
            carrier=carrier,
            marginal_cost=mc,
            control="PQ",
        )
        assigned += 1
        added_mw += cap

    meta["n_assigned"] = assigned
    meta["n_skipped"] = len(skipped)
    meta["skipped_sample"] = skipped[:20]
    meta["p_nom_mw_after"] = float(n.generators.p_nom.sum())
    meta["gem_assigned_mw"] = added_mw
    meta["evidence"].append(
        evidence(
            cfg["evidence_tags"]["assumption"],
            f"Marginal costs: VRE/hydro={mc_vre}, other={mc_th} €/MWh (study convention).",
        )
    )
    return meta
