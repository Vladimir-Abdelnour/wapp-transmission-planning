"""Load-dataset mapping: PyPSA-Earth peak, Master Plan peaks, and ~16 GW WAPP peak."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import pypsa
import yaml

from .config import study_root
from .output_layout import TAM_REVIEW_DIR
from .util import evidence, public_path

# D2 in the Tam load-case note: Master Plan regional total scaled toward 16 GW.
WAPP_PEAK_FACTOR = 16.0 / 15.2
LOAD_DATASETS = ("pypsa", "masterplan", "wapp_peak")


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


def _scale_snapshot_loads(n: pypsa.Network, factors: pd.Series) -> None:
    sn = n.snapshots[0]
    aligned = factors.reindex(n.loads_t.p_set.columns).astype(float)
    n.loads_t.p_set.loc[sn] = n.loads_t.p_set.loc[sn] * aligned.to_numpy()
    if hasattr(n.loads_t, "q_set") and not n.loads_t.q_set.empty:
        q_aligned = factors.reindex(n.loads_t.q_set.columns).astype(float)
        n.loads_t.q_set.loc[sn] = n.loads_t.q_set.loc[sn] * q_aligned.to_numpy()


def apply_load_dataset(
    n: pypsa.Network,
    dataset: str,
    cfg: dict[str, Any],
    peaks_yaml: str | Path | None = None,
) -> dict[str, Any]:
    """
    dataset='pypsa': keep snapshot loads from elec.nc.
    dataset='masterplan': scale country totals to national_peak_mw.yaml.
    dataset='wapp_peak': masterplan scaling, then × 16.0/15.2 on every bus (~16 GW).
    """
    if dataset not in LOAD_DATASETS:
        raise ValueError(f"Unknown load dataset {dataset!r}; expected one of {LOAD_DATASETS}")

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

    path = Path(peaks_yaml or cfg["paths"]["national_peaks_yaml"])
    if not path.is_absolute():
        path = study_root(cfg) / path
    meta_src = load_national_peaks(path)
    peaks = {str(k): float(v) for k, v in meta_src["peak_mw"].items()}

    before = country_load_mw(n)
    load_bus_country = n.buses.loc[n.loads.bus, "country"]
    scale_by_country: dict[str, float] = {}
    for c in before.index:
        target = peaks.get(str(c))
        if target is None or before[c] <= 0:
            scale_by_country[str(c)] = 1.0
            continue
        scale_by_country[str(c)] = float(target) / float(before[c])

    factors = load_bus_country.map(scale_by_country).astype(float)
    _scale_snapshot_loads(n, factors)

    meta["scale_by_country"] = scale_by_country
    meta["source"] = meta_src.get("source")
    meta["evidence"].append(
        evidence(
            cfg["evidence_tags"]["paper_project"],
            "Country peaks from ECOWAS/WAPP Master Plan Vol.1 Table 1 (2018 potential peak).",
            source=public_path(path),
        )
    )
    meta["evidence"].append(
        evidence(
            cfg["evidence_tags"]["notebook_impl"],
            "Within-country spatial shares preserved from PyPSA-Earth (corrected-study method).",
        )
    )

    if dataset == "wapp_peak":
        meta["load_mw_masterplan"] = float(n.loads_t.p_set.loc[sn].sum())
        uniform = pd.Series(WAPP_PEAK_FACTOR, index=n.loads.index)
        _scale_snapshot_loads(n, uniform)
        meta["wapp_peak_factor"] = WAPP_PEAK_FACTOR
        meta["evidence"].append(
            evidence(
                cfg["evidence_tags"]["paper_project"],
                (
                    "WAPP synchronized peak (~16 GW): every bus load after Master Plan "
                    f"scaling is multiplied by {WAPP_PEAK_FACTOR:.6f} (= 16.0/15.2), "
                    "the D2 factor in the Tam load-case note. WAPP June 2026 reported "
                    "synchronized peak demand above 16 GW."
                ),
                source=public_path(TAM_REVIEW_DIR / "PROBLEM_D_LOAD_CASE_RESEARCH.md"),
            )
        )

    meta["load_mw_after"] = float(n.loads_t.p_set.loc[sn].sum())
    meta["by_country_mw"] = country_load_mw(n).to_dict()
    return meta
