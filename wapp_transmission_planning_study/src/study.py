"""Shared bootstrap for layer scripts."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .config import ensure_output_dirs, load_config, resolve_path, retarget_layer_paths, study_root
from .constants import PRIMARY_GEN, PRIMARY_LOAD, TX_ORDER
from .fetch_network import copy_base_into_processed, resolve_base_network
from .projects import load_projects
from .util import setup_logger


def load_study_config(config_path: Path | None = None) -> dict[str, Any]:
    return load_config(config_path)


def prepare_base(cfg: dict[str, Any], logger=None):
    ensure_output_dirs(cfg)
    base_src, prov = resolve_base_network(cfg, logger=logger)
    base_nc = copy_base_into_processed(base_src, cfg)
    projects_dict = load_projects(resolve_path(cfg, "projects_yaml"))
    return base_nc, projects_dict, prov


def layer_cfg(cfg: dict[str, Any], layer_key: str) -> dict[str, Any]:
    rel = cfg["paths"][layer_key]
    out = retarget_layer_paths(cfg, rel)
    ensure_output_dirs(out)
    return out


def pida_cases(
    cfg: dict[str, Any] | None = None,
    load: str | None = None,
) -> list[tuple[str, str, str]]:
    """Layer-script cases. Default load stays ``PRIMARY_LOAD`` (masterplan).

    ``build_case`` also accepts ``wapp_peak`` and ``pypsa``. Pass ``load`` to
    select one of those without changing ``config.yaml``.
    """
    tx = list((cfg or {}).get("transmission_scenarios") or TX_ORDER)
    load_key = load or PRIMARY_LOAD
    return [(PRIMARY_GEN, load_key, t) for t in tx]


def default_logger(cfg: dict[str, Any], name: str):
    return setup_logger(resolve_path(cfg, "logs_dir") / f"{name}.log", name=name)
