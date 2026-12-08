"""Load study configuration and resolve paths."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

STUDY_ROOT = Path(__file__).resolve().parents[1]


def study_root(cfg: dict[str, Any] | None = None) -> Path:
    if cfg and cfg.get("_study_root"):
        return Path(cfg["_study_root"])
    return STUDY_ROOT


def load_config(path: Path | None = None) -> dict[str, Any]:
    if path is None:
        cwd_cfg = Path.cwd() / "config.yaml"
        path = cwd_cfg if cwd_cfg.exists() else STUDY_ROOT / "config.yaml"
    path = Path(path).resolve()
    with open(path) as f:
        cfg = yaml.safe_load(f)
    cfg["_config_path"] = str(path)
    cfg["_study_root"] = str(path.parent)
    return cfg


def resolve_path(cfg: dict[str, Any], key: str) -> Path:
    rel = cfg["paths"][key]
    p = Path(rel)
    if not p.is_absolute():
        p = study_root(cfg) / p
    return p


def case_id(gen: str, load: str, tx: str) -> str:
    return f"gen_{gen}__load_{load}__tx_{tx}"


def retarget_layer_paths(cfg: dict[str, Any], layer_dir: Path | str) -> dict[str, Any]:
    """Point cases/tables/figures at a layer folder; keep processed + logs shared."""
    root = Path(layer_dir)
    if not root.is_absolute():
        root = study_root(cfg) / root
    cfg = dict(cfg)
    paths = dict(cfg["paths"])
    paths["outputs_dir"] = str(root)
    paths["cases_dir"] = str(root / "cases")
    paths["tables_dir"] = str(root / "tables")
    paths["figures_dir"] = str(root / "figures")
    cfg["paths"] = paths
    return cfg


def ensure_output_dirs(cfg: dict[str, Any]) -> None:
    for key, rel in cfg.get("paths", {}).items():
        if not isinstance(rel, str):
            continue
        if key.endswith("_dir") or key.endswith("_path"):
            p = Path(rel)
            if not p.is_absolute():
                p = study_root(cfg) / p
            # files vs dirs: create parent for *_path, dir itself for *_dir
            if key.endswith("_dir"):
                p.mkdir(parents=True, exist_ok=True)
            else:
                p.parent.mkdir(parents=True, exist_ok=True)
