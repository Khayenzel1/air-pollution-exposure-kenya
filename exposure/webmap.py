"""Interactive HTML map (Leaflet via folium). The file works offline once saved:
rasters and boundaries are embedded, only the basemap tiles load from the web."""

import json
from pathlib import Path

import folium
import numpy as np
from branca.colormap import StepColormap

from . import config, metrics, plots


def _rgba(arr):
    """Colour a PM2.5 grid with the same classes as the static maps."""
    clipped = np.clip(arr, plots.LEVELS[0], plots.LEVELS[-1] - 1e-6)
    rgba = plots.CMAP(plots.NORM(clipped))
    rgba[..., 3] = np.where(np.isfinite(arr), 0.75, 0.0)
    return (rgba * 255).astype('uint8')


def build(national, cities, year, out_file):
    m = folium.Map(location=[0.2, 37.9], zoom_start=6, tiles='OpenStreetMap',
                   control_scale=True)
    folium.TileLayer('Esri.WorldImagery', name='Satellite (Esri)').add_to(m)

    w, s, e, n = config.KENYA_BOUNDS
    folium.raster_layers.ImageOverlay(
        _rgba(national['pm25']), bounds=[[s, w], [n, e]], mercator_project=True,
        name=f'Kenya PM2.5 {year} (coarse)', show=False,
    ).add_to(m)

    for city, bands in cities:
        w, s, e, n = city.bounds
        folium.raster_layers.ImageOverlay(
            _rgba(bands['pm25']), bounds=[[s, w], [n, e]], mercator_project=True,
            name=f'{city.name} PM2.5 (1 km)',
        ).add_to(m)
        row = metrics.summarise(city.name, bands)
        popup = (
            f'<b>{city.name}</b><br>'
            f'Population-weighted PM2.5: <b>{row["pm25_pop_weighted"]} µg/m³</b><br>'
            f'{row["times_who_guideline"]}× WHO guideline<br>'
            f'Residents in study area: {row["population"]:,}<br>'
            f'Above WHO guideline: {row["share_above_who_guideline"] * 100:.0f}%<br>'
            f'Above 15 µg/m³: {row["people_above_15"]:,}'
        )
        folium.CircleMarker([city.lat, city.lon], radius=6, color='#ffffff', weight=1.5,
                            fill=True, fill_opacity=0.9, popup=folium.Popup(popup, max_width=260),
                            tooltip=city.name).add_to(m)

    with open(plots.COUNTIES, encoding='utf-8') as f:
        counties = json.load(f)
    folium.GeoJson(
        counties, name='County boundaries',
        style_function=lambda _: {'color': '#ffffff', 'weight': 0.6, 'opacity': 0.4, 'fill': False},
        tooltip=folium.GeoJsonTooltip(fields=['shapeName'], aliases=['County']),
    ).add_to(m)

    legend = StepColormap(
        [plots.CMAP(i) for i in range(plots.CMAP.N)], index=plots.LEVELS,
        vmin=plots.LEVELS[0], vmax=plots.LEVELS[-1],
        caption=f'Annual mean PM2.5 (µg/m³), {year}. WHO guideline: {config.WHO_GUIDELINE}',
    )
    legend.add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)

    out_file = Path(out_file)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    m.save(str(out_file))
