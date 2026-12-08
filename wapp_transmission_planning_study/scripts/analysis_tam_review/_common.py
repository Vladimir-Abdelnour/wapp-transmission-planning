"""Shared helpers for Tam-review analysis scripts (read-only; does not modify main pipeline)."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pandas as pd
import pypsa

STUDY_ROOT = Path(__file__).resolve().parents[2]

if str(STUDY_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDY_ROOT))

from src import demand, generation, prepare
from src.output_layout import TAM_RESEARCH_DIR, TAM_REVIEW_DIR
from src.study import load_study_config, prepare_base

OUT_DIR = TAM_REVIEW_DIR
RESEARCH_DIR = TAM_RESEARCH_DIR


def ensure_out() -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    return OUT_DIR


def load_cfg(config_name: str = "config.yaml") -> dict:
    return load_study_config(STUDY_ROOT / config_name)


def load_raw_network(cfg: dict | None = None) -> tuple[pypsa.Network, Path]:
    cfg = cfg or load_cfg()
    base_nc, _, _ = prepare_base(cfg, None)
    n = prepare.load_base_network(base_nc, cfg["peak_snapshot"])
    return n, base_nc


def load_corrected_uncorrected_pair(cfg: dict | None = None) -> tuple[pypsa.Network, pypsa.Network, Path]:
    """Return (raw elec.nc snapshot, after num_parallel correction only, base path)."""
    cfg = cfg or load_cfg()
    base_nc, _, _ = prepare_base(cfg, None)
    raw = prepare.load_base_network(base_nc, cfg["peak_snapshot"])
    corrected = prepare.load_base_network(base_nc, cfg["peak_snapshot"])
    prepare.correct_network_physics(corrected)
    return raw, corrected, base_nc


def build_primary_case(cfg: dict | None = None, gen: str = "gem", load: str = "masterplan") -> pypsa.Network:
    from src.scenarios import build_case

    cfg = cfg or load_cfg()
    base_nc, projects, _ = prepare_base(cfg, None)
    n, _ = build_case(base_nc, cfg, gen, load, "baseline", projects)
    return n


def build_load_variant(load_key: str, gen: str = "gem", cfg: dict | None = None) -> pypsa.Network:
    cfg = cfg or load_cfg()
    base_nc, projects, _ = prepare_base(cfg, None)
    n = prepare.load_base_network(base_nc, cfg["peak_snapshot"])
    prepare.correct_network_physics(n)
    generation.apply_generation_dataset(n, gen, cfg)
    demand.apply_load_dataset(n, load_key, cfg)
    return n


def line_capacity_mw(s_nom_mva: float, power_factor: float = 0.95) -> float:
    """Approximate active-power thermal limit from MVA rating."""
    return float(s_nom_mva) * power_factor


def border_lines_table(n: pypsa.Network) -> pd.DataFrame:
    bc = n.buses.country.astype(str)
    rows = []
    for lid, row in n.lines.iterrows():
        c0, c1 = bc[row.bus0], bc[row.bus1]
        if c0 == c1:
            continue
        pair = "-".join(sorted([c0, c1]))
        rows.append(
            {
                "line_id": str(lid),
                "country_a": c0,
                "country_b": c1,
                "pair": pair,
                "bus0": str(row.bus0),
                "bus1": str(row.bus1),
                "v_nom_kv": float(row.v_nom),
                "length_km": float(row.length),
                "num_parallel": float(row.num_parallel),
                "s_nom_mva": float(row.s_nom),
                "approx_mw_095pf": line_capacity_mw(float(row.s_nom)),
                "line_type": str(row.type),
                "bus0_lat": float(n.buses.at[row.bus0, "y"]),
                "bus0_lon": float(n.buses.at[row.bus0, "x"]),
                "bus1_lat": float(n.buses.at[row.bus1, "y"]),
                "bus1_lon": float(n.buses.at[row.bus1, "x"]),
            }
        )
    return pd.DataFrame(rows)


def read_network_meta(base_nc: Path) -> dict:
    """Extract embedded PyPSA-Earth meta from the NetCDF without PyPSA."""
    out: dict = {}
    try:
        import netCDF4 as nc

        with nc.Dataset(str(base_nc)) as ds:
            if "meta" in ds.groups:
                g = ds.groups["meta"]
                for var in g.variables:
                    val = g.variables[var][()]
                    if isinstance(val, bytes):
                        val = val.decode(errors="replace")
                    out[var] = val
            for attr in ds.ncattrs():
                out[f"ncattr_{attr}"] = getattr(ds, attr)
    except Exception as exc:
        out["netcdf4_error"] = str(exc)

    # PyPSA JSON meta attribute (common in PyPSA-Earth exports)
    try:
        import pypsa

        n = pypsa.Network(str(base_nc))
        if getattr(n, "meta", None):
            if isinstance(n.meta, dict):
                out.update({f"pypsa_meta_{k}": v for k, v in n.meta.items()})
            else:
                out["pypsa_meta"] = str(n.meta)
    except Exception as exc:
        out["pypsa_meta_error"] = str(exc)
    return out


def write_md(path: Path, title: str, body: str) -> None:
    path.write_text(f"# {title}\n\n{body}\n", encoding="utf-8")


def write_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=2, default=str), encoding="utf-8")
