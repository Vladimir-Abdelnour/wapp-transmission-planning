"""Baseline-versus-project congestion sets for the dual-load DC OPF case studies."""

from __future__ import annotations

import pandas as pd

CONGESTION_THRESHOLD = 0.85


def country_label(country_a, country_b) -> str:
    """Single country when both ends match, otherwise ``country_a–country_b``."""
    a = "" if pd.isna(country_a) else str(country_a)
    b = "" if pd.isna(country_b) else str(country_b)
    if a in ("", "nan"):
        return "" if b in ("", "nan") else b
    if b in ("", "nan") or a == b:
        return a
    return f"{a}–{b}"


def build_congestion_delta(
    baseline: pd.DataFrame,
    project: pd.DataFrame,
    threshold: float = CONGESTION_THRESHOLD,
) -> pd.DataFrame:
    """Line-level status versus the baseline constrained OPF.

    ``alleviated`` lines were above ``threshold`` in the baseline and are not in
    the project. ``newly_congested`` is the opposite. Lines above the threshold
    in both solves are ``still_congested``.
    """
    keep = ["line_id", "loading", "country_a", "country_b"]
    base = baseline[keep].copy()
    proj = project[keep].copy()
    base["line_id"] = base["line_id"].astype(str)
    proj["line_id"] = proj["line_id"].astype(str)
    merged = base.merge(proj, on="line_id", how="outer", suffixes=("_baseline", "_project"))
    country_a = merged["country_a_project"].where(
        merged["country_a_project"].notna(), merged["country_a_baseline"]
    )
    country_b = merged["country_b_project"].where(
        merged["country_b_project"].notna(), merged["country_b_baseline"]
    )
    loading_b = merged["loading_baseline"].astype(float)
    loading_p = merged["loading_project"].astype(float)
    congested_b = loading_b > threshold
    congested_p = loading_p > threshold
    status = pd.Series("below_threshold_both", index=merged.index, dtype=object)
    status.loc[congested_b & congested_p] = "still_congested"
    status.loc[congested_b & ~congested_p] = "alleviated"
    status.loc[~congested_b & congested_p] = "newly_congested"
    out = pd.DataFrame(
        {
            "line_id": merged["line_id"].astype(str),
            "country": [country_label(a, b) for a, b in zip(country_a, country_b)],
            "loading_baseline": loading_b,
            "loading_project": loading_p,
            "delta_loading": loading_p - loading_b,
            "status": status.to_numpy(),
        }
    )
    rank_key = out["delta_loading"].abs()
    rank_key = rank_key.fillna(out["loading_project"].abs()).fillna(out["loading_baseline"].abs())
    out = out.assign(_rank=rank_key).sort_values("_rank", ascending=False).drop(columns="_rank")
    return out.reset_index(drop=True)


def top_congestion_changes(delta: pd.DataFrame, n: int = 15) -> pd.DataFrame:
    """Top ``n`` alleviated and top ``n`` newly congested lines by |delta loading|."""
    parts: list[pd.DataFrame] = []
    for status in ("alleviated", "newly_congested"):
        sub = delta.loc[delta["status"] == status].copy()
        rank_key = sub["delta_loading"].abs()
        rank_key = rank_key.fillna(sub["loading_project"].abs()).fillna(sub["loading_baseline"].abs())
        sub = sub.assign(_rank=rank_key).sort_values("_rank", ascending=False).head(n)
        sub.insert(0, "change", status)
        sub.insert(1, "rank", range(1, len(sub) + 1))
        parts.append(sub.drop(columns="_rank"))
    if not parts:
        return pd.DataFrame(
            columns=[
                "change",
                "rank",
                "line_id",
                "country",
                "loading_baseline",
                "loading_project",
                "delta_loading",
                "status",
            ]
        )
    return pd.concat(parts, ignore_index=True)
