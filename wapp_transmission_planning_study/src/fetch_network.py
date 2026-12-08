"""Locate or obtain the PyPSA-Earth WAPP base network without a manual browser download."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from .config import study_root
from .util import evidence, public_path, sha256_file, write_json


def resolve_base_network(cfg: dict[str, Any], logger=None) -> tuple[Path, dict[str, Any]]:
    """
    Resolve the common base network used for every case.

    Resolution order:
      1. Candidate paths in config (local PyPSA-Earth WAPP extracts).
      2. Optionally clone pypsa-earth and point at a build recipe (does not silently
         invent a network — build must be run explicitly with --build-pypsa-earth).

    Returns (path, provenance_record).
    """
    provenance: dict[str, Any] = {
        "evidence": [],
        "selected": None,
        "candidates_checked": [],
    }
    for rel in cfg.get("base_network_candidates", []):
        p = Path(rel)
        if not p.is_absolute():
            p = (study_root(cfg) / p).resolve()
        provenance["candidates_checked"].append(public_path(p))
        if p.is_file():
            rec = {
                "path": public_path(p),
                "sha256": sha256_file(p),
                "bytes": p.stat().st_size,
            }
            provenance["selected"] = rec
            provenance["evidence"].append(
                evidence(
                    cfg["evidence_tags"]["source_data"],
                    "Base network taken from an existing PyPSA-Earth WAPP elec.nc extract.",
                    source=public_path(p),
                )
            )
            if logger:
                logger.info("Using base network %s (sha256=%s)", p, rec["sha256"][:12])
            # Cache a pointer (not a full copy) under data/
            pointer = study_root(cfg) / "data" / "base_network_pointer.json"
            write_json(pointer, rec)
            return p, provenance

    # Fall through: offer clone recipe
    pe = cfg.get("pypsa_earth", {})
    clone_dir = study_root(cfg) / pe.get("clone_dir", "data/external/pypsa-earth")
    provenance["evidence"].append(
        evidence(
            cfg["evidence_tags"]["assumption"],
            "No local elec.nc found. Clone PyPSA-Earth and build WAPP with snakemake "
            "(see fetch_or_build_pypsa_earth).",
            unresolved="Run: python -m src.run --prepare-network --build-pypsa-earth",
        )
    )
    raise FileNotFoundError(
        "No base network found. Checked:\n  - "
        + "\n  - ".join(provenance["candidates_checked"])
        + f"\nClone target would be {clone_dir}. Re-run with --build-pypsa-earth after "
        "installing snakemake/conda, or place elec.nc on a candidate path."
    )


def fetch_or_build_pypsa_earth(cfg: dict[str, Any], logger=None) -> Path:
    """
    Clone the official PyPSA-Earth repository (git) and write a WAPP country config.

    Building ``networks/elec.nc`` still requires snakemake + the PyPSA-Earth
    environment; this function automates clone + config only — no browser download.
    """
    pe = cfg["pypsa_earth"]
    clone_dir = study_root(cfg) / pe["clone_dir"]
    clone_dir.parent.mkdir(parents=True, exist_ok=True)
    if not (clone_dir / ".git").exists():
        if logger:
            logger.info("Cloning %s → %s", pe["repo_url"], clone_dir)
        subprocess.check_call(
            ["git", "clone", "--depth", "1", pe["repo_url"], str(clone_dir)]
        )
    else:
        if logger:
            logger.info("Updating existing clone at %s", clone_dir)
        subprocess.check_call(["git", "fetch", "--depth", "1"], cwd=clone_dir)
        subprocess.check_call(["git", "pull", "--ff-only"], cwd=clone_dir)

    if pe.get("git_ref"):
        subprocess.check_call(["git", "checkout", pe["git_ref"]], cwd=clone_dir)

    countries = pe["wapp_countries"]
    # Minimal overlay config — users merge into config.yaml for snakemake
    overlay = study_root(cfg) / "data" / "pypsa_earth_wapp_countries.yaml"
    write_json(  # store machine-readable country list
        study_root(cfg) / "data" / "pypsa_earth_wapp_countries.json",
        {"countries": countries, "repo": pe["repo_url"], "clone_dir": str(clone_dir)},
    )
    overlay.write_text(
        "# Merge into pypsa-earth config.yaml then:\n"
        "#   snakemake -j1 networks/elec.nc\n"
        "countries:\n"
        + "\n".join(f'  - "{c}"' for c in countries)
        + "\n"
    )
    if logger:
        logger.info("Wrote WAPP country overlay %s", overlay)
        logger.info(
            "Next: cd %s && create config.yaml from config.default.yaml, "
            "merge countries from %s, then snakemake -j1 networks/elec.nc",
            clone_dir,
            overlay,
        )
    return clone_dir


def copy_base_into_processed(src: Path, cfg: dict[str, Any]) -> Path:
    """Copy base network into processed/ so source files are never modified in place."""
    from .config import resolve_path

    dest = resolve_path(cfg, "processed_dir") / "base_elec.nc"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists() or dest.stat().st_mtime < src.stat().st_mtime:
        shutil.copy2(src, dest)
    return dest
