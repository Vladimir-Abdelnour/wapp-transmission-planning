#!/usr/bin/env python3
"""Run all Tam-review analysis scripts (read-only diagnostics)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

SCRIPTS = [
    "problem_a_interconnector_capacity.py",
    "problem_b_satellite_inventory.py",
    "problem_c_voltage_threshold.py",
    "problem_d_load_spatial.py",
    "problem_e_gem_spatial.py",
    "problem_f_spatial_map.py",
    "problem_g_topology_compare.py",
    "problem_h_gen_load_bus_map.py",
    "problem_i_topology_correction.py",
    "problem_j_gem_visual.py",
    "problem_a_osm_hydrate.py",
    "problem_d_hydrate.py",
]


def run_script(path: Path) -> int:
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[path.stem] = mod
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return int(mod.main())


def main() -> int:
    here = Path(__file__).resolve().parent
    rc = 0
    for name in SCRIPTS:
        print(f"\n=== Running {name} ===")
        try:
            run_script(here / name)
        except Exception as exc:
            print(f"FAILED {name}: {exc}")
            rc = 1
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
