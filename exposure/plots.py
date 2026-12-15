"""Static maps and charts (matplotlib), styled to read well on a dark page."""

import json
from functools import lru_cache
from pathlib import Path

import matplotlib

matplotlib.use('Agg')  # render to files; no window needed

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import Normalize  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from . import config, metrics  # noqa: E402

COUNTIES = Path(__file__).resolve().parent.parent / 'data' / 'kenya_counties.geojson'

BG = '#0b0f12'
PANEL = '#121a1f'
INK = '#e8eef0'
MUTED = '#8a9aa3'
LINE = '#ffffff'

# One continuous scale for every map, so a colour means the same level in
# every city. 5 is the WHO guideline; Kenyan annual means mostly sit in 8-25.
VMIN, VMAX = 5, 25
TICKS = [5, 10, 15, 20, 25]
CMAP = plt.get_cmap('magma')
NORM = Normalize(VMIN, VMAX, clip=True)
# Bar colours for the WHO bands: the scale's colour at each band's middle.
BAND_COLOURS = [CMAP(NORM(v)) for v in (2.5, 7.5, 12.5, 20, 30, 40)]


def _style():
    plt.rcParams.update({
        'figure.facecolor': BG, 'axes.facecolor': PANEL, 'savefig.facecolor': BG,
        'text.color': INK, 'axes.labelcolor': MUTED, 'axes.edgecolor': '#24323a',
        'xtick.color': MUTED, 'ytick.color': MUTED, 'font.size': 9,
        'font.family': 'DejaVu Sans',
    })


@lru_cache(maxsize=1)
def _county_rings():
    with open(COUNTIES, encoding='utf-8') as f:
        gj = json.load(f)
    rings = []
    for feat in gj['features']:
        geom = feat['geometry']
        polys = [geom['coordinates']] if geom['type'] == 'Polygon' else geom['coordinates']
        for poly in polys:
            for ring in poly:
                rings.append(np.asarray(ring))
    return rings


def _draw_counties(ax, bounds, lw=0.4, alpha=0.35):
    west, south, east, north = bounds
    for ring in _county_rings():
        xs, ys = ring[:, 0], ring[:, 1]
        if xs.max() < west or xs.min() > east or ys.max() < south or ys.min() > north:
            continue
        ax.plot(xs, ys, color=LINE, lw=lw, alpha=alpha)
    ax.set_xlim(west, east)
    ax.set_ylim(south, north)


def _raster(ax, arr, bounds):
    west, south, east, north = bounds
    return ax.imshow(
        arr, extent=(west, east, south, north),
        cmap=CMAP, norm=NORM, interpolation='nearest', origin='upper',
    )


def _clean(ax):
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_aspect('equal')
    for s in ax.spines.values():
        s.set_visible(False)


def _colorbar(fig, im, cax):
    cb = fig.colorbar(im, cax=cax, ticks=TICKS)
    labels = [str(v) for v in TICKS]
    labels[0], labels[-1] = f'≤{TICKS[0]} WHO', f'{TICKS[-1]}+'
    cb.set_ticklabels(labels)
    cb.set_label('Annual mean PM2.5 (µg/m³)', color=MUTED)
    cb.outline.set_visible(False)
    return cb


def city_figure(city, bands, year, out_file):
    """PM2.5 map of one city beside the share of residents in each WHO band."""
    _style()
    fig = plt.figure(figsize=(9, 4.6), dpi=200)
    ax = fig.add_axes([0.02, 0.06, 0.52, 0.80])
    cax = fig.add_axes([0.555, 0.12, 0.012, 0.68])
    bx = fig.add_axes([0.77, 0.12, 0.20, 0.56])

    im = _raster(ax, bands['pm25'], city.bounds)
    _draw_counties(ax, city.bounds, lw=0.7, alpha=0.5)
    ax.plot(city.lon, city.lat, marker='o', ms=4, mfc=INK, mec=BG, mew=0.8)
    _clean(ax)
    _colorbar(fig, im, cax)

    rows = metrics.band_breakdown(bands['pm25'], bands['population'])
    labels = [r[0] for r in rows]
    shares = [r[2] * 100 for r in rows]
    y = np.arange(len(rows))[::-1]
    bx.barh(y, shares, color=BAND_COLOURS, height=0.7)
    bx.set_yticks(y, labels, fontsize=7.5)
    bx.set_xlim(0, 100)
    bx.set_xlabel('Share of residents (%)')
    for yi, s in zip(y, shares):
        if s >= 0.5:
            bx.text(s + 1.5, yi, f'{s:.0f}%', va='center', fontsize=7.5, color=INK)
    bx.set_facecolor(BG)
    for side in ('top', 'right'):
        bx.spines[side].set_visible(False)

    row = metrics.summarise(city.name, bands)
    fig.text(0.02, 0.93, f'{city.name}: annual mean PM2.5, {year}', fontsize=13, weight='bold')
    fig.text(
        0.66, 0.80,
        f'Population-weighted mean  {row["pm25_pop_weighted"]} µg/m³\n'
        f'{row["times_who_guideline"]}× the WHO guideline of {config.WHO_GUIDELINE} µg/m³\n'
        f'{row["population"]:,} residents in the study area',
        fontsize=8, color=MUTED, linespacing=1.6, va='top',
    )
    fig.text(0.02, 0.015, _credit(), fontsize=6, color=MUTED)
    _save(fig, out_file)


def national_figure(bands, year, out_file):
    """Whole-country PM2.5 with the five city study boxes."""
    _style()
    fig = plt.figure(figsize=(6.4, 7.2), dpi=200)
    ax = fig.add_axes([0.03, 0.05, 0.80, 0.85])
    cax = fig.add_axes([0.85, 0.15, 0.025, 0.6])
    im = _raster(ax, bands['pm25'], config.KENYA_BOUNDS)
    _draw_counties(ax, config.KENYA_BOUNDS)
    _city_boxes(ax)
    _clean(ax)
    _colorbar(fig, im, cax)
    fig.text(0.03, 0.94, f'Kenya: annual mean PM2.5, {year}', fontsize=13, weight='bold')
    fig.text(0.03, 0.015, _credit(), fontsize=5.5, color=MUTED)
    _save(fig, out_file)


def overview_figure(national, cities, year, out_file):
    """One 16:9 panel: national map, the five cities, and their exposure."""
    _style()
    fig = plt.figure(figsize=(12.8, 7.2), dpi=150)
    fig.text(0.02, 0.945, f'PM2.5 exposure in five major Kenyan cities, {year}',
             fontsize=17, weight='bold')
    fig.text(0.02, 0.905, 'Annual mean surface PM2.5, CAMS model downscaled to 1 km '
             'with MODIS MAIAC aerosol optical depth, weighted by WorldPop population',
             fontsize=9, color=MUTED)

    ax = fig.add_axes([0.01, 0.06, 0.33, 0.82])
    im = _raster(ax, national['pm25'], config.KENYA_BOUNDS)
    _draw_counties(ax, config.KENYA_BOUNDS, lw=0.3)
    _city_boxes(ax, labels=True)
    _clean(ax)

    cax = fig.add_axes([0.345, 0.14, 0.008, 0.62])
    cb = _colorbar(fig, im, cax)
    cb.ax.yaxis.set_label_position('left')  # keep the label clear of the city maps

    # Five city maps in a 3 x 2 grid; the sixth cell holds the comparison chart.
    left, top, w, h, gx, gy = 0.415, 0.86, 0.18, 0.37, 0.012, 0.05
    for i, (city, bands) in enumerate(cities):
        r, c = divmod(i, 3)
        a = fig.add_axes([left + c * (w + gx), top - (r + 1) * h - r * gy, w, h])
        _raster(a, bands['pm25'], city.bounds)
        _draw_counties(a, city.bounds, lw=0.5, alpha=0.45)
        _clean(a)
        pw = metrics.population_weighted_mean(bands['pm25'], bands['population'])
        a.set_title(f'{city.name}  ·  {pw:.1f} µg/m³', fontsize=9.5, color=INK, loc='left', pad=4)

    bx = fig.add_axes([left + 2 * (w + gx) + 0.035, top - 2 * h - gy + 0.05, w - 0.045, h - 0.10])
    names = [c.name for c, _ in cities]
    vals = [metrics.population_weighted_mean(b['pm25'], b['population']) for _, b in cities]
    order = np.argsort(vals)
    bx.barh([names[i] for i in order], [vals[i] for i in order],
            color=[CMAP(NORM(vals[i])) for i in order], height=0.65)
    bx.axvline(config.WHO_GUIDELINE, color=INK, lw=1, ls='--')
    bx.text(config.WHO_GUIDELINE, len(names) - 0.35, ' WHO guideline', fontsize=7, color=INK)
    bx.set_xlabel('Population-weighted PM2.5 (µg/m³)', fontsize=8)
    bx.tick_params(labelsize=8)
    bx.set_facecolor(BG)
    for side in ('top', 'right'):
        bx.spines[side].set_visible(False)

    fig.text(0.415, 0.02, _credit(), fontsize=6.5, color=MUTED)
    _save(fig, out_file)


def _city_boxes(ax, labels=True):
    for city in config.CITIES:
        w, s, e, n = city.bounds
        ax.add_patch(Rectangle((w, s), e - w, n - s, fill=False, ec=INK, lw=0.9))
        if labels:
            ax.text(e + 0.12, n, city.name, fontsize=7.5, color=INK, va='top',
                    bbox=dict(boxstyle='round,pad=0.2', fc=BG, ec='none', alpha=0.7))


def _credit():
    return ('Data: ECMWF CAMS, NASA MODIS MCD19A2 (MAIAC), WorldPop, geoBoundaries. '
            'Processed in Google Earth Engine.')


def _save(fig, out_file):
    out_file = Path(out_file)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_file)
    plt.close(fig)
