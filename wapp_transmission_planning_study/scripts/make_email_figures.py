"""Generate email-ready figures for the transmission-planning study story."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.output_layout import ARCHIVE_LAYERS

ARCHIVE = ARCHIVE_LAYERS
OUT = ARCHIVE / "email_figures"

PROJECTS = [
    ("ci_ghana", "CI–Ghana"),
    ("ghana_togo_benin", "GH–TG–BJ"),
    ("nigeria_niger_benin_togo_burkina", "North Core"),
    ("all_upgrades", "All upgrades"),
]

PALETTE = {
    "served": "#2ca02c",
    "island_shed": "#d62728",
    "sn0_opf_shed": "#ff7f0e",
    "neutral": "#bdbdbd",
    "good": "#1a9850",
    "bad": "#d73027",
    "accent": "#4575b4",
}


def _save(fig, name: str) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    fig.savefig(path, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return path


def load_tables() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    l2 = pd.read_csv(ARCHIVE / "layer2_fixed_dcpf/tables/layer2_pida_dcpf_summary.csv")
    l2d = pd.read_csv(ARCHIVE / "layer2_fixed_dcpf/tables/layer2_pida_deltas_vs_baseline.csv")
    l3 = pd.read_csv(ARCHIVE / "layer3_min_shed_opf/tables/layer3_min_shed_opf_summary.csv")
    l4 = pd.read_csv(ARCHIVE / "layer4_n1/tables/layer4_n1_summary.csv")
    l4d = pd.read_csv(ARCHIVE / "layer4_n1/tables/layer4_n1_project_deltas.csv")
    return l2, l2d, l3, l4, l4d


def load_islands() -> list[dict]:
    with open(ARCHIVE / "island_audit/island_audit.json") as f:
        return json.load(f)


def fig_load_accounting(l2: pd.DataFrame, l3: pd.DataFrame, islands: list[dict]) -> Path:
    """Where unmet demand lives: islands vs SN0 congestion (two separate problems)."""
    base_l2 = l2.loc[l2.scenario == "baseline"].iloc[0]
    base_l3 = l3.loc[l3.scenario == "baseline"].iloc[0]

    total_mw = float(base_l2.ws_load_mw)
    sn0_load = float(base_l2.sn0_load_mw)
    island_shed = float(base_l2.ws_shedding_mw)
    sn0_opf_shed = float(base_l3.LS_sn0_constrained)

    sat_load = total_mw - sn0_load
    sat_shed = island_shed
    sat_served = sat_load - sat_shed
    sn0_served_pf = sn0_load  # 0 MW shed on SN0 under fixed PF
    sn0_served_opf = sn0_load - sn0_opf_shed

    fig, axes = plt.subplots(1, 2, figsize=(12, 5.5))

    # --- Left: whole-system stack ---
    ax = axes[0]
    categories = ["Whole-system\ndemand"]
    served_sn0 = sn0_served_pf
    served_sat = sat_served
    unserved = island_shed

    ax.bar(0, served_sn0, width=0.55, label=f"SN0 served ({served_sn0:,.0f} MW)", color=PALETTE["served"])
    ax.bar(0, served_sat, width=0.55, bottom=served_sn0,
           label=f"Satellites served ({served_sat:,.0f} MW)", color=PALETTE["accent"], alpha=0.85)
    ax.bar(0, unserved, width=0.55, bottom=served_sn0 + served_sat,
           label=f"Island shedding ({unserved:,.0f} MW)", color=PALETTE["island_shed"])

    ax.set_xlim(-0.6, 0.6)
    ax.set_xticks([0])
    ax.set_xticklabels(categories, fontsize=11)
    ax.set_ylabel("MW")
    ax.set_title("Problem 1 — Topological\n(isolated satellites, cross_SN0 = 0)", fontsize=12, fontweight="bold")
    ax.set_ylim(0, total_mw * 1.08)
    ax.axhline(total_mw, color="k", lw=0.8, ls="--", alpha=0.4)
    ax.text(0.35, total_mw, f"{total_mw:,.0f} MW total", va="bottom", fontsize=10)
    ax.legend(loc="upper right", fontsize=9, framealpha=0.95)

    # --- Right: SN0 OPF stack ---
    ax = axes[1]
    ax.bar(0, sn0_served_opf, width=0.55,
           label=f"Served within limits ({sn0_served_opf:,.0f} MW)", color=PALETTE["served"])
    ax.bar(0, sn0_opf_shed, width=0.55, bottom=sn0_served_opf,
           label=f"SN0 min-shed OPF gap ({sn0_opf_shed:,.0f} MW)", color=PALETTE["sn0_opf_shed"])

    ax.set_xlim(-0.6, 0.6)
    ax.set_xticks([0])
    ax.set_xticklabels(["SN0 backbone\npeak load"], fontsize=11)
    ax.set_ylabel("MW")
    ax.set_title("Problem 2 — Thermal / transfer\n(min-shed OPF on SN0)", fontsize=12, fontweight="bold")
    ax.set_ylim(0, sn0_load * 1.08)
    ax.axhline(sn0_load, color="k", lw=0.8, ls="--", alpha=0.4)
    ax.text(0.35, sn0_load, f"{sn0_load:,.0f} MW SN0 load", va="bottom", fontsize=10)
    ax.legend(loc="upper right", fontsize=9, framealpha=0.95)

    fig.suptitle(
        "Two separate unmet-demand problems — PIDA corridors do not fix either in this model",
        fontsize=13, fontweight="bold", y=1.02,
    )
    fig.text(
        0.5, -0.02,
        "Primary case: GEM + Master Plan 2018 · Fixed DC PF (left) · Constrained min-shed DC OPF (right)",
        ha="center", fontsize=9, color="#444",
    )
    return _save(fig, "fig_a_two_problems_load_accounting.png")


def fig_island_shedding_by_country(islands: list[dict]) -> Path:
    """775 MW island floor by country."""
    rows = [r for r in islands if r["sn"] != "0" and float(r.get("shed_mw", 0)) > 0.5]
    by_country: dict[str, float] = {}
    for r in rows:
        for c, _n in r.get("countries", {}).items():
            by_country[c] = by_country.get(c, 0) + float(r["shed_mw"])

    # If single-country islands, countries dict has counts not MW — use primary country from load
    by_country = {}
    labels_detail = []
    for r in rows:
        c = max(r.get("countries", {"??": 1}), key=r.get("countries", {"??": 1}).get)
        mw = float(r["shed_mw"])
        by_country[c] = by_country.get(c, 0) + mw
        labels_detail.append(f"SN{r['sn']} ({c})")

    items = sorted(by_country.items(), key=lambda x: -x[1])
    countries = [c for c, _ in items]
    values = [v for _, v in items]

    country_names = {"NG": "Nigeria", "CI": "Côte d'Ivoire", "LR": "Liberia", "NE": "Niger"}
    ylabels = [f"{country_names.get(c, c)} ({c})" for c in countries]

    fig, ax = plt.subplots(figsize=(9, 4.5))
    y = np.arange(len(countries))
    bars = ax.barh(y, values, color=PALETTE["island_shed"], height=0.6)
    ax.set_yticks(y)
    ax.set_yticklabels(ylabels)
    ax.invert_yaxis()
    ax.set_xlabel("Island shedding (MW)")
    ax.set_title("775 MW island shedding by country\n(9 electrically isolated sub-networks)", fontweight="bold")

    total = sum(values)
    for bar, v in zip(bars, values):
        ax.text(v + 8, bar.get_y() + bar.get_height() / 2, f"{v:.0f} MW ({100*v/total:.0f}%)",
                va="center", fontsize=10)
    ax.set_xlim(0, max(values) * 1.25)
    ax.axvline(total, color="k", ls=":", lw=1, alpha=0.5)
    ax.text(total, len(countries) - 0.15, f"  Total {total:.0f} MW", fontsize=10, color="#333")

    # Per-island detail as table inset
    detail = [r for r in islands if r["sn"] != "0" and float(r.get("shed_mw", 0)) > 0.5]
    detail.sort(key=lambda r: -float(r["shed_mw"]))
    table_txt = "Top islands: " + ", ".join(
        f"SN{r['sn']} {float(r['shed_mw']):.0f} MW" for r in detail[:5]
    )
    fig.text(0.5, -0.06, table_txt + " …", ha="center", fontsize=8.5, color="#555")
    return _save(fig, "fig_b_island_shedding_by_country.png")


def fig_pida_scorecard(l2d: pd.DataFrame, l3: pd.DataFrame, l4d: pd.DataFrame) -> Path:
    """One heatmap: what each PIDA project actually changes vs baseline."""
    labels = [lbl for _, lbl in PROJECTS]
    metrics = [
        ("Δ SN0 overload\nlines (>100%)", "delta_sn0_n_lines_gt_100pct", l2d, True),
        ("Δ SN0 mean\nloading", "delta_sn0_line_loading_mean", l2d, True),
        ("SN0 OPF load\nrestored (MW)", "restored_mw_vs_baseline", l3, True),
        ("Δ N-1 worst\n# overloads", "delta_n1_n_overloads_worst", l4d, True),
    ]

    data = []
    for _, lbl in PROJECTS:
        row = []
        for _title, col, df, _lower_better in metrics:
            if col == "restored_mw_vs_baseline":
                sub = l3.loc[l3.label.str.contains(lbl.split("(")[0].strip()[:8], regex=False)]
                if sub.empty:
                    sub = l3.iloc[1:]  # fallback by order
                # match by scenario key
                key = [k for k, l in PROJECTS if l == lbl][0]
                val = float(l3.loc[l3.scenario == key, col].iloc[0])
            else:
                key = [k for k, l in PROJECTS if l == lbl][0]
                val = float(df.loc[df.scenario == key, col].iloc[0])
            row.append(val)
        data.append(row)

    arr = np.array(data)
    # Normalize each column for color (sign-aware: negative = good for overload metrics)
    norm = np.zeros_like(arr)
    for j, (_t, _c, _df, lower_better) in enumerate(metrics):
        col = arr[:, j]
        if j == 2:  # restored MW — zero is neutral
            norm[:, j] = 0
            continue
        mx = np.max(np.abs(col)) or 1
        norm[:, j] = -col / mx if lower_better else col / mx

    fig, ax = plt.subplots(figsize=(10, 5.5))
    im = ax.imshow(norm, cmap="RdYlGn", vmin=-1, vmax=1, aspect="auto")

    ax.set_xticks(range(len(metrics)))
    ax.set_xticklabels([m[0] for m in metrics], fontsize=10)
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels, fontsize=11)
    ax.set_title("PIDA project scorecard vs baseline\n(green = improvement, red = worse, white = no change)",
                 fontweight="bold", pad=12)

    for i in range(len(labels)):
        for j in range(len(metrics)):
            val = arr[i, j]
            if j == 0:
                txt = f"{val:+.0f}"
            elif j == 1:
                txt = f"{val:+.3f}"
            elif j == 2:
                txt = f"{val:.0f}"
            else:
                txt = f"{val:+.0f}"
            color = "white" if abs(norm[i, j]) > 0.55 else "black"
            ax.text(j, i, txt, ha="center", va="center", fontsize=11, fontweight="bold", color=color)

    cbar = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    cbar.set_label("Relative effect (column-normalized)", fontsize=9)
    fig.text(
        0.5, -0.04,
        "Layer 2 fixed DC PF · Layer 3 min-shed OPF · Layer 4 N-1 at OPF dispatch · GEM + Master Plan",
        ha="center", fontsize=9, color="#444",
    )
    return _save(fig, "fig_c_pida_scorecard.png")


def fig_intact_vs_security(l2: pd.DataFrame, l4: pd.DataFrame) -> Path:
    """North Core helps intact overloads but not N-1; CI–Ghana the opposite."""
    base = l2.loc[l2.scenario == "baseline"].iloc[0]
    base_n1 = l4.loc[l4.scenario == "baseline"].iloc[0]
    base_over = int(base.sn0_n_lines_gt_100pct)
    base_n1_count = float(base_n1.n1_n_overloads_worst_finite)

    names = [lbl for _, lbl in PROJECTS]
    intact_delta = []
    n1_delta = []
    for key, _ in PROJECTS:
        row = l2.loc[l2.scenario == key].iloc[0]
        n1_row = l4.loc[l4.scenario == key].iloc[0]
        intact_delta.append(int(row.sn0_n_lines_gt_100pct) - base_over)
        n1_delta.append(float(n1_row.n1_n_overloads_worst_finite) - base_n1_count)

    fig, ax = plt.subplots(figsize=(10, 5.5))
    x = np.arange(len(names))
    w = 0.38
    b1 = ax.bar(x - w / 2, intact_delta, w, label="Δ SN0 intact overload lines (>100%)",
                color=[PALETTE["good"] if v < 0 else PALETTE["bad"] if v > 0 else PALETTE["neutral"] for v in intact_delta])
    b2 = ax.bar(x + w / 2, n1_delta, w, label="Δ N-1 worst-case # overload lines",
                color=[PALETTE["good"] if v < 0 else PALETTE["bad"] if v > 0 else PALETTE["neutral"] for v in n1_delta])

    ax.axhline(0, color="k", lw=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels(names, rotation=15, ha="right")
    ax.set_ylabel("Change vs baseline (negative = better)")
    ax.set_title("Intact congestion vs post-contingency security trade-off\n(same projects, different metrics)",
                 fontweight="bold")
    ax.legend(loc="upper left", fontsize=9)

    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            if abs(h) < 0.05:
                continue
            ax.text(bar.get_x() + bar.get_width() / 2, h + (0.8 if h >= 0 else -1.2),
                    f"{h:+.0f}", ha="center", va="bottom" if h >= 0 else "top", fontsize=9)

    ax.annotate(
        "North Core: best intact relief\nbut worse N-1 screen",
        xy=(2, intact_delta[2]), xytext=(2.8, -14),
        arrowprops=dict(arrowstyle="->", color="#333"), fontsize=9, color="#333",
    )
    ax.annotate(
        "CI–Ghana: only project\nthat improves N-1",
        xy=(0, n1_delta[0]), xytext=(0.5, -18),
        arrowprops=dict(arrowstyle="->", color="#333"), fontsize=9, color="#333",
    )

    fig.text(
        0.5, -0.02,
        "Operating point: constrained min-shed OPF dispatch · 531 SN0 line-outage contingencies",
        ha="center", fontsize=9, color="#444",
    )
    return _save(fig, "fig_d_intact_vs_n1_tradeoff.png")


def fig_opf_restoration(l3: pd.DataFrame) -> Path:
    """All projects restore 0 MW — flat line makes the point visually."""
    names = ["Baseline"] + [lbl for _, lbl in PROJECTS]
    keys = ["baseline"] + [k for k, _ in PROJECTS]
    shed = [float(l3.loc[l3.scenario == k, "LS_sn0_constrained"].iloc[0]) for k in keys]
    restored = [float(l3.loc[l3.scenario == k, "restored_mw_vs_baseline"].iloc[0]) for k in keys]

    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(range(len(names)), shed, "o-", color=PALETTE["sn0_opf_shed"], lw=2.5, ms=10,
            label="SN0 constrained min-shed (MW)")
    ax.axhline(shed[0], color=PALETTE["sn0_opf_shed"], ls="--", alpha=0.5)
    ax.set_xticks(range(len(names)))
    ax.set_xticklabels(names, rotation=20, ha="right")
    ax.set_ylabel("MW")
    ax.set_title("No PIDA scenario restores SN0 load serving\n(binding bottlenecks lie off project corridors)",
                 fontweight="bold")
    ax.set_ylim(shed[0] * 0.92, shed[0] * 1.02)

    for i, (s, r) in enumerate(zip(shed, restored)):
        ax.text(i, s + 4, f"{s:.0f} MW\n(restored {r:.0f})", ha="center", fontsize=9)

    ax.legend(loc="lower right")
    return _save(fig, "fig_e_opf_zero_restoration.png")


def main() -> None:
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.size": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    l2, l2d, l3, l4, l4d = load_tables()
    islands = load_islands()

    paths = [
        fig_load_accounting(l2, l3, islands),
        fig_island_shedding_by_country(islands),
        fig_pida_scorecard(l2d, l3, l4d),
        fig_intact_vs_security(l2, l4),
        fig_opf_restoration(l3),
    ]
    print("Wrote email figures to:", OUT.resolve())
    for p in paths:
        print(" ", p.name)


if __name__ == "__main__":
    main()
