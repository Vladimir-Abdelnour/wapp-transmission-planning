"""Comparative visualizations."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


def _save(fig, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def plot_loading_heatmap(df: pd.DataFrame, figures_dir: Path) -> Path:
    """Mean line loading by (gen, load) × transmission scenario."""
    pivot = df.pivot_table(
        index=["generation_dataset", "load_dataset"],
        columns="transmission_scenario",
        values="line_loading_mean",
        aggfunc="first",
    )
    fig, ax = plt.subplots(figsize=(10, 4))
    im = ax.imshow(pivot.values, aspect="auto", cmap="YlOrRd")
    ax.set_xticks(range(len(pivot.columns)))
    ax.set_xticklabels(list(pivot.columns), rotation=30, ha="right")
    ax.set_yticks(range(len(pivot.index)))
    ax.set_yticklabels([f"{a}|{b}" for a, b in pivot.index])
    ax.set_title("Mean line loading (p.u. of s_nom)")
    fig.colorbar(im, ax=ax, fraction=0.046)
    return _save(fig, figures_dir / "mean_line_loading.png")


def plot_congestion_bars(df: pd.DataFrame, figures_dir: Path) -> Path:
    fig, ax = plt.subplots(figsize=(11, 5))
    order = [
        "baseline",
        "ci_ghana",
        "ghana_togo_benin",
        "nigeria_niger_benin_togo_burkina",
        "clsg",
        "all_upgrades",
    ]
    xlabels = []
    vals85 = []
    vals100 = []
    for (gen, load), g in df.groupby(["generation_dataset", "load_dataset"]):
        for tx in order:
            sub = g[g["transmission_scenario"] == tx]
            if sub.empty:
                continue
            xlabels.append(f"{gen[:3]}|{load[:3]}|{tx[:8]}")
            vals85.append(float(sub.iloc[0]["pct_lines_gt_85pct"]))
            vals100.append(float(sub.iloc[0]["pct_lines_gt_100pct"]))
    import numpy as np

    x = np.arange(len(xlabels))
    ax.bar(x - 0.2, vals85, 0.4, label=">85%")
    ax.bar(x + 0.2, vals100, 0.4, label=">100%")
    ax.set_xticks(x)
    ax.set_xticklabels(xlabels, rotation=90, fontsize=7)
    ax.set_ylabel("% of lines")
    ax.set_title("Thermal congestion / overload share by case")
    ax.legend()
    return _save(fig, figures_dir / "congestion_share.png")


def plot_convergence(df: pd.DataFrame, figures_dir: Path) -> Path:
    fig, ax = plt.subplots(figsize=(8, 3))
    conv = df["convergence_status"].astype(bool).value_counts()
    ax.bar(["converged", "failed"], [int(conv.get(True, 0)), int(conv.get(False, 0))])
    ax.set_title("AC power-flow convergence across 24 cases")
    ax.set_ylabel("cases")
    return _save(fig, figures_dir / "convergence.png")


def make_all_figures(df: pd.DataFrame, figures_dir: Path) -> list[Path]:
    paths = []
    try:
        paths.append(plot_loading_heatmap(df, figures_dir))
        paths.append(plot_congestion_bars(df, figures_dir))
        paths.append(plot_convergence(df, figures_dir))
    except Exception:
        raise
    return paths
