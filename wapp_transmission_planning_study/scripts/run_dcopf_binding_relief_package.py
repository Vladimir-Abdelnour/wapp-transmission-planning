#!/usr/bin/env python3
"""Binding-cut relief DC OPF package. Does not overwrite the PIDA outputs."""

from __future__ import annotations

import argparse
import importlib.util
import shutil
import sys
import zipfile
from pathlib import Path

import pandas as pd

STUDY_ROOT = Path(__file__).resolve().parents[1]
if str(STUDY_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDY_ROOT))

from src.study import default_logger, load_study_config


def _load_study_module():
    path = STUDY_ROOT / "scripts" / "run_dcopf_dual_load_case_study.py"
    spec = importlib.util.spec_from_file_location("run_dcopf_dual_load_case_study", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


study = _load_study_module()

RELIEF_ORDER = [
    "baseline",
    "ng_north_132",
    "ng_east_132",
    "ng_south_132",
    "ng_kebbi_132",
    "ci_90kv_333",
    "surveyed_binding",
    "all_binding_relief",
]
RELIEF_LABELS = {
    "baseline": "Baseline (no project)",
    "ng_north_132": "NG north 132 kV (183+120)",
    "ng_east_132": "NG east 132 kV (192+113)",
    "ng_south_132": "NG south 132 kV (193)",
    "ng_kebbi_132": "NG Birnin Kebbi 132 kV (199)",
    "ci_90kv_333": "CI 90 kV (333)",
    "surveyed_binding": "All OSM binding branches",
    "all_binding_relief": "All nine binding branches",
}
PIDA_ROOT = STUDY_ROOT / "outputs" / "dcopf_topology_corrected"
RELIEF_ROOT = STUDY_ROOT / "outputs" / "dcopf_binding_relief"
BUNDLE_NAME = "WAPP_DCOPF_PIDA_vs_binding_relief_2026-11-06"
SKIP_COPY_NAMES = {
    "wapp_peak_load.zip",
    "pypsa_load.zip",
    "delivery",
}


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Binding-cut relief OPF package")
    p.add_argument("--config", type=Path, default=STUDY_ROOT / "config.yaml")
    p.add_argument("--load", choices=["wapp_peak", "pypsa", "both"], default="both")
    p.add_argument("--basemap", choices=["satellite", "none"], default="none",
                   help="Background for line maps (default: West Africa reference image)")
    p.add_argument("--skip-opf", action="store_true")
    return p.parse_args(argv)


def patch_study_module() -> None:
    from src.projects import apply_reconductor

    study.TX_ORDER = list(RELIEF_ORDER)
    study.MAP_TITLE_LABELS = dict(RELIEF_LABELS)
    study.PROJECT_LABELS = dict(RELIEF_LABELS)
    study._write_rating_sensitivities = lambda *args, **kwargs: None
    orig_build = study.build_case
    orig_topo = study.apply_topology_case
    tie_ids = ["tie_sn3_102_295", "tie_sn10_337_51"]

    def build_case(*args, **kwargs):
        tx = args[4] if len(args) > 4 else kwargs.get("tx_key")
        study._relief_tx = tx
        return orig_build(*args, **kwargs)

    def apply_topology_case(n, topology_case):
        n = orig_topo(n, topology_case)
        if getattr(study, "_relief_tx", None) == "all_binding_relief":
            present = [lid for lid in tie_ids if lid in n.lines.index]
            if present:
                apply_reconductor(n, present, 2.0)
        return n

    study.build_case = build_case
    study.apply_topology_case = apply_topology_case


def write_relief_readme(pkg: Path, load_key: str, meta: pd.DataFrame) -> Path:
    load_name = study.LOAD_NAMES[load_key]
    load_total = float(meta["load_total_mw"].iloc[0])
    sn0_load = float(meta["sn0_load_mw"].iloc[0])
    rows = [
        (
            f"| `maps/dual_panel/{load_key}__{tx}__dual_panel.png` | "
            f"`csv/{load_key}__{tx}__lines.csv` | {RELIEF_LABELS[tx]} |"
        )
        for tx in RELIEF_ORDER
    ]
    inventory = "\n".join(rows)
    text = f"""# {load_name} — binding-cut relief DC OPF

**Role:** amendment package. Same min-shed DC OPF as the PIDA case study.
The interventions are second circuits on branches whose WAPP-peak thermal
duals are nonzero. They are not PIDA corridors.

Regional total **{load_total:,.0f} MW**; interconnected load **{sn0_load:,.0f} MW**.

## OPF method

Constrained minimum-shedding DC OPF on the interconnected subgraph, local
shedding caps `0 ≤ LS ≤ D`, then GEM-cost dispatch holding total shedding
within 0.05 MW. Duals are MW of shedding per MW of rating.

A second circuit is `parallel_factor = 2` (rating × 2, impedance ÷ 2), the
same device as the Ghana–Togo–Benin second circuit.

## File inventory

| Dual-panel map | Line CSV | Scenario |
|----------------|----------|----------|
{inventory}

Meta table: `{load_key}__dcopf_summary_meta.csv`.
Publication table: `{load_key}__utilization_congestion_table.csv`.

## Colour scale

- **Blue** ≤ 85% — below congestion threshold
- **Amber** 85–100% — congested
- **Overloaded** — a line above 100% of rating would appear as `#ef5350`;
  these constrained solves do not produce one
- **Red** (`#c62828`) with white casing — branch given a second circuit

Snapshot: `{study.SNAPSHOT}`. Topology: `topology_corrected`.
"""
    path = pkg / "README.md"
    path.write_text(text, encoding="utf-8")
    return path


def write_relief_scenario_definitions(output_root: Path, projects: dict) -> None:
    study.TX_ORDER = list(RELIEF_ORDER)
    study.write_scenario_definitions(output_root, projects)
    path = Path(output_root) / "SCENARIO_DEFINITIONS.md"
    extra = [
        "",
        "These scenarios are an **amendment**, not a replacement of the PIDA set.",
        "Line ids are the nine WAPP-peak binding branches. Two of the nine",
        "(`tie_sn3_102_295`, `tie_sn10_337_51`) are topology-repair ties with",
        "assumed 132 kV ratings. `surveyed_binding` omits them;",
        "`all_binding_relief` includes them.",
        "",
    ]
    path.write_text(path.read_text(encoding="utf-8") + "\n".join(extra), encoding="utf-8")


def _fmt(value, digits=1) -> str:
    if pd.isna(value):
        return ""
    text = f"{float(value):,.{digits}f}"
    if text in {"-0.0", "-0.00", "-0.000"}:
        return text[1:]
    return text


def comparison_table(pida: pd.DataFrame, relief: pd.DataFrame, load_key: str) -> str:
    headers = [
        "Package",
        "Scenario",
        "Served (MW)",
        "Shed (MW)",
        "Shed avoided (MW)",
        "Lines at cap",
        "Mean loading",
    ]
    lines = [
        f"## {study.LOAD_NAMES.get(load_key, load_key)} (`{load_key}`)",
        "",
        "| " + " | ".join(headers) + " |",
        "|" + "|".join(["---"] * len(headers)) + "|",
    ]
    for package, frame in (("PIDA coded projects", pida), ("Binding-cut relief", relief)):
        if frame is None or frame.empty:
            continue
        for _, row in frame.iterrows():
            lines.append(
                "| "
                + " | ".join(
                    [
                        package,
                        str(row.get("scenario_label", row.get("scenario", ""))),
                        _fmt(row.get("sn0_served_mw")),
                        _fmt(row.get("sn0_min_shed_mw")),
                        _fmt(row.get("shed_avoided_mw")),
                        ""
                        if pd.isna(row.get("n_lines_at_thermal_cap"))
                        else str(int(row["n_lines_at_thermal_cap"])),
                        _fmt(row.get("mean_line_utilization"), 3),
                    ]
                )
                + " |"
            )
    lines.append("")
    return "\n".join(lines)


def write_bundle_readme(bundle: Path) -> Path:
    pida_w = PIDA_ROOT / "wapp_peak_load" / "wapp_peak__dcopf_summary_meta.csv"
    pida_p = PIDA_ROOT / "pypsa_load" / "pypsa__dcopf_summary_meta.csv"
    rel_w = RELIEF_ROOT / "wapp_peak_load" / "wapp_peak__dcopf_summary_meta.csv"
    rel_p = RELIEF_ROOT / "pypsa_load" / "pypsa__dcopf_summary_meta.csv"
    pida_w_df = pd.read_csv(pida_w) if pida_w.exists() else pd.DataFrame()
    pida_p_df = pd.read_csv(pida_p) if pida_p.exists() else pd.DataFrame()
    rel_w_df = pd.read_csv(rel_w) if rel_w.exists() else pd.DataFrame()
    rel_p_df = pd.read_csv(rel_p) if rel_p.exists() else pd.DataFrame()

    def row(frame: pd.DataFrame, scenario: str) -> pd.Series | None:
        hit = frame.loc[frame["scenario"] == scenario]
        if hit.empty:
            return None
        return hit.iloc[0]

    b_w = row(rel_w_df, "baseline")
    all_w = row(rel_w_df, "all_binding_relief")
    osm_w = row(rel_w_df, "surveyed_binding")
    north_w = row(rel_w_df, "ng_north_132")
    pida_all_w = row(pida_w_df, "all_upgrades")
    pida_nc_p = row(pida_p_df, "nigeria_niger_benin_togo_burkina")
    all_p = row(rel_p_df, "all_binding_relief")
    b_p = row(rel_p_df, "baseline")

    def avoided(r):
        if r is None:
            return "n/a"
        text = f"{float(r['shed_avoided_mw']):,.1f}"
        if text == "-0.0":
            text = "0.0"
        return f"{text} MW"

    def shed(r):
        if r is None:
            return "n/a"
        return f"{float(r['sn0_min_shed_mw']):,.1f} MW"

    tie_delta_mw = "n/a"
    if all_w is not None and osm_w is not None:
        tie_delta_mw = f"{float(all_w['shed_avoided_mw']) - float(osm_w['shed_avoided_mw']):,.1f}"

    text = f"""# PIDA coded projects versus binding-cut relief

This archive compares two scenario sets on the **same** minimum-shedding DC OPF:
coded AUDA-NEPAD PIDA transmission projects (`01_pida_coded_projects`) and a
model-identified **binding-cut relief** package (`02_binding_cutset_relief`).
Snapshot: `2013-03-16 18:00`. Topology: `topology_corrected` (synthetic ties
into SN0; Agadez remains isolated). All shedding numbers are **instantaneous MW
at that hour**, not annual unserved energy.

```
{BUNDLE_NAME}/
├── README.md
├── 01_pida_coded_projects/
└── 02_binding_cutset_relief/
```

Each numbered folder contains `wapp_peak_load/` (primary, ~16 GW scaled Master
Plan peak) and `pypsa_load/` (~30 GW PyPSA-Earth demand-only sensitivity), each
with `csv/`, `maps/dual_panel/`, `maps/line_loading/`, and
`maps/topology_upgrade/`. Maps have **no titles or footers**; legend (line
loading bands and red second-circuited branches; PIDA project lines stay
magenta) and a north arrow only.

---

## Optimization model

### Scope

- **Network:** PyPSA sub-network 0 (interconnected WAPP backbone after topology
  repair), ~560 AC lines with both endpoints in SN0.
- **Generation:** Global Energy Monitor fleet mapped to nearest in-country buses;
  no technology derating, outage rate, or hydro energy limit in this run.
- **Hydraulic units:** Treated as ordinary dispatchable generators
  (`dispatch_generators`), not storage-state reservoirs.
- **Solver:** HiGHS. **Formulation:** linear DC OPF (`s_max_pu = 1.0` on lines
  and transformers unless noted). **Not** security-constrained (N-0 only).

### Stage 1 — primary objective (defines shedding and duals)

**Minimize** the sum of load-shedding generator dispatch over all shedding
generators on SN0 (min Σ p_g over LS generators).

Implementation: every non-shedding generator has `marginal_cost = 0`; each
load-shedding (LS) generator has `marginal_cost = 1`. This is **not** a VOLL
economic dispatch (no €/MWh value of lost load).

**Headline output:** `sn0_min_shed_mw` / `primary_shed_mw` in
`*__dcopf_summary_meta.csv`. **Shed avoided (MW)** for a scenario is baseline
primary shedding minus scenario primary shedding.

### Stage 1 — constraints

1. **DC nodal power balance** at every bus (lossless DC).
2. **Generator limits:** 0 ≤ p_g ≤ p_nom for all generators; no capacity expansion.
3. **Local shedding caps:** for each bus with LS, 0 ≤ LS_b ≤ D_b, where D_b is
   that bus's snapshot demand after load scaling and topology edits. Shedding
   cannot exceed local demand (prevents LS from acting as fictitious export).
4. **Thermal limits:** |f_l| ≤ s_nom on every line and transformer (`s_max_pu =
   1.0` in the constrained case study).

**Sanity check:** unconstrained thermal limits (`s_max_pu` very large) give
**0 MW** SN0 shedding at both load cases — regional nameplate capacity is not
the binding problem; **transfer limits** are.

### Stage 2 — tie-break dispatch (maps and line CSVs only)

After stage 1, a **second** OPF minimizes approximate GEM operating cost while
holding **total** shedding within **0.05 MW** of the stage-1 minimum
(`tie_break = gem_cost_total`). Shedding may shift between buses within that
cap. **Line flows, loading colours, and `p0` in line CSVs come from this second
solve.** **Thermal-limit duals and binding-branch identification come from stage
1** (`*__limiting_branches.csv`).

Dual interpretation: with LS cost = 1, the absolute thermal dual is **MW of
shedding avoided per MW of rating added** on that branch (not a currency
congestion price). Line 183 at WAPP peak has the largest dual (~1.72).

### Supporting metrics (not the objective)

- **Mean / median / P90 loading:** unweighted `|p0|/s_nom` over SN0 lines from
  the second solve. A shift in mean loading without a change in min-shed does
  **not** prove congestion relief.
- **Lines at thermal cap:** count of branches at ~100% loading in the displayed
  dispatch.
- **Congested (>85%):** screen only; binding status is dual-based.

---

## Load cases

| Key | Role | Interconnected load (approx.) |
|-----|------|------------------------------:|
| `wapp_peak` | Primary paper / WAPP synchronized peak | ~15,828 MW |
| `pypsa` | Demand-only sensitivity (same GEM fleet) | ~29,590 MW |

WAPP peak scales 2018 Master Plan country peaks by 16.0/15.2. Pypsa replaces
demand with the PyPSA-Earth / GEGIS 2030 spatial snapshot. See
`OPERATING_CASE.md` in each subfolder.

---

## Scenario definitions

### PIDA coded projects (`01_pida_coded_projects`)

Incremental reinforcement on corridors **already present** in OpenStreetMap:
CI–Ghana 330 kV uprate, coastal GTB second 330 kV circuit, North Core mixed
330 kV, and those three together. CLSG is already in the baseline and is not
an intervention. Details in `SCENARIO_DEFINITIONS.md`.

### Binding-cut relief (`02_binding_cutset_relief`)

**Not PIDA.** Second circuit (`parallel_factor = 2`: rating ×2, impedance ÷2)
on branches whose **stage-1 dual is nonzero** at WAPP-peak baseline:

- Pocket scenarios: north NG 132 kV (183+120), east (192+113), south (193),
  Birnin Kebbi (199), CI 90 kV (333).
- `surveyed_binding`: all seven **OSM** binding lines (excludes synthetic ties).
- `all_binding_relief`: surveyed set plus doubled ratings on
  `tie_sn3_102_295` and `tie_sn10_337_51` after topology repair.

Definitions: `02_binding_cutset_relief/SCENARIO_DEFINITIONS.md`.

---

## Analysis: why PIDA shows zero relief at WAPP peak

At `wapp_peak`, constrained baseline shedding is **{shed(row(pida_w_df, 'baseline'))}**
on ~15.8 GW interconnected load (~94% of that shedding is in Nigeria). **Every
PIDA scenario leaves shedding at 1,111.7 MW** (shed avoided = 0). Coastal 330 kV
and the CI–Ghana uprate add capacity **off** the cuts that the OPF prices.
CLSG is already in the baseline and is not part of this scenario set.

Nine branches have nonzero stage-1 duals at WAPP peak:

| Line | Where | Rating (MVA) | Dual (MW/MW) |
|------|-------|-------------:|-------------:|
| 183 | NG 132 kV, buses 42–313 | 147.5 | 1.72 |
| 120 | NG 132 kV, buses 61–42 | 147.5 | 1.00 |
| 192 | NG 132 kV, buses 275–316 | 147.5 | 1.00 |
| 113 | NG 132 kV, buses 275–279 | 147.5 | 1.00 |
| 193 | NG 132 kV, buses 309–481 | 147.5 | 1.00 |
| 199 | NG 132 kV, buses 72–97 (Birnin Kebbi) | 147.5 | 1.00 |
| tie_sn3_102_295 | Synthetic NG 132 kV (topology repair) | 147.5 | 1.00 |
| tie_sn10_337_51 | Synthetic NG 132 kV (topology repair) | 147.5 | 1.00 |
| 333 | CI 90 kV, buses 363–382 | 100.5 | 1.00 |

Source: `01_pida_coded_projects/wapp_peak_load/csv/wapp_peak__baseline__limiting_branches.csv`.
A controlled **+10 MVA** on line 183 alone lowered shedding by **16.9 MW**
(`wapp_peak__rating_and_counterfactual.csv`).

**Integrated Evaluation Framework (IEF) implication:** keep PIDA in the
socio-technical ranking as regional / AfSEM transfer candidates. Use this
amendment to answer a **different** question: *if the goal is minimum served
load at the WAPP synchronized peak, what reinforcements does the same OPF
prioritize?*

---

## Analysis: binding-cut relief results

### WAPP peak — pocket scenarios (each is a separate OPF)

| Amendment scenario | Shed (MW) | Shed avoided (MW) | Notes |
|--------------------|----------:|------------------:|-------|
| NG north 132 kV (183+120) | {shed(row(rel_w_df, 'ng_north_132'))} | {avoided(north_w)} | Highest leverage; dual ~1.72 on 183. |
| NG Birnin Kebbi (199) | {shed(row(rel_w_df, 'ng_kebbi_132'))} | {avoided(row(rel_w_df, 'ng_kebbi_132'))} | Near North Core geography but existing 132 kV binds, not the coded 330 kV. |
| NG south (193) | {shed(row(rel_w_df, 'ng_south_132'))} | {avoided(row(rel_w_df, 'ng_south_132'))} | Southern pocket. |
| NG east (192+113) | {shed(row(rel_w_df, 'ng_east_132'))} | {avoided(row(rel_w_df, 'ng_east_132'))} | Smaller alone because cuts overlap the northern cluster. |
| CI 90 kV (333) | {shed(row(rel_w_df, 'ci_90kv_333'))} | {avoided(row(rel_w_df, 'ci_90kv_333'))} | Only non-Nigerian WAPP-peak binder. |
| All OSM binding (`surveyed_binding`) | {shed(osm_w)} | {avoided(osm_w)} | Seven surveyed lines; **preferred** engineering shortlist. |
| All nine (`all_binding_relief`) | {shed(all_w)} | {avoided(all_w)} | Adds ~{tie_delta_mw} MW avoided vs surveyed set from doubling two **assumed** synthetic ties. |

**Non-additivity:** pocket avoided MW **do not sum** to the combined scenarios.
Each row fixes a different subset while other lines may still bind; relieving the
north pocket changes which eastern lines matter.

**Residual shedding** after all nine: **{shed(all_w)}**. Remaining unserved load
is behind constraints this package does not open (other 132 kV, transformers,
topology not in the nine, or pockets that need in-zone generation). The model
does not claim 625 MW on top of PIDA — it claims that **second-circuiting the
priced cuts** delivers this relief at this hour.

**Synthetic ties:** `tie_sn3_102_295` and `tie_sn10_337_51` are island-repair
links with **representative** ratings. Halving all synthetic tie ratings raised
WAPP-peak shedding by ~185 MW in sensitivity. Treat `surveyed_binding` as the
defensible shortlist unless field data confirm those ties.

### PyPSA sensitivity — two different binding stories

Baseline shedding **{shed(b_p)}**. Largest bus-level sheds are in **Guinea,
Guinea-Bissau, Liberia, Mali, Burkina Faso** (`pypsa__baseline__shedding_by_bus.csv`),
not the Nigerian 132 kV pockets that dominate WAPP peak.

- **PIDA North Core** avoids **{avoided(pida_nc_p)}** — the Sahel **330 kV**
  corridor binds at high demand even though it does nothing at 16 GW peak.
- **Binding-cut relief (all nine)** avoids **{avoided(all_p)}** — mostly the
  same NG/CI 132–90 kV cuts as at peak. Residual: **{shed(all_p)}**.

North Core and Nigerian 132 kV relief are **complementary at PyPSA load** but
**orthogonal at WAPP peak** (PIDA 0 MW vs amendment up to ~625 MW).

---

## Results tables (full scenario lists)

{comparison_table(pida_w_df, rel_w_df, "wapp_peak")}
{comparison_table(pida_p_df, rel_p_df, "pypsa")}

---

## Key CSVs

| File | Content |
|------|---------|
| `*__dcopf_summary_meta.csv` | Served, shed, shed avoided, loading screens per scenario |
| `*__baseline__limiting_branches.csv` | Stage-1 duals and loadings (binding identification) |
| `*__baseline__energy_balance.csv` | SN0 load, gen capacity, unconstrained shed check |
| `*__*__shedding_by_bus.csv` | Bus-level shed with `demand_mw` for LS ≤ D audit |
| `*__*__lines.csv` | Geographic line table (`loading` from stage-2 dispatch) |
| `TAM_UTILIZATION_TABLES.md` | Publication-style tables per subfolder |

---

## Operating-case limits

Single hour. N-0 DC. GEM not derated. Hydro not energy-limited. Synthetic-tie
ratings not from utility nameplates. Second-circuit relief is a **modeling
device** (parallel factor 2), not a PIDA scope document. Maps omit titles so
captions live in this README and in manuscript text.

---

## Reproduce

From `wapp_transmission_planning_study/` with `.venv` active:

```bash
../.venv/bin/python scripts/run_dcopf_dual_load_case_study.py \\
  --load both --topology-case topology_corrected --basemap none \\
  --output-root outputs/dcopf_topology_corrected

../.venv/bin/python scripts/run_dcopf_binding_relief_package.py \\
  --load both --basemap none
```

To rebuild this zip without re-solving OPF:

```bash
../.venv/bin/python scripts/run_dcopf_binding_relief_package.py --skip-opf
```
"""
    path = bundle / "README.md"
    path.write_text(text, encoding="utf-8")
    return path


def _copy_tree(src: Path, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    for item in src.iterdir():
        if item.name in SKIP_COPY_NAMES or item.name.endswith(".zip"):
            continue
        target = dest / item.name
        if item.is_dir():
            shutil.copytree(item, target, dirs_exist_ok=True)
        else:
            shutil.copy2(item, target)


def build_bundle() -> Path:
    staging = STUDY_ROOT / "outputs" / BUNDLE_NAME
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    _copy_tree(PIDA_ROOT, staging / "01_pida_coded_projects")
    if RELIEF_ROOT.exists():
        _copy_tree(RELIEF_ROOT, staging / "02_binding_cutset_relief")
    write_bundle_readme(staging)
    zip_path = STUDY_ROOT / "outputs" / f"{BUNDLE_NAME}.zip"
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(staging.rglob("*")):
            if path.is_file():
                zf.write(path, path.relative_to(staging.parent))
    return zip_path


def run_opf(args) -> None:
    cfg = study._opf_cfg(load_study_config(args.config))
    cfg["paths"] = dict(cfg["paths"])
    cfg["paths"]["projects_yaml"] = "data/wapp_binding_relief_projects.yaml"
    logger = default_logger(cfg, "dcopf_binding_relief")
    RELIEF_ROOT.mkdir(parents=True, exist_ok=True)
    patch_study_module()
    loads = study.LOAD_KEYS if args.load == "both" else [args.load]
    metas: dict[str, pd.DataFrame] = {}
    for load_key in loads:
        logger.info("=== Binding relief load=%s ===", load_key)
        metas[load_key] = study.run_load_case(
            cfg,
            load_key,
            RELIEF_ROOT,
            logger,
            basemap=args.basemap,
            topology_case="topology_corrected",
            scenarios=list(RELIEF_ORDER),
        )
        write_relief_readme(
            study._package_dir(RELIEF_ROOT, load_key),
            load_key,
            metas[load_key],
        )
    projects = study._projects_dict(cfg)
    write_relief_scenario_definitions(RELIEF_ROOT, projects)
    study.write_operating_case_note(RELIEF_ROOT)
    study.write_tam_utilization_markdown(RELIEF_ROOT, study._saved_metas(RELIEF_ROOT, metas))


def main(argv=None) -> int:
    args = parse_args(argv)
    if not args.skip_opf:
        run_opf(args)
    zip_path = build_bundle()
    print(f"Wrote {zip_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
