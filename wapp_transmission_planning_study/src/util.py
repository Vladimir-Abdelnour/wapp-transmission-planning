"""Shared helpers: hashing, logging, provenance."""

from __future__ import annotations

import hashlib
import json
import logging
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def setup_logger(log_path: Path, name: str = "wapp_ac_pf") -> logging.Logger:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    fh = logging.FileHandler(log_path)
    fh.setFormatter(fmt)
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(fh)
    logger.addHandler(sh)
    return logger


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def public_path(path: Path | str) -> str:
    """Path stored in manifests. Repo-relative, so a home directory is not recorded."""
    p = Path(path)
    root = Path(__file__).resolve().parents[2]
    try:
        return p.resolve().relative_to(root.resolve()).as_posix()
    except (OSError, ValueError):
        return f"<external>/{p.name}"


def git_info(repo: Path | None = None) -> dict[str, Any]:
    repo = repo or Path.cwd()
    out: dict[str, Any] = {"cwd": public_path(repo)}
    try:
        out["commit"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repo, text=True, stderr=subprocess.DEVNULL
        ).strip()
        out["dirty"] = bool(
            subprocess.check_output(
                ["git", "status", "--porcelain"], cwd=repo, text=True, stderr=subprocess.DEVNULL
            ).strip()
        )
    except Exception as e:
        out["error"] = str(e)
    return out


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, default=str))


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def evidence(
    tag: str,
    statement: str,
    source: str | None = None,
    unresolved: str | None = None,
) -> dict[str, Any]:
    return {
        "tag": tag,
        "statement": statement,
        "source": source,
        "unresolved": unresolved,
    }
