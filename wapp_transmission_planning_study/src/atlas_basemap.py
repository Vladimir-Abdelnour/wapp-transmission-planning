"""Light atlas basemap for the WAPP transmission maps.

Land is off-white with a faint Natural Earth relief and vegetation tint.
Oceans stay light blue. The WAPP member states are dissolved to one study
region and drawn with a black outer perimeter. Neighboring states remain
visible, in a quieter tone, without roads, districts, or minor towns.
"""

from __future__ import annotations

import logging
from pathlib import Path

import geopandas as gpd
import numpy as np
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MplPath
from shapely.geometry import MultiPolygon, Polygon, box

logger = logging.getLogger(__name__)

_BASEMAP_DIR = Path(__file__).resolve().parents[1] / "data" / "basemap"
_COUNTRIES_SHP = _BASEMAP_DIR / "ne_50m_admin_0_countries.shp"
_RELIEF_NPZ = _BASEMAP_DIR / "west_africa_ne1.npz"

# ECOWAS members on the interconnected mainland. Cabo Verde is outside the map.
WAPP_ISO = frozenset(
    {"SN", "GM", "GW", "GN", "SL", "LR", "ML", "CI", "BF", "GH", "TG", "BJ", "NE", "NG"}
)

OCEAN = "#d5e6f2"
WAPP_WASH = (1.0, 0.995, 0.985, 0.22)
OUTSIDE_WASH = (0.90, 0.89, 0.86, 0.55)
BORDER = "#c8c8c8"
OUTLINE = "#161616"
LABEL = "#4e4e4e"
LABEL_OUTSIDE = "#8d8d8d"
CITY = "#3a3a3a"

# Interior anchors, clear of the dense coastal grid where a centroid would sit on a line.
WAPP_LABELS: dict[str, tuple[str, float, float]] = {
    "SN": ("Senegal", -14.45, 15.05),
    "GM": ("Gambia", -15.35, 13.50),
    "GW": ("Guinea-Bissau", -15.05, 12.10),
    "GN": ("Guinea", -11.15, 10.85),
    "SL": ("Sierra Leone", -11.70, 8.55),
    "LR": ("Liberia", -9.35, 6.55),
    "ML": ("Mali", -3.4, 15.7),
    "CI": ("Côte d'Ivoire", -5.85, 7.85),
    "BF": ("Burkina Faso", -1.55, 13.15),
    "GH": ("Ghana", -1.25, 7.85),
    "TG": ("Togo", 1.05, 8.35),
    "BJ": ("Benin", 2.35, 9.85),
    "NE": ("Niger", 8.6, 16.55),
    "NG": ("Nigeria", 6.3, 11.35),
}

# (name, lon, lat, label dx in degrees, label dy in degrees)
CITIES: tuple[tuple[str, float, float, float, float], ...] = (
    ("Dakar", -17.44, 14.69, 0.35, 0.18),
    ("Bamako", -8.00, 12.64, 0.22, 0.22),
    ("Conakry", -13.71, 9.51, -0.15, -0.32),
    ("Abidjan", -4.01, 5.32, 0.22, 0.28),
    ("Accra", -0.19, 5.56, 0.22, 0.22),
    ("Lagos", 3.39, 6.45, 0.28, 0.18),
    ("Abuja", 7.49, 9.06, 0.22, 0.22),
    ("Niamey", 2.11, 13.51, 0.22, 0.20),
    ("Ouagadougou", -1.52, 12.37, 0.25, -0.32),
)

_COUNTRIES: gpd.GeoDataFrame | None = None
_RELIEF: tuple[np.ndarray, float, float, float, float] | None = None


def _countries() -> gpd.GeoDataFrame:
    global _COUNTRIES
    if _COUNTRIES is None:
        frame = gpd.read_file(_COUNTRIES_SHP)
        frame = frame.loc[frame["ISO_A2"].isin(WAPP_ISO | {"MR", "DZ", "LY", "TD", "CM", "CF", "EH", "MA"})]
        _COUNTRIES = frame
    return _COUNTRIES


def _relief() -> tuple[np.ndarray, float, float, float, float]:
    """Lightened Natural Earth tint: off-white land, pale ocean, faint shading."""
    global _RELIEF
    if _RELIEF is not None:
        return _RELIEF
    packed = np.load(_RELIEF_NPZ)
    rgb = packed["rgb"].astype(np.float32) / 255.0
    paper = np.array([0.972, 0.961, 0.940], dtype=np.float32)
    tinted = np.clip(0.74 * paper + 0.26 * rgb, 0.0, 1.0)
    _RELIEF = (
        tinted,
        float(packed["west"]),
        float(packed["east"]),
        float(packed["south"]),
        float(packed["north"]),
    )
    return _RELIEF


def _frame_extent(extent: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    west, east, south, north = extent
    return (west - 1.15, east + 1.15, south - 0.72, north + 1.35)


def _polygon_patch(geom, **kwargs) -> PathPatch:
    vertices: list[tuple[float, float]] = []
    codes: list[int] = []

    def _add_ring(coords) -> None:
        pts = [(float(x), float(y)) for x, y in coords]
        if len(pts) < 3:
            return
        codes.append(MplPath.MOVETO)
        vertices.append(pts[0])
        for pt in pts[1:]:
            codes.append(MplPath.LINETO)
            vertices.append(pt)
        codes.append(MplPath.CLOSEPOLY)
        vertices.append(pts[0])

    parts = geom.geoms if isinstance(geom, MultiPolygon) else [geom]
    for part in parts:
        if not isinstance(part, Polygon) or part.is_empty:
            continue
        _add_ring(part.exterior.coords)
        for hole in part.interiors:
            _add_ring(hole.coords)
    return PathPatch(MplPath(vertices, codes), **kwargs)


def _draw_rings(ax, geom, *, color: str, linewidth: float, zorder: int) -> None:
    parts = geom.geoms if isinstance(geom, MultiPolygon) else [geom]
    for part in parts:
        if not isinstance(part, Polygon) or part.is_empty:
            continue
        xs, ys = part.exterior.xy
        ax.plot(xs, ys, color=color, linewidth=linewidth, solid_join="round", zorder=zorder, antialiased=True)


def _label(ax, text: str, lon: float, lat: float, *, color: str, size: float, zorder: int = 5) -> None:
    ax.text(
        lon,
        lat,
        text,
        fontsize=size,
        color=color,
        ha="center",
        va="center",
        zorder=zorder,
        fontstyle="normal",
    )


def paint_atlas(ax, extent: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    """Paint the atlas and return the expanded map extent."""
    west, east, south, north = _frame_extent(extent)
    ax.set_facecolor(OCEAN)
    ax.set_xlim(west, east)
    ax.set_ylim(south, north)

    image, r_west, r_east, r_south, r_north = _relief()
    ax.imshow(
        image,
        extent=(r_west, r_east, r_south, r_north),
        origin="upper",
        interpolation="bilinear",
        zorder=0,
        aspect="auto",
    )

    countries = _countries()
    window = box(west - 0.4, south - 0.4, east + 0.4, north + 0.4)
    view = countries.loc[countries.intersects(window)]
    wapp = view.loc[view["ISO_A2"].isin(WAPP_ISO)]
    outside = view.loc[~view["ISO_A2"].isin(WAPP_ISO)]

    if not outside.empty:
        outside_union = outside.geometry.union_all()
        ax.add_patch(
            _polygon_patch(outside_union, facecolor=OUTSIDE_WASH, edgecolor="none", zorder=1)
        )
    if not wapp.empty:
        wapp_union = wapp.geometry.union_all()
        ax.add_patch(_polygon_patch(wapp_union, facecolor=WAPP_WASH, edgecolor="none", zorder=1))
        for geom in wapp.geometry:
            _draw_rings(ax, geom, color=BORDER, linewidth=0.45, zorder=2)
        _draw_rings(ax, wapp_union, color=OUTLINE, linewidth=1.35, zorder=3)
        for iso, (name, lon, lat) in WAPP_LABELS.items():
            if west < lon < east and south < lat < north:
                size = 6.2 if iso in {"GM", "GW", "TG", "BJ", "SL", "LR"} else 8.0
                _label(ax, name, lon, lat, color=LABEL, size=size)

    for row in outside.itertuples(index=False):
        geom = row.geometry.intersection(box(west + 0.3, south + 0.3, east - 0.3, north - 0.3))
        if geom.is_empty or geom.area < 0.35:
            continue
        point = geom.representative_point()
        _label(ax, str(row.NAME), float(point.x), float(point.y), color=LABEL_OUTSIDE, size=7.0)

    for name, lon, lat, dx, dy in CITIES:
        if not (west < lon < east and south < lat < north):
            continue
        ax.plot(lon, lat, marker="o", markersize=2.4, color=CITY, markeredgecolor="white", markeredgewidth=0.4, zorder=5)
        ax.text(
            lon + dx,
            lat + dy,
            name,
            fontsize=6.4,
            color=CITY,
            ha="center",
            va="center",
            zorder=5,
        )

    ax.set_xlim(west, east)
    ax.set_ylim(south, north)
    return (west, east, south, north)
