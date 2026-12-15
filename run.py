"""Run the PM2.5 exposure pipeline end to end.

    python run.py                    # uses EE_PROJECT etc. from .env, year 2023
    python run.py --year 2022
    python run.py --cities nairobi mombasa --skip-national
    python run.py --refresh          # ignore cached Earth Engine results
"""

import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

from exposure import config, gee, metrics, plots, sample, webmap

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'outputs'


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--year', type=int, default=config.DEFAULT_YEAR)
    p.add_argument('--project', help='Google Cloud project ID (default: EE_PROJECT)')
    p.add_argument('--cities', nargs='+', choices=[c.key for c in config.CITIES],
                   help='only these cities (default: all five)')
    p.add_argument('--skip-national', action='store_true', help='skip the national map')
    p.add_argument('--refresh', action='store_true', help='recompute instead of using the cache')
    return p.parse_args()


def fetch(label, bounds, res, year, refresh):
    cache = OUT / 'cache' / f'{label}_{year}_{res}.npz'
    started = time.time()
    print(f'  {label}: ', end='', flush=True)
    bands = sample.cached_fetch(lambda: gee.study_image(year, bounds, res), bounds, res, cache, refresh)
    note = 'cached' if (time.time() - started) < 1 and not refresh else f'{time.time() - started:.0f}s'
    print(f'{bands["pm25"].shape[1]}x{bands["pm25"].shape[0]} cells ({note})')
    return bands


def main():
    load_dotenv(ROOT / '.env')
    args = parse_args()
    project = args.project or os.getenv('EE_PROJECT')
    try:
        gee.initialize(project, os.getenv('EE_SERVICE_ACCOUNT'), os.getenv('EE_KEY_FILE'))
    except gee.EarthEngineSetupError as exc:
        sys.exit(str(exc))
    print(f'Earth Engine connected (project {project}). Year {args.year}.')

    chosen = [c for c in config.CITIES if not args.cities or c.key in args.cities]

    print('Fetching annual PM2.5 and population grids:')
    cities = [(c, fetch(c.key, c.bounds, config.CITY_RES_DEG, args.year, args.refresh)) for c in chosen]
    national = None
    if not args.skip_national:
        national = fetch('kenya', config.KENYA_BOUNDS, config.NATIONAL_RES_DEG, args.year, args.refresh)

    print('Writing outputs:')
    rows = [metrics.summarise(c.name, b) for c, b in cities]
    if national is not None:
        rows.append(metrics.summarise('Kenya (national, 2.5 km)', national))
    write_tables(rows, cities, args.year)

    for city, bands in cities:
        plots.city_figure(city, bands, args.year, OUT / 'maps' / f'{city.key}_pm25_{args.year}.png')
    if national is not None:
        plots.national_figure(national, args.year, OUT / 'maps' / f'kenya_pm25_{args.year}.png')
        if len(cities) == len(config.CITIES):
            plots.overview_figure(national, cities, args.year, OUT / f'overview_{args.year}.png')
        webmap.build(national, cities, args.year, OUT / f'exposure_map_{args.year}.html')
    print(f'  maps, tables and web map in {OUT}')

    print()
    print_table(rows)


def write_tables(rows, cities, year):
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / f'exposure_summary_{year}.csv', 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    bands = {
        city.name: [
            {'band': label, 'people': round(n), 'share': round(share, 4)}
            for label, n, share in metrics.band_breakdown(b['pm25'], b['population'])
        ]
        for city, b in cities
    }
    with open(OUT / f'who_band_breakdown_{year}.json', 'w', encoding='utf-8') as f:
        json.dump({'year': year, 'cities': bands}, f, indent=2)


def print_table(rows):
    head = f'{"Area":<26}{"People":>12}{"PM2.5 pw":>10}{"x WHO":>7}{">WHO":>7}{"MAIAC":>7}'
    print(head)
    print('-' * len(head))
    for r in rows:
        print(f'{r["area"]:<26}{r["population"]:>12,}{r["pm25_pop_weighted"]:>10}'
              f'{r["times_who_guideline"]:>7}{r["share_above_who_guideline"] * 100:>6.0f}%'
              f'{r["maiac_month_coverage"] * 100:>6.0f}%')
    print('PM2.5 pw = population-weighted annual mean (ug/m3); '
          'MAIAC = share of months downscaled with satellite AOD')


if __name__ == '__main__':
    main()
