"""Comparative visualizations."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Polygon
from matplotlib import patheffects as pe
from shapely.geometry import box, shape
from shapely.ops import unary_union

logger = logging.getLogger(__name__)

COLOR_BELOW = "#4fc3f7"
COLOR_CONGESTED = "#ffb74d"
COLOR_OVERLOAD = "#ef5350"
COLOR_UNKNOWN = "#bdbdbd"
COLOR_NETWORK = "#cfcfcf"
COLOR_UPGRADE = "#e040fb"
COLOR_REINFORCED = "#6a1b9a"
# Constrained DC OPF holds |flow| at s_nom. A few thousandths above 1.0 is solver
# tolerance, not an overload. Red is used only above this threshold.
OVERLOAD_ABOVE = 1.005
WGS84 = "EPSG:4326"
FIGURE_DPI = 600
MAP_FOOTNOTE = (
    "Interconnected WAPP transmission network (PyPSA sub-network 0); "
    "satellite islands excluded."
)
_BORDER_GEOJSON = Path(__file__).resolve().parents[1] / "data" / "west_africa_admin0_110m.geojson"
_BORDER_RINGS: list[np.ndarray] | None = None
# CartoDB raster tiles now return an API-key watermark. World Topo is the
# high-resolution stand-in: pale land, blue water, borders, and place names.
_TOPO_ZOOM = 8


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
    x = np.arange(len(xlabels))
    ax.bar(x - 0.2, vals85, 0.4, label=">85%")
    ax.bar(x + 0.2, vals100, 0.4, label=">100%")
    ax.set_xticks(x)
    ax.set_xticklabels(xlabels, rotation=90, fontsize=7)
    ax.set_ylabel("% of lines")
    ax.set_title("Thermal congestion / overload share by case")
    ax.legend()
    return _save(fig, figures_dir / "congestion_share.png")


def _satellite_tile_source():
    import contextily as cx

    return cx.providers.Esri.WorldImagery


def _add_satellite_basemap(ax, crs: str = WGS84) -> bool:
    """Return True if Esri World Imagery tiles were added."""
    try:
        import contextily as cx

        cx.add_basemap(
            ax,
            crs=crs,
            source=_satellite_tile_source(),
            zoom="auto",
            attribution=False,
        )
        return True
    except Exception as exc:
        logger.warning("Satellite basemap unavailable (%s); using plain background.", exc)
        ax.set_facecolor("#f7f7f7")
        return False


def country_labels_from_lines(lines_df: pd.DataFrame) -> pd.DataFrame:
    """Approximate country label positions from line endpoint coordinates."""
    rows = []
    countries = pd.unique(
        pd.concat([lines_df["country_a"], lines_df["country_b"]], ignore_index=True).astype(str)
    )
    for country in countries:
        if not country or country == "nan":
            continue
        mask = (lines_df["country_a"].astype(str) == country) | (
            lines_df["country_b"].astype(str) == country
        )
        sub = lines_df.loc[mask]
        if sub.empty:
            continue
        rows.append(
            {
                "country": country,
                "lon": float(pd.concat([sub["bus0_lon"], sub["bus1_lon"]]).mean()),
                "lat": float(pd.concat([sub["bus0_lat"], sub["bus1_lat"]]).mean()),
            }
        )
    return pd.DataFrame(rows)


def loading_band_color(loading: float) -> str:
    if not np.isfinite(loading):
        return COLOR_UNKNOWN
    if loading > OVERLOAD_ABOVE:
        return COLOR_OVERLOAD
    if loading > 0.85:
        return COLOR_CONGESTED
    return COLOR_BELOW


def _exterior_rings(geometry: dict):
    kind = geometry.get("type")
    coords = geometry.get("coordinates") or []
    if kind == "Polygon" and coords:
        yield coords[0]
    elif kind == "MultiPolygon":
        for poly in coords:
            if poly:
                yield poly[0]
    elif kind == "GeometryCollection":
        for child in geometry.get("geometries") or []:
            yield from _exterior_rings(child)


def _border_rings() -> list[np.ndarray]:
    """Natural Earth 110m West Africa admin-0 exteriors, cached after first read."""
    global _BORDER_RINGS
    if _BORDER_RINGS is not None:
        return _BORDER_RINGS
    rings: list[np.ndarray] = []
    if not _BORDER_GEOJSON.exists():
        logger.warning("Country borders missing: %s", _BORDER_GEOJSON)
        _BORDER_RINGS = rings
        return rings
    data = json.loads(_BORDER_GEOJSON.read_text(encoding="utf-8"))
    for feature in data.get("features", []):
        for ring in _exterior_rings(feature.get("geometry") or {}):
            arr = np.asarray(ring, dtype=float)
            if arr.ndim == 2 and arr.shape[1] >= 2 and len(arr) >= 2:
                rings.append(arr[:, :2])
    _BORDER_RINGS = rings
    return rings


def _add_country_borders(ax, *, on_satellite: bool) -> None:
    color = "#f2f2f2" if on_satellite else "#6e6e6e"
    for ring in _border_rings():
        ax.plot(
            ring[:, 0],
            ring[:, 1],
            color=color,
            linewidth=0.8,
            alpha=0.85,
            solid_capstyle="round",
            zorder=3,
        )


def _line_arrays(lines_df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    coords = lines_df[["bus0_lon", "bus0_lat", "bus1_lon", "bus1_lat"]].to_numpy(dtype=float)
    finite = np.isfinite(coords).all(axis=1)
    coords = coords[finite]
    segments = coords.reshape((-1, 2, 2)) if len(coords) else np.empty((0, 2, 2))
    return segments, finite


def line_map_extent(lines_df: pd.DataFrame, pad: float = 0.04) -> tuple[float, float, float, float]:
    segments, _ = _line_arrays(lines_df)
    if len(segments) == 0:
        return (-18.0, 16.0, 3.0, 17.0)
    lons = segments[:, :, 0].ravel()
    lats = segments[:, :, 1].ravel()
    pad_x = pad * (float(lons.max() - lons.min()) or 1.0)
    pad_y = pad * (float(lats.max() - lats.min()) or 1.0)
    return (
        float(lons.min() - pad_x),
        float(lons.max() + pad_x),
        float(lats.min() - pad_y),
        float(lats.max() + pad_y),
    )


def _line_widths(s_nom: np.ndarray) -> np.ndarray:
    finite_s = s_nom[np.isfinite(s_nom) & (s_nom > 0)]
    s_ref = float(np.nanpercentile(finite_s, 90)) if len(finite_s) else 1.0
    s_ref = max(s_ref, 1.0)
    return 1.0 + 2.0 * np.clip(np.nan_to_num(s_nom, nan=0.0) / s_ref, 0.0, 1.4)


def _topo_tile_source():
    import contextily as cx

    return cx.providers.Esri.WorldTopoMap


def _add_topo_basemap(ax) -> bool:
    """High-resolution labeled basemap. CartoDB's equivalent tiles require a key."""
    try:
        import contextily as cx

        cx.add_basemap(
            ax,
            crs=WGS84,
            source=_topo_tile_source(),
            zoom=_TOPO_ZOOM,
            attribution=False,
        )
        return True
    except Exception as exc:
        logger.warning("Topo basemap unavailable (%s); using plain background.", exc)
        ax.set_facecolor("#f7f7f7")
        return False


def _paint_basemap(ax, extent: tuple[float, float, float, float], basemap: str) -> str:
    """Return 'satellite', 'topo', or 'plain'."""
    ax.set_xlim(extent[0], extent[1])
    ax.set_ylim(extent[2], extent[3])
    ax.set_aspect("auto")
    if basemap == "satellite" and _add_satellite_basemap(ax):
        mode = "satellite"
    elif _add_topo_basemap(ax):
        mode = "topo"
    else:
        ax.set_facecolor("#f7f7f7")
        mode = "plain"
    ax.set_xlim(extent[0], extent[1])
    ax.set_ylim(extent[2], extent[3])
    if mode == "plain":
        _add_country_borders(ax, on_satellite=False)
    elif mode == "satellite":
        _add_country_borders(ax, on_satellite=True)
    return mode


def _resolved_labels(lines_df: pd.DataFrame, country_labels: pd.DataFrame | None) -> pd.DataFrame:
    if country_labels is not None and not country_labels.empty:
        return country_labels
    return country_labels_from_lines(lines_df)


def _draw_country_labels(ax, labels: pd.DataFrame, *, on_satellite: bool) -> None:
    if labels.empty:
        return
    label_color = "white" if on_satellite else "#636363"
    stroke = [pe.withStroke(linewidth=2.5, foreground="black")] if on_satellite else []
    for row in labels.itertuples(index=False):
        ax.text(
            float(row.lon),
            float(row.lat),
            str(row.country),
            fontsize=8 if on_satellite else 7,
            ha="center",
            va="center",
            color=label_color,
            alpha=0.95,
            zorder=7,
            path_effects=stroke,
        )


def _save_map(fig, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=FIGURE_DPI, bbox_inches="tight", facecolor="white", pad_inches=0.15)
    plt.close(fig)
    return path


def _add_loading_lines(ax, lines_df: pd.DataFrame, *, width_scale: float = 1.0, exclude_ids=None) -> None:
    if exclude_ids:
        keep = ~lines_df["line_id"].astype(str).isin({str(x) for x in exclude_ids})
        lines_df = lines_df.loc[keep]
    segments, finite = _line_arrays(lines_df)
    if len(segments) == 0:
        return
    loading = lines_df["loading"].to_numpy(dtype=float)[finite]
    s_nom = lines_df["s_nom_mva"].to_numpy(dtype=float)[finite]
    colors = [loading_band_color(float(x)) for x in loading]
    collection = LineCollection(
        segments,
        colors=colors,
        linewidths=_line_widths(s_nom) * width_scale,
        capstyle="round",
        joinstyle="round",
        alpha=0.95,
        zorder=4,
    )
    ax.add_collection(collection)


def _add_topology_lines(
    ax,
    lines_df: pd.DataFrame,
    project_line_ids,
    *,
    draw_existing: bool = True,
    existing_color: str = COLOR_NETWORK,
    highlight_color: str = COLOR_UPGRADE,
) -> None:
    segments, finite = _line_arrays(lines_df)
    if len(segments) == 0:
        return
    highlight = {str(x) for x in project_line_ids}
    ids = lines_df["line_id"].astype(str).to_numpy()[finite]
    mask = np.array([line_id in highlight for line_id in ids])
    if draw_existing and (~mask).any():
        ax.add_collection(
            LineCollection(
                segments[~mask],
                colors=existing_color,
                linewidths=1.15,
                capstyle="round",
                alpha=0.9,
                zorder=4,
            )
        )
    if mask.any():
        ax.add_collection(
            LineCollection(
                segments[mask],
                colors="#ffffff",
                linewidths=4.4,
                capstyle="round",
                alpha=0.95,
                zorder=5,
            )
        )
        ax.add_collection(
            LineCollection(
                segments[mask],
                colors=highlight_color,
                linewidths=2.5,
                capstyle="round",
                alpha=1.0,
                zorder=6,
            )
        )


def _add_compass(ax) -> None:
    """North arrow in the upper right, over the Sahara."""
    cx, cy, h, w = 0.91, 0.86, 0.048, 0.013
    transform = ax.transAxes
    ax.add_patch(
        Polygon(
            [(cx, cy + h), (cx - w, cy), (cx + w, cy)],
            closed=True,
            facecolor="#111111",
            edgecolor="#111111",
            linewidth=0.4,
            transform=transform,
            zorder=25,
            clip_on=False,
        )
    )
    ax.add_patch(
        Polygon(
            [(cx, cy - h * 0.82), (cx - w, cy), (cx + w, cy)],
            closed=True,
            facecolor="white",
            edgecolor="#111111",
            linewidth=0.6,
            transform=transform,
            zorder=25,
            clip_on=False,
        )
    )
    ax.text(
        cx,
        cy + h + 0.008,
        "N",
        transform=transform,
        ha="center",
        va="bottom",
        fontsize=11,
        fontweight="bold",
        color="#111111",
        zorder=26,
        clip_on=False,
    )


def _add_north_arrow(ax) -> None:
    x, y = 0.93, 0.78
    ax.annotate(
        "",
        xy=(x, y + 0.09),
        xytext=(x, y),
        xycoords=ax.transAxes,
        textcoords=ax.transAxes,
        arrowprops={
            "arrowstyle": "-|>",
            "color": "#111111",
            "lw": 1.6,
            "mutation_scale": 16,
        },
        zorder=20,
    )
    ax.text(
        x,
        y + 0.115,
        "N",
        transform=ax.transAxes,
        ha="center",
        va="bottom",
        fontsize=11,
        fontweight="bold",
        color="#111111",
        zorder=21,
        path_effects=[pe.withStroke(linewidth=2.0, foreground="white")],
    )


def _add_map_legend(ax, entries: list[tuple[str, str]]) -> None:
    """Legend over the Atlantic, clear of the north arrow and the Nigerian grid."""
    handles = [
        Line2D([0], [0], color=color, lw=1.6, solid_capstyle="round", label=label)
        for color, label in entries
    ]
    legend = ax.legend(
        handles=handles,
        loc="lower left",
        frameon=True,
        framealpha=0.94,
        facecolor="white",
        edgecolor="#9e9e9e",
        fontsize=9,
        borderpad=0.55,
        labelspacing=0.35,
        handlelength=2.4,
        handletextpad=0.6,
    )
    legend.set_zorder(30)


def _loading_legend(highlight_color: str | None) -> list[tuple[str, str]]:
    entries = [
        (COLOR_BELOW, "≤ 85% of rating"),
        (COLOR_CONGESTED, "85–100% of rating"),
    ]
    if highlight_color is not None:
        entries.append((highlight_color, "Second circuit"))
    return entries


def _topology_legend(existing_color: str, highlight_color: str | None) -> list[tuple[str, str]]:
    entries = [(existing_color, "Existing line")]
    if highlight_color is not None:
        entries.append((highlight_color, "Second circuit"))
    return entries


def _finish_geo_ax(
    ax,
    *,
    on_satellite: bool,
    legend_entries: list[tuple[str, str]] | None = None,
) -> None:
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.tick_params(length=0)
    ax.set_title("")
    if not on_satellite:
        ax.set_facecolor("#f7f7f7")
    _add_north_arrow(ax)
    if legend_entries:
        _add_map_legend(ax, legend_entries)


def plot_sn0_line_loading_map(
    lines_df: pd.DataFrame,
    path: Path | None = None,
    *,
    title: str,
    subtitle: str = MAP_FOOTNOTE,
    country_labels: pd.DataFrame | None = None,
    basemap: str = "satellite",
    ax=None,
    extent: tuple[float, float, float, float] | None = None,
) -> Path | None:
    """Geographic lines coloured by constrained-OPF utilization (|p0| / s_nom)."""
    own_figure = ax is None
    if own_figure:
        _fig, ax = plt.subplots(figsize=(13.0, 5.8))
    if extent is None:
        extent = line_map_extent(lines_df)
    mode = _paint_basemap(ax, extent, basemap)
    _add_loading_lines(ax, lines_df)
    if mode == "plain":
        _draw_country_labels(ax, _resolved_labels(lines_df, country_labels), on_satellite=False)
    _finish_geo_ax(ax, on_satellite=mode == "satellite", legend_entries=_loading_legend(None))
    if not own_figure:
        return path
    if path is None:
        raise ValueError("path is required when plot_sn0_line_loading_map creates the figure")
    return _save_map(ax.figure, path)


def plot_project_topology_panel(
    lines_df: pd.DataFrame,
    project_line_ids,
    path: Path | None = None,
    *,
    title: str,
    subtitle: str = MAP_FOOTNOTE,
    country_labels: pd.DataFrame | None = None,
    basemap: str = "satellite",
    ax=None,
    extent: tuple[float, float, float, float] | None = None,
    highlight_color: str = COLOR_UPGRADE,
) -> Path | None:
    """Full network in gray with added or uprated lines in the highlight color."""
    own_figure = ax is None
    if own_figure:
        _fig, ax = plt.subplots(figsize=(13.0, 5.8))
    if extent is None:
        extent = line_map_extent(lines_df)
    mode = _paint_basemap(ax, extent, basemap)
    existing_color = "#455A64" if mode == "topo" else COLOR_NETWORK
    _add_topology_lines(
        ax,
        lines_df,
        project_line_ids,
        existing_color=existing_color,
        highlight_color=highlight_color,
    )
    if mode == "plain":
        _draw_country_labels(ax, _resolved_labels(lines_df, country_labels), on_satellite=False)
    reinforced = highlight_color if project_line_ids else None
    _finish_geo_ax(
        ax,
        on_satellite=mode == "satellite",
        legend_entries=_topology_legend(existing_color, reinforced),
    )
    if not own_figure:
        return path
    if path is None:
        raise ValueError("path is required when plot_project_topology_panel creates the figure")
    return _save_map(ax.figure, path)


def plot_dual_panel_upgrade_and_loading(
    lines_df: pd.DataFrame,
    project_line_ids,
    path: Path,
    *,
    title: str,
    footnote: str = MAP_FOOTNOTE,
    country_labels: pd.DataFrame | None = None,
    basemap: str = "satellite",
    highlight_color: str = COLOR_UPGRADE,
) -> Path:
    """Overlay project topology and utilization in one compact geographic figure.

    The former side-by-side layout duplicated the same geographic extent and left
    excessive unused space. The network is now drawn once: utilization is the
    primary colored layer and added/uprated project lines are redrawn in the
    highlight color above it.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    extent = line_map_extent(lines_df)
    labels = _resolved_labels(lines_df, country_labels)
    fig, ax = plt.subplots(figsize=(13.0, 5.8))
    mode = _paint_basemap(ax, extent, basemap)
    _add_topology_lines(ax, lines_df, project_line_ids, highlight_color=highlight_color)
    _add_loading_lines(ax, lines_df)
    # Keep the project intervention legible after the utilization layer.
    _add_topology_lines(
        ax,
        lines_df,
        project_line_ids,
        draw_existing=False,
        highlight_color=highlight_color,
    )
    if mode == "plain":
        _draw_country_labels(ax, labels, on_satellite=False)
    reinforced = highlight_color if project_line_ids else None
    _finish_geo_ax(
        ax,
        on_satellite=mode == "satellite",
        legend_entries=_loading_legend(reinforced),
    )
    return _save_map(fig, path)


def plot_convergence(df: pd.DataFrame, figures_dir: Path) -> Path:
    fig, ax = plt.subplots(figsize=(8, 3))
    conv = df["convergence_status"].astype(bool).value_counts()
    ax.bar(["converged", "failed"], [int(conv.get(True, 0)), int(conv.get(False, 0))])
    ax.set_title("AC power-flow convergence across 24 cases")
    ax.set_ylabel("cases")
    return _save(fig, figures_dir / "convergence.png")


# WAPP member states on the West African mainland. Cape Verde is a WAPP member
# and is absent from this continental extract. Mauritania is a neighbour, not a member.
# Membership follows the WAPP interconnection (ECOWAS mainland), including Mali and Niger.
WAPP_ISO = {
    "BJ",
    "BF",
    "CI",
    "GM",
    "GH",
    "GN",
    "GW",
    "LR",
    "ML",
    "NE",
    "NG",
    "SN",
    "SL",
    "TG",
}
_ATLAS_OCEAN = "#d5e6f2"
_ATLAS_LAND = "#f6f3ec"
_ATLAS_NEIGHBOR = "#e4e0d6"
_ATLAS_BORDER = "#c3bfb6"
_ATLAS_OUTLINE = "#111111"
# Square Web Mercator window of the reference map: full Mali and Niger, the
# Atlantic, Algeria, and the Gulf of Guinea. Degree spans are nearly equal.
REFERENCE_EXTENT = (-18.8, 16.6, -3.75, 30.15)
_ADMIN_FEATURES: list[dict] | None = None
_WAPP_OUTLINE = None


def _admin_features() -> list[dict]:
    global _ADMIN_FEATURES
    if _ADMIN_FEATURES is None:
        if not _BORDER_GEOJSON.exists():
            _ADMIN_FEATURES = []
        else:
            data = json.loads(_BORDER_GEOJSON.read_text(encoding="utf-8"))
            _ADMIN_FEATURES = list(data.get("features") or [])
    return _ADMIN_FEATURES


def _wapp_outline():
    """Dissolved exterior of the mainland WAPP states, including Mali and Niger."""
    global _WAPP_OUTLINE
    if _WAPP_OUTLINE is not None:
        return _WAPP_OUTLINE
    geoms = []
    for feature in _admin_features():
        iso = str((feature.get("properties") or {}).get("iso_a2", ""))
        if iso in WAPP_ISO and feature.get("geometry"):
            geoms.append(shape(feature["geometry"]))
    _WAPP_OUTLINE = unary_union(geoms) if geoms else None
    return _WAPP_OUTLINE


def _ring_xy(ring) -> tuple[np.ndarray, np.ndarray]:
    coords = np.asarray(ring, dtype=float)
    return coords[:, 0], coords[:, 1]


def _paint_atlas(ax, extent: tuple[float, float, float, float], *, zoom: int = 6) -> None:
    """Esri World Topographic Map, then the dissolved WAPP outline."""
    ax.set_xlim(extent[0], extent[1])
    ax.set_ylim(extent[2], extent[3])
    ax.set_facecolor(_ATLAS_OCEAN)
    ax.set_aspect("equal", adjustable="box")
    try:
        import contextily as cx

        cx.add_basemap(
            ax,
            crs=WGS84,
            source=cx.providers.Esri.WorldTopoMap,
            zoom=zoom,
            attribution=False,
            zorder=0,
        )
    except Exception as exc:
        logger.warning("Topographic basemap unavailable (%s); using a plain atlas.", exc)
        for feature in _admin_features():
            props = feature.get("properties") or {}
            iso = str(props.get("iso_a2", ""))
            geometry = feature.get("geometry") or {}
            fill = _ATLAS_LAND if iso in WAPP_ISO else _ATLAS_NEIGHBOR
            for ring in _exterior_rings(geometry):
                xs, ys = _ring_xy(ring)
                ax.fill(xs, ys, facecolor=fill, edgecolor=_ATLAS_BORDER, linewidth=0.35, zorder=1)
    outline = _wapp_outline()
    if outline is not None and not outline.is_empty:
        parts = [outline] if outline.geom_type == "Polygon" else list(outline.geoms)
        for part in parts:
            xs, ys = _ring_xy(part.exterior.coords)
            ax.plot(xs, ys, color=_ATLAS_OUTLINE, linewidth=2.15, solid_joinstyle="round", zorder=3, clip_on=True)
    ax.set_xlim(extent[0], extent[1])
    ax.set_ylim(extent[2], extent[3])
    ax.set_aspect("equal", adjustable="box")


def _add_country_names(ax, extent: tuple[float, float, float, float]) -> None:
    """Names sit inside the drawn window, not at the centroid of the full country."""
    window = box(extent[0], extent[2], extent[1], extent[3])
    for feature in _admin_features():
        props = feature.get("properties") or {}
        iso = str(props.get("iso_a2", ""))
        if iso not in WAPP_ISO or not feature.get("geometry"):
            continue
        visible = shape(feature["geometry"]).intersection(window)
        if visible.is_empty:
            continue
        point = visible.representative_point()
        ax.text(
            float(point.x),
            float(point.y),
            str(props.get("name", iso)),
            fontsize=7.5,
            ha="center",
            va="center",
            color="#5a564e",
            zorder=2,
            clip_on=True,
            path_effects=[pe.withStroke(linewidth=2.2, foreground="white")],
        )


def _add_scale_bar(ax, length_km: float = 1000.0) -> None:
    """Segmented bar: 0, 250, 500, 1,000 km, lower right over the gulf."""
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    span_x = x1 - x0
    span_y = y1 - y0
    lat = y0 + 0.055 * span_y
    km_per_deg = 111.32 * float(np.cos(np.deg2rad(lat)))
    dlon = length_km / km_per_deg if km_per_deg else 0.0
    x_right = x1 - 0.045 * span_x
    x_left = x_right - dlon
    height = 0.014 * span_y
    segments = 4
    for i in range(segments):
        xa = x_left + i * dlon / segments
        xb = xa + dlon / segments
        ax.fill(
            [xa, xb, xb, xa],
            [lat, lat, lat + height, lat + height],
            facecolor="#111111" if i % 2 == 0 else "white",
            edgecolor="#111111",
            linewidth=0.4,
            zorder=25,
            clip_on=False,
        )
    ax.figure.canvas.draw()
    x_pix, _ = ax.transData.transform((x_left, lat))
    x_end, _ = ax.transData.transform((x_right, lat))
    wide = abs(x_end - x_pix) >= 240
    marks = [(0.0, "0", "left"), (1.0, "1,000 km", "right")]
    if wide:
        marks = [(0.0, "0", "center"), (0.25, "250", "center"), (0.5, "500", "center"), (1.0, "1,000 km", "right")]
    for frac, label, align in marks:
        ax.text(
            x_left + frac * dlon,
            lat + height * 1.55,
            label,
            ha=align,
            va="bottom",
            fontsize=7.5,
            color="#111111",
            zorder=26,
            clip_on=False,
        )


def _frame_map(ax) -> None:
    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_color("#4a4a4a")
        spine.set_linewidth(0.6)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.tick_params(length=0)
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.set_title("")


def _add_reinforced_over_utilization(ax, lines_df: pd.DataFrame, project_line_ids) -> None:
    """Solid purple stroke for an added or reinforced circuit.

    Purple stays clear of the black WAPP outline. The rest of the network keeps
    the blue, amber, and red utilization colours.
    """
    segments, finite = _line_arrays(lines_df)
    if len(segments) == 0:
        return
    highlight = {str(x) for x in project_line_ids}
    if not highlight:
        return
    ids = lines_df["line_id"].astype(str).to_numpy()[finite]
    mask = np.array([line_id in highlight for line_id in ids])
    if not mask.any():
        return
    ax.add_collection(
        LineCollection(
            segments[mask],
            colors=COLOR_REINFORCED,
            linewidths=1.15,
            capstyle="round",
            joinstyle="round",
            zorder=6,
        )
    )


def publication_legend_entries(*, include_reinforced: bool) -> list[tuple[str, str]]:
    entries = [
        (COLOR_BELOW, "≤ 85% of rating"),
        (COLOR_CONGESTED, "85–100% of rating"),
        (COLOR_OVERLOAD, "> 100% of rating"),
    ]
    if include_reinforced:
        entries.append((COLOR_REINFORCED, "Reinforced circuit"))
    return entries


def plot_publication_map(
    lines_df: pd.DataFrame,
    project_line_ids,
    path: Path | None,
    *,
    extent: tuple[float, float, float, float],
    ax=None,
    show_legend: bool = True,
    show_scale: bool = True,
    show_north: bool = True,
    show_labels: bool = True,
    panel_title: str = "",
) -> Path | None:
    """Physical basemap. Thin utilization colours, purple for reinforced circuits."""
    own_figure = ax is None
    if own_figure:
        lon0, lon1, lat0, lat1 = extent
        height = 8.1
        width = height * (lon1 - lon0) / (lat1 - lat0)
        _fig, ax = plt.subplots(figsize=(width, height))
    _paint_atlas(ax, extent, zoom=6)
    _add_loading_lines(ax, lines_df, width_scale=0.42, exclude_ids=project_line_ids)
    _add_reinforced_over_utilization(ax, lines_df, project_line_ids)
    _frame_map(ax)
    if show_north:
        _add_compass(ax)
    if show_scale:
        _add_scale_bar(ax)
    if show_legend:
        _add_map_legend(ax, publication_legend_entries(include_reinforced=True))
    if panel_title:
        ax.set_title(panel_title, fontsize=11, loc="left", color="#222222", pad=4)
    if not own_figure:
        return path
    if path is None:
        raise ValueError("path is required when plot_publication_map creates the figure")
    return _save_publication(ax.figure, path)


def plot_publication_grid(
    panels: list[dict],
    path: Path,
    *,
    extent: tuple[float, float, float, float],
    ncols: int = 3,
) -> Path:
    """Three panels on the top row and two centered on the bottom row.

    One legend, one north arrow, and one scale bar.
    """
    del ncols
    if len(panels) != 5:
        raise ValueError(f"Figure 9 expects 5 panels, got {len(panels)}")
    lon0, lon1, lat0, lat1 = extent
    panel_h = 3.35
    panel_w = panel_h * (lon1 - lon0) / (lat1 - lat0)
    fig = plt.figure(figsize=(panel_w * 3, panel_h * 2 + 0.45))
    grid = fig.add_gridspec(2, 6, hspace=0.16, wspace=0.08)
    slots = (
        grid[0, 0:2],
        grid[0, 2:4],
        grid[0, 4:6],
        grid[1, 1:3],
        grid[1, 3:5],
    )
    axes = [fig.add_subplot(slot) for slot in slots]
    for ax, panel in zip(axes, panels):
        plot_publication_map(
            panel["lines"],
            panel["highlight"],
            None,
            extent=extent,
            ax=ax,
            show_legend=False,
            show_scale=False,
            show_north=False,
            show_labels=False,
            panel_title=panel["title"],
        )
    _add_compass(axes[2])
    handles = [
        Line2D([0], [0], color=color, lw=1.6, solid_capstyle="round", label=label)
        for color, label in publication_legend_entries(include_reinforced=True)
    ]
    fig.legend(
        handles=handles,
        loc="lower center",
        ncol=4,
        frameon=False,
        fontsize=10,
        bbox_to_anchor=(0.5, 0.005),
    )
    fig.subplots_adjust(left=0.015, right=0.985, top=0.97, bottom=0.07)
    _add_scale_bar(axes[4])
    return _save_publication(fig, path)


def _save_publication(fig, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    png = path if path.suffix.lower() == ".png" else path.with_suffix(".png")
    fig.savefig(png, dpi=300, facecolor="white", bbox_inches="tight", pad_inches=0.12)
    fig.savefig(png.with_suffix(".pdf"), facecolor="white", bbox_inches="tight", pad_inches=0.12)
    fig.savefig(png.with_suffix(".svg"), facecolor="white", bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)
    return png


def make_all_figures(df: pd.DataFrame, figures_dir: Path) -> list[Path]:
    paths = []
    try:
        paths.append(plot_loading_heatmap(df, figures_dir))
        paths.append(plot_congestion_bars(df, figures_dir))
        paths.append(plot_convergence(df, figures_dir))
    except Exception:
        raise
    return paths
