"""Load-dataset mapping: native PyPSA-Earth peak vs Master Plan national peaks."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import pypsa
import yaml

from .util import evidence


def load_national_peaks(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(Path(path).read_text())
    if "peak_mw" not in data:
        raise ValueError(f"{path} missing peak_mw")
    return data


def country_load_mw(n: pypsa.Network) -> pd.Series:
    sn = n.snapshots[0]
    load = n.loads_t.p_set.loc[sn]
    countries = n.buses.loc[n.loads.bus, "country"].values
    return load.groupby(countries).sum().sort_values(ascending=False)


def apply_load_dataset(
    n: pypsa.Network,
    dataset: str,
    cfg: dict[str, Any],
    peaks_yaml: str | Path | None = None,
) -> dict[str, Any]:
    """
    dataset='pypsa': keep snapshot loads from elec.nc.
    dataset='masterplan': scale country totals to national_peak_mw.yaml.
    """
    sn = n.snapshots[0]
    before_total = float(n.loads_t.p_set.loc[sn].sum())
    meta: dict[str, Any] = {
        "dataset": dataset,
        "snapshot": str(sn),
        "load_mw_before": before_total,
        "evidence": [],
    }

    if dataset == "pypsa":
        meta["evidence"].append(
            evidence(
                cfg["evidence_tags"]["source_data"],
                "Demand left at PyPSA-Earth / GEGIS peak-snapshot totals from elec.nc.",
            )
        )
        meta["load_mw_after"] = before_total
        meta["by_country_mw"] = country_load_mw(n).to_dict()
        return meta

    if dataset != "masterplan":
        raise ValueError(f"Unknown load dataset {dataset!r}")

    from .config import study_root

    path = Path(peaks_yaml or cfg["paths"]["national_peaks_yaml"])
    if not path.is_absolute():
        path = study_root(cfg) / path
    meta_src = load_national_peaks(path)
    peaks = {str(k): float(v) for k, v in meta_src["peak_mw"].items()}

    before = country_load_mw(n)
    load = n.loads_t.p_set.loc[sn].copy()
    load_bus_country = n.buses.loc[n.loads.bus, "country"]
    scale_by_country: dict[str, float] = {}
    for c in before.index:
        target = peaks.get(str(c))
        if target is None or before[c] <= 0:
            scale_by_country[str(c)] = 1.0
            continue
        scale_by_country[str(c)] = float(target) / float(before[c])

    factors = load_bus_country.map(scale_by_country).astype(float)
    n.loads_t.p_set.loc[sn] = load * factors.values

    # Scale q_set if present and non-empty
    if hasattr(n.loads_t, "q_set") and not n.loads_t.q_set.empty:
        q = n.loads_t.q_set.loc[sn]
        n.loads_t.q_set.loc[sn] = q * factors.values

    after = country_load_mw(n)
    meta["load_mw_after"] = float(n.loads_t.p_set.loc[sn].sum())
    meta["scale_by_country"] = scale_by_country
    meta["by_country_mw"] = after.to_dict()
    meta["source"] = meta_src.get("source")
    meta["evidence"].append(
        evidence(
            cfg["evidence_tags"]["paper_project"],
            "Country peaks from ECOWAS/WAPP Master Plan Vol.1 Table 1 (2018 potential peak).",
            source=str(path),
        )
    )
    meta["evidence"].append(
        evidence(
            cfg["evidence_tags"]["notebook_impl"],
            "Within-country spatial shares preserved from PyPSA-Earth (corrected-study method).",
        )
    )
    return meta
