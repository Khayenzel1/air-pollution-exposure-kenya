"""Study settings: cities, grids, datasets and air-quality thresholds."""

from dataclasses import dataclass


@dataclass(frozen=True)
class City:
    key: str
    name: str
    lat: float
    lon: float
    half_width_deg: float  # half the side of the square study box, in degrees

    @property
    def bounds(self):
        """(west, south, east, north) in degrees."""
        h = self.half_width_deg
        return (self.lon - h, self.lat - h, self.lon + h, self.lat + h)


# Study boxes centred on each city's CBD. ~0.25 deg is about 28 km each way,
# enough to take in the built-up area and its immediate surroundings.
CITIES = [
    City('nairobi', 'Nairobi', -1.2864, 36.8172, 0.30),
    City('mombasa', 'Mombasa', -4.0435, 39.6682, 0.25),
    City('kisumu', 'Kisumu', -0.0917, 34.7680, 0.25),
    City('nakuru', 'Nakuru', -0.3031, 36.0800, 0.25),
    City('eldoret', 'Eldoret', 0.5143, 35.2698, 0.25),
]

# Whole-country box for the national overview map.
KENYA_BOUNDS = (33.8, -4.8, 42.0, 5.1)

# Output grid resolution in degrees. 0.01 deg is ~1.1 km, the native scale of
# MODIS MAIAC aerosol optical depth.
CITY_RES_DEG = 0.01
NATIONAL_RES_DEG = 0.025

DEFAULT_YEAR = 2023

# --- Earth Engine datasets -------------------------------------------------
# CAMS near-real-time global atmospheric composition (ECMWF), ~0.4 deg.
CAMS = 'ECMWF/CAMS/NRT'
CAMS_PM25 = 'particulate_matter_d_less_than_25_um_surface'  # kg m-3
CAMS_AOD = 'total_aerosol_optical_depth_at_550nm_surface'

# MODIS MAIAC aerosol optical depth, 1 km, daily granules.
MAIAC = 'MODIS/061/MCD19A2_GRANULES'
MAIAC_AOD = 'Optical_Depth_055'  # scale 0.001
MAIAC_QA = 'AOD_QA'

# WorldPop global population counts, 100 m (release R2025A), one image per
# country and year. Population is taken for the same year as the PM2.5.
WORLDPOP = 'WorldPop/GP/100m/R2025A/v1/pop'
WORLDPOP_YEARS = (2015, 2030)  # years available for Kenya
WORLDPOP_RES_DEG = 3 / 3600  # native pixel size: 3 arc-seconds (~93 m)

# Keep the AOD ratio within a plausible range so a single noisy MAIAC
# composite cannot blow up the downscaled estimate.
RATIO_MIN = 0.25
RATIO_MAX = 4.0

# --- Air-quality thresholds, annual mean PM2.5 in ug/m3 --------------------
# WHO Global Air Quality Guidelines (2021): the guideline and interim targets.
WHO_GUIDELINE = 5
WHO_BANDS = [
    # (upper bound, label); the last band is open-ended.
    (5, 'WHO guideline  ≤5'),
    (10, 'IT-4  5–10'),
    (15, 'IT-3  10–15'),
    (25, 'IT-2  15–25'),
    (35, 'IT-1  25–35'),
    (float('inf'), 'Above IT-1  >35'),
]
