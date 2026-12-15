# Air Pollution Exposure Mapping, Kenya

How much fine particulate matter (PM2.5) do people in five major Kenyan
cities breathe, and how many of them live above the WHO guideline?

This pipeline estimates annual mean surface PM2.5 at about 1 km for Nairobi,
Mombasa, Kisumu, Nakuru and Eldoret, plus a national overview. It weights the
estimate by where people live, using Google Earth Engine and Python.

![PM2.5 exposure overview, 2023](outputs/overview_2023.png)

## Results, 2023

| City | Residents in study area | Population-weighted PM2.5 (µg/m³) | × WHO guideline | CAMS alone (40 km) |
| --- | ---: | ---: | ---: | ---: |
| Kisumu | 1.87 M | 16.8 | 3.4 | 21.6 |
| Nairobi | 9.48 M | 15.0 | 3.0 | 11.4 |
| Mombasa | 2.21 M | 13.2 | 2.6 | 9.5 |
| Nakuru | 1.43 M | 13.2 | 2.6 | 10.1 |
| Eldoret | 1.39 M | 12.1 | 2.4 | 12.2 |
| Kenya (national, 2.5 km) | 54.79 M | 12.5 | 2.5 | 11.5 |

Every resident of all five study areas lives above the WHO guideline of
5 µg/m³. Downscaling matters: against the coarse model alone it raises
Nairobi's estimate by about a third, and lowers Kisumu's. Full figures are in
`outputs/exposure_summary_2023.csv`.

## What it produces

All outputs are written to `outputs/`, with the year in each file name:

| File | What it is |
| --- | --- |
| `overview_YEAR.png` | One 16:9 panel: the national map, the five city maps and a comparison chart |
| `maps/<city>_pm25_YEAR.png` | Each city's PM2.5 map, beside the share of residents in each WHO band |
| `maps/kenya_pm25_YEAR.png` | National PM2.5 map with the city study areas |
| `exposure_map_YEAR.html` | Interactive web map: city layers, county boundaries and popups with each city's statistics |
| `exposure_summary_YEAR.csv` | One row per area: population, population-weighted PM2.5, multiple of the WHO guideline, people above thresholds, satellite coverage |
| `who_band_breakdown_YEAR.json` | Residents in each WHO band, per city |

## Method

**1. Surface PM2.5 at 1 km (AOD-ratio downscaling).**
The [CAMS](https://ads.atmosphere.copernicus.eu/) global model gives surface
PM2.5 everywhere, but on a ~40 km grid. [MODIS MAIAC](https://lpdaac.usgs.gov/products/mcd19a2v061/)
gives satellite aerosol optical depth (AOD) at 1 km, but AOD measures the whole
air column, not the air at ground level. For each month:

```
PM2.5_1km = PM2.5_CAMS × clamp(AOD_MAIAC / AOD_CAMS, 0.25, 4)
```

CAMS fields are bilinearly resampled to 1 km first. Only clear-sky,
best-quality MAIAC retrievals are used (QA bits). Where clouds leave no
retrieval for a month, the pixel falls back to the CAMS value. The annual
mean is the mean of the 12 monthly estimates.

**2. Population.** [WorldPop](https://www.worldpop.org/) 100 m counts
(release R2025A) for the same year as the PM2.5, summed onto the same 1 km
grid.

**3. Exposure.** The population-weighted mean is the PM2.5 level experienced
by the average resident: Σ(PM2.5 × people) / Σ people. Residents are also
counted in the [WHO 2021 guideline](https://www.who.int/publications/i/item/9789240034228)
bands: the guideline of 5 µg/m³ and interim targets IT-4 (10), IT-3 (15),
IT-2 (25) and IT-1 (35).

**Study areas.** A square box centred on each city's CBD, about 66 km across
for Nairobi and 55 km for the others (set in `exposure/config.py`).

### Limitations

- This is a satellite and model estimate, not a measurement. Kenya has few
  reference-grade ground monitors to calibrate against. Treat absolute values
  with caution, and patterns and comparisons with more confidence.
- The AOD-to-PM2.5 relationship depends on humidity, aerosol type and
  boundary-layer height. The ratio method assumes CAMS gets that relationship
  right at 40 km and that it holds within each 40 km cell.
- Cloudy months (common in the long rains) fall back to the 40 km CAMS value.
  `maiac_month_coverage` in the summary shows how much of each area was
  downscaled.
- MAIAC retrievals over open water are less reliable, so large lakes can
  look anomalous (Lake Victoria bright beside Kisumu, Lake Nakuru dark).
  Nobody lives on them, so population-weighted figures are barely affected.
- At 1 km, street-level hotspots (busy roads, open burning) are averaged out.
- Residents are counted where they live, not where they spend the day.

## Set up

You need Python 3.10+ and a Google Cloud project registered for Earth Engine.

```powershell
cd C:\Lets_code\air-pollution-exposure-kenya
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # then edit .env
```

### Set up Earth Engine

Put your project ID in `.env` as `EE_PROJECT`. This is the **ID**, which can
differ from the display name shown in the Code Editor; find it in the Google
Cloud console's project picker. Then sign in one of two ways:

- **Service account** (the same way a Flask backend connects): set
  `EE_SERVICE_ACCOUNT` and `EE_KEY_FILE` (the path to its JSON key) in `.env`.
  The account needs the *Earth Engine Resource Viewer* (or higher) role on the
  project. Keep the key file outside this folder, or at least out of git.
- **Your own Google account:** leave those two lines commented and run
  `earthengine authenticate` once.

## Run

```powershell
python run.py                          # year 2023, all five cities + national
python run.py --year 2022
python run.py --cities nairobi kisumu --skip-national
python run.py --refresh                # recompute instead of reading the cache
```

The first run takes a few minutes per area while Earth Engine builds 12
monthly composites. Results are cached in `outputs/cache/`, so re-running to
restyle maps is instant.

Tests (offline, no Earth Engine needed):

```powershell
python -m unittest -v
```

## Project layout

```
run.py                 command-line entry point
exposure/
  config.py            cities, grids, dataset IDs, WHO thresholds
  gee.py               Earth Engine: monthly downscaled PM2.5, population
  sample.py            pulls images down as NumPy grids, with a cache
  metrics.py           population-weighted means and WHO bands (pure NumPy)
  plots.py             static maps and charts
  webmap.py            interactive HTML map
data/
  kenya_counties.geojson
tests/
  test_metrics.py
```

## Data and credits

- **CAMS global near-real-time** (ECMWF, Copernicus Atmosphere Monitoring
  Service), Earth Engine `ECMWF/CAMS/NRT`
- **MODIS MCD19A2 v061 MAIAC AOD** (NASA LP DAAC), `MODIS/061/MCD19A2_GRANULES`
- **WorldPop** global 100 m population, `WorldPop/GP/100m/R2025A/v1/pop` (CC BY 4.0)
- **County boundaries:** [geoBoundaries](https://www.geoboundaries.org/) Kenya
  ADM1 (CC BY 4.0)
