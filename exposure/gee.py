"""Earth Engine side: build annual PM2.5 and population images.

PM2.5 method (AOD-ratio downscaling)
------------------------------------
CAMS gives modelled surface PM2.5 everywhere, but on a ~40 km grid that is
coarser than a city. MODIS MAIAC gives satellite aerosol optical depth (AOD)
at 1 km, but AOD is a column measurement, not a surface concentration.

For each month we combine them:

    PM2.5_1km = PM2.5_CAMS * clamp(AOD_MAIAC / AOD_CAMS, RATIO_MIN, RATIO_MAX)

The CAMS fields are bilinearly resampled to the 1 km grid first. The ratio
puts the 1 km spatial pattern of observed aerosol onto the model's surface
concentration. Where clouds leave no usable MAIAC retrieval for the month,
the pixel falls back to the CAMS value. The annual mean is the mean of the
12 monthly estimates, and `maiac_cover` records the share of months that
were downscaled rather than filled from CAMS.
"""

import ee

from . import config


class EarthEngineSetupError(RuntimeError):
    pass


def initialize(project, service_account=None, key_file=None):
    """Connect to Earth Engine, with a clear message if sign-in is missing.

    Two ways to sign in, the same as a Flask backend would:
    - service account: EE_SERVICE_ACCOUNT + EE_KEY_FILE (path to its JSON key)
    - your own Google account: run `earthengine authenticate` once
    """
    if not project:
        raise EarthEngineSetupError(
            'No Google Cloud project given. Set EE_PROJECT in .env or pass '
            '--project YOUR-PROJECT-ID. See README, "Set up Earth Engine".'
        )
    try:
        if service_account and key_file:
            credentials = ee.ServiceAccountCredentials(service_account, key_file)
            ee.Initialize(credentials, project=project)
        else:
            ee.Initialize(project=project)
    except Exception as exc:  # the ee client raises several exception types here
        how = (
            f'service account {service_account}'
            if service_account and key_file
            else 'your own Google sign-in'
        )
        raise EarthEngineSetupError(
            f'Could not connect to Earth Engine with project "{project}" using {how}: {exc}\n'
            'Check that the project ID is right and registered for Earth Engine. '
            'With a service account, check EE_KEY_FILE points at its JSON key and the '
            'account has the Earth Engine role on the project. Without one, run:\n'
            '    earthengine authenticate'
        ) from exc


def _bbox(bounds):
    west, south, east, north = bounds
    return ee.Geometry.Rectangle([west, south, east, north], proj='EPSG:4326', geodesic=False)


def _mask_maiac(img):
    """Keep clear-sky, best-quality MAIAC AOD retrievals."""
    qa = img.select(config.MAIAC_QA)
    clear = qa.bitwiseAnd(0b111).eq(1)  # bits 0-2: cloud mask, 1 = clear
    best = qa.rightShift(8).bitwiseAnd(0b1111).eq(0)  # bits 8-11: AOD QA, 0 = best
    return img.updateMask(clear.And(best))


def _monthly_pm25(year, month, region):
    start = ee.Date.fromYMD(year, month, 1)
    end = start.advance(1, 'month')

    cams = (
        ee.ImageCollection(config.CAMS)
        .filterDate(start, end)
        .filterBounds(region)
        .select([config.CAMS_PM25, config.CAMS_AOD])
        .map(lambda i: i.resample('bilinear'))
        .mean()
    )
    pm_cams = cams.select(config.CAMS_PM25).multiply(1e9)  # kg m-3 -> ug m-3
    aod_cams = cams.select(config.CAMS_AOD)

    aod_maiac = (
        ee.ImageCollection(config.MAIAC)
        .filterDate(start, end)
        .filterBounds(region)
        .map(_mask_maiac)
        .select(config.MAIAC_AOD)
        .mean()
        .multiply(0.001)
    )

    ratio = aod_maiac.divide(aod_cams).clamp(config.RATIO_MIN, config.RATIO_MAX)
    downscaled = pm_cams.multiply(ratio)
    has_aod = downscaled.mask().gt(0).unmask(0)

    return (
        downscaled.unmask(pm_cams)
        .rename('pm25')
        .addBands(pm_cams.rename('pm25_cams'))
        .addBands(has_aod.rename('maiac_cover'))
        .toFloat()
    )


def annual_pm25(year, bounds):
    """Annual mean PM2.5 (ug/m3), the CAMS-only value, and MAIAC month coverage."""
    region = _bbox(bounds)
    months = [_monthly_pm25(year, m, region) for m in range(1, 13)]
    return ee.ImageCollection(months).mean().clip(region)


def population_year(year):
    first, last = config.WORLDPOP_YEARS
    return min(max(year, first), last)


def population(bounds, res_deg, year):
    """WorldPop people per output cell, aggregated from 100 m to the output grid.

    An unweighted sum counts a 100 m pixel in every output cell it touches,
    which inflates totals (~17% at 1 km) when the grids don't line up. Instead
    take the area-weighted mean and multiply by the number of 100 m pixels per
    cell; totals then match the native sum exactly.
    """
    west, _, _, north = bounds
    pop = (
        ee.ImageCollection(config.WORLDPOP)
        .filter(ee.Filter.eq('country', 'KEN'))
        .filter(ee.Filter.eq('year', population_year(year)))
        .first()
        .select('population')
        .unmask(0)  # outside Kenya = no people, so means near borders aren't inflated
    )
    pixels_per_cell = (res_deg / config.WORLDPOP_RES_DEG) ** 2
    return (
        pop.reduceResolution(reducer=ee.Reducer.mean(), maxPixels=4096)
        .reproject(crs='EPSG:4326', crsTransform=[res_deg, 0, west, 0, -res_deg, north])
        .multiply(pixels_per_cell)
        .rename('population')
        .toFloat()
    )


def study_image(year, bounds, res_deg):
    """All bands needed for one study area, on one grid."""
    return annual_pm25(year, bounds).addBands(population(bounds, res_deg, year))
