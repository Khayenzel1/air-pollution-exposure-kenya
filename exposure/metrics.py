"""Exposure statistics from PM2.5 and population grids (pure NumPy)."""

import numpy as np

from . import config


def _valid(pm25, pop):
    return np.isfinite(pm25) & np.isfinite(pop) & (pop > 0)


def population_weighted_mean(pm25, pop):
    """Mean PM2.5 experienced by the average resident."""
    ok = _valid(pm25, pop)
    total = pop[ok].sum()
    if total == 0:
        return float('nan')
    return float((pm25[ok] * pop[ok]).sum() / total)


def band_breakdown(pm25, pop, bands=config.WHO_BANDS):
    """People living in each WHO band. Returns [(label, people, share)]."""
    ok = _valid(pm25, pop)
    values, people = pm25[ok], pop[ok]
    total = people.sum()
    rows, lower = [], -np.inf
    for upper, label in bands:
        in_band = (values > lower) & (values <= upper)
        n = float(people[in_band].sum())
        rows.append((label, n, n / total if total else float('nan')))
        lower = upper
    return rows


def people_above(pm25, pop, threshold):
    ok = _valid(pm25, pop) & (pm25 > threshold)
    return float(pop[ok].sum())


def summarise(name, bands):
    """One row of the summary table for a study area."""
    pm25, pop = bands['pm25'], bands['population']
    total = float(pop[np.isfinite(pop)].sum())
    finite = pm25[np.isfinite(pm25)]
    return {
        'area': name,
        'population': round(total),
        'pm25_pop_weighted': round(population_weighted_mean(pm25, pop), 1),
        'pm25_cams_pop_weighted': round(population_weighted_mean(bands['pm25_cams'], pop), 1),
        'pm25_area_mean': round(float(finite.mean()), 1) if finite.size else float('nan'),
        'pm25_max': round(float(finite.max()), 1) if finite.size else float('nan'),
        'times_who_guideline': round(population_weighted_mean(pm25, pop) / config.WHO_GUIDELINE, 1),
        'share_above_who_guideline': round(people_above(pm25, pop, config.WHO_GUIDELINE) / total, 3)
        if total else float('nan'),
        'people_above_15': round(people_above(pm25, pop, 15)),
        'maiac_month_coverage': round(float(np.nanmean(bands['maiac_cover'])), 2),
    }
