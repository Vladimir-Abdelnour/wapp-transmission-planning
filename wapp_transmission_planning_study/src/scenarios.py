"""Scenario construction: fresh base copy → gen → load → transmission."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pypsa

from . import demand, generation, prepare, projects
from .demand import LOAD_DATASETS
from .config import case_id, resolve_path, study_root
from .topology import apply_topology_corrections, load_topology_evidence
from .util import public_path, write_json


def build_case(
    base_nc: Path,
    cfg: dict[str, Any],
    gen_key: str,
    load_key: str,
    tx_key: str,
    projects_dict: dict,
) -> tuple[pypsa.Network, dict[str, Any]]:
    """
    Always start from a fresh copy of the same base network.
    Never modifies source files.
    """
    if load_key not in LOAD_DATASETS:
        raise ValueError(f"Unknown load dataset {load_key!r}; expected one of {LOAD_DATASETS}")
    cid = case_id(gen_key, load_key, tx_key)
    n = prepare.load_base_network(base_nc, cfg["peak_snapshot"])
    manifest: dict[str, Any] = {
        "case_id": cid,
        "generation_dataset": gen_key,
        "load_dataset": load_key,
        "transmission_scenario": tx_key,
        "base_network": public_path(base_nc),
        "peak_snapshot": cfg["peak_snapshot"],
        "is_primary_case": cid == cfg.get("primary_case"),
        "steps": [],
        "diffs": {},
        "evidence": [],
    }

    phys = prepare.correct_network_physics(n)
    manifest["network_physics"] = phys
    manifest["steps"].append("network_physics")
    manifest["evidence"].extend(phys.get("evidence", []))

    # Generation
    gmeta = generation.apply_generation_dataset(n, gen_key, cfg)
    manifest["steps"].append("generation")
    manifest["generation"] = gmeta
    manifest["evidence"].extend(gmeta.get("evidence", []))

    # Load
    lmeta = demand.apply_load_dataset(n, load_key, cfg)
    manifest["steps"].append("load")
    manifest["load"] = lmeta
    manifest["evidence"].extend(lmeta.get("evidence", []))

    # Transmission
    if tx_key == "baseline":
        manifest["diffs"]["transmission"] = {"type": "baseline", "modified": []}
        manifest["evidence"].append(
            {
                "tag": cfg["evidence_tags"]["source_data"],
                "statement": "No transmission projects applied.",
                "source": None,
                "unresolved": None,
            }
        )
    else:
        diff = projects.apply_project(n, tx_key, projects_dict)
        manifest["diffs"]["transmission"] = diff
        proj_meta = projects_dict[tx_key]
        manifest["evidence"].append(
            {
                "tag": cfg["evidence_tags"]["paper_project"],
                "statement": f"PIDA project: {proj_meta.get('pida_project')}",
                "source": proj_meta.get("source_url"),
                "unresolved": None,
            }
        )
        manifest["evidence"].append(
            {
                "tag": cfg["evidence_tags"]["notebook_impl"],
                "statement": (
                    f"Implementation type={proj_meta.get('type')}, "
                    f"represents={proj_meta.get('represents')} "
                    "(from corrected wapp_projects.yaml; GH–TG–BJ excludes "
                    "notebook lines 527/467 west of Tema)."
                ),
                "source": public_path(resolve_path(cfg, "projects_yaml")),
                "unresolved": None,
            }
        )
        if proj_meta.get("represents") == "second_circuit_reinforcement":
            manifest["evidence"].append(
                {
                    "tag": cfg["evidence_tags"]["assumption"],
                    "statement": (
                        "PROXY: corridor already present in OSM/elec.nc; "
                        "scenario models reinforcement, not first-time build."
                    ),
                    "source": proj_meta.get("pida_project"),
                    "unresolved": None,
                }
            )
        manifest["steps"].append("transmission")

    evidence_path = study_root(cfg) / cfg.get("topology_corrections", {}).get(
        "evidence_yaml", "docs/TOPOLOGY_EVIDENCE.yaml"
    )
    evidence = load_topology_evidence(evidence_path)
    topo = apply_topology_corrections(n, cfg, evidence)
    manifest["topology_corrections"] = topo
    manifest["steps"].append("topology_corrections")

    hydro = prepare.apply_hydro_treatment(n, cfg)
    manifest["hydro"] = hydro
    manifest["steps"].append("hydro")
    manifest["evidence"].extend(hydro.get("evidence", []))

    prepare.disable_extendability(n)
    manifest["steps"].append("disable_extendability")

    # Reactive defaults + shedding + dispatch + slack
    manifest["evidence"].extend(prepare.ensure_reactive_defaults(n, cfg))
    prepare.add_load_shedding(n, cfg["power_flow"]["voll_eur_per_mwh"])
    dispatch = prepare.distribute_dispatch_for_pf(n)
    slack = prepare.assign_slack_and_pv(n)
    validation = prepare.validate_network(n)
    manifest["dispatch"] = dispatch
    manifest["slack_pv"] = slack
    manifest["validation"] = validation
    manifest["steps"].extend(["reactive_defaults", "load_shedding", "dispatch", "slack_pv", "validate"])

    # Ensure dependent values after project edits
    n.calculate_dependent_values()
    return n, manifest


def save_case_artifacts(
    n: pypsa.Network,
    manifest: dict[str, Any],
    extraction: dict[str, Any],
    cfg: dict[str, Any],
) -> Path:
    cases_dir = resolve_path(cfg, "cases_dir")
    cid = manifest["case_id"]
    out = cases_dir / cid
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / "manifest.json", manifest)
    write_json(out / "summary.json", extraction["summary"])
    write_json(out / "pf_meta.json", extraction["pf_meta"])
    for name, df in extraction["tables"].items():
        df.to_csv(out / f"{name}.csv")
    # Optional network export (can be large) — instructions + small export
    try:
        n.export_to_netcdf(out / "network_case.nc")
    except Exception as e:
        write_json(out / "network_export_error.json", {"error": str(e)})
    return out
