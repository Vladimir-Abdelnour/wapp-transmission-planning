#!/usr/bin/env python3
"""
Problem C — Voltage threshold / 150 kV cutoff audit.

Tam asked whether cutting the network at 150 kV (as in the notebook) caused
missing links and artificial islands. This script reads embedded elec.nc meta
and audits line/bus voltage levels vs interconnector paths.
"""

from __future__ import annotations

import pandas as pd
import pypsa

from _common import (
    OUT_DIR,
    border_lines_table,
    build_primary_case,
    ensure_out,
    load_raw_network,
    read_network_meta,
    write_md,
)


def voltage_distribution(n: pypsa.Network) -> pd.DataFrame:
    bus_v = n.buses["v_nom"].value_counts().sort_index()
    line_v = n.lines["v_nom"].value_counts().sort_index()
    idx = sorted(set(bus_v.index) | set(line_v.index))
    rows = []
    for v in idx:
        rows.append(
            {
                "v_nom_kv": float(v),
                "n_buses": int(bus_v.get(v, 0)),
                "n_lines": int(line_v.get(v, 0)),
            }
        )
    return pd.DataFrame(rows)


def lines_below_threshold(n: pypsa.Network, threshold_kv: float) -> pd.DataFrame:
    sub = n.lines[n.lines.v_nom < threshold_kv].copy()
    if sub.empty:
        return pd.DataFrame()
    bc = n.buses.country.astype(str)
    rows = []
    for lid, row in sub.iterrows():
        c0, c1 = bc[row.bus0], bc[row.bus1]
        rows.append(
            {
                "line_id": str(lid),
                "v_nom_kv": float(row.v_nom),
                "length_km": float(row.length),
                "cross_border": c0 != c1,
                "country_a": c0,
                "country_b": c1,
                "bus0": str(row.bus0),
                "bus1": str(row.bus1),
            }
        )
    return pd.DataFrame(rows)


def notebook_filter_simulation(n: pypsa.Network, threshold_kv: float = 150.0) -> dict:
    """
    Approximate effect of dropping all lines below threshold_kv (not run on main code).
    Returns component counts if those lines were removed.
    """
    drop_lines = set(n.lines.index[n.lines.v_nom < threshold_kv])
    keep_lines = n.lines.drop(index=drop_lines, errors="ignore")
    # Build adjacency on kept lines only
    from collections import defaultdict

    adj: dict[str, set[str]] = defaultdict(set)
    for _, row in keep_lines.iterrows():
        b0, b1 = str(row.bus0), str(row.bus1)
        adj[b0].add(b1)
        adj[b1].add(b0)

    buses = set(n.buses.index.astype(str))
    seen = set()
    components = []
    for b in buses:
        if b in seen:
            continue
        stack = [b]
        comp = set()
        while stack:
            x = stack.pop()
            if x in seen:
                continue
            seen.add(x)
            comp.add(x)
            stack.extend(adj.get(x, []))
        components.append(comp)

    load_bus = set(n.loads.bus.astype(str))
    iso_load_mw = 0.0
    snap = n.snapshots[0]
    for comp in components:
        if len(comp) == len(buses):
            continue
        comp_loads = [lb for lb in load_bus if lb in comp]
        if comp_loads:
            iso_load_mw += float(n.loads_t.p_set.loc[snap, n.loads.index[n.loads.bus.isin(comp_loads)]].sum())

    return {
        "threshold_kv": threshold_kv,
        "lines_dropped": len(drop_lines),
        "components_after_drop": len(components),
        "isolated_component_load_mw_pypsa_native": round(iso_load_mw, 1),
        "note": "Uses PyPSA-native loads only; Master Plan scaling not applied.",
    }


def main() -> int:
    out = ensure_out()
    cfg_path = None
    n_raw, base_nc = load_raw_network()
    n_case = build_primary_case()

    meta = read_network_meta(base_nc)
    meta_rows = [{"key": k, "value": str(v)[:500]} for k, v in sorted(meta.items())]
    pd.DataFrame(meta_rows).to_csv(out / "problem_c_network_meta.csv", index=False)

    vdist = voltage_distribution(n_case)
    vdist.to_csv(out / "problem_c_voltage_distribution.csv", index=False)

    for thr in (150.0, 220.0):
        low = lines_below_threshold(n_case, thr)
        low.to_csv(out / f"problem_c_lines_below_{int(thr)}kv.csv", index=False)

    sim_rows = [notebook_filter_simulation(n_raw, t) for t in (150.0, 220.0, 330.0)]
    sim_df = pd.DataFrame(sim_rows)
    sim_df.to_csv(out / "problem_c_threshold_simulation.csv", index=False)

    border = border_lines_table(n_case)
    border_low = border[border["v_nom_kv"] < 150]
    border.to_csv(out / "problem_c_border_lines_all_voltages.csv", index=False)

    md = [
        "## Embedded network build parameters (from elec.nc meta)",
        "",
        "Tam recalled cutting at **150 kV** in the notebook. The saved `elec.nc` meta tells us "
        "what PyPSA-Earth actually used when this file was built.",
        "",
        pd.DataFrame(meta_rows).head(30).to_markdown(index=False),
        "",
        "_Full list: `problem_c_network_meta.csv`_",
        "",
        "## Voltage level distribution (primary case network)",
        "",
        vdist.to_markdown(index=False),
        "",
        "## Simulated line removal by voltage threshold (raw topology, PyPSA-native load)",
        "",
        sim_df.to_markdown(index=False),
        "",
        "## Cross-border lines below 150 kV",
        "",
        (border_low.to_markdown(index=False) if len(border_low) else "_None — all modelled border ties are ≥150 kV._"),
        "",
        "## Key finding template",
        "",
        "- If `threshold_voltage` in meta is **51000 (51 kV)**, the delivered network was **not** built with a 150 kV cut.",
        "- A post-hoc 150 kV filter in the notebook would **remove additional lines** and can create artificial islands.",
        "- Compare `components_after_drop` vs the 14 sub-networks observed in the full network.",
    ]
    write_md(out / "PROBLEM_C_VOLTAGE_THRESHOLD.md", "Problem C — Voltage threshold audit", "\n".join(md))
    print(f"Wrote problem C outputs to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
