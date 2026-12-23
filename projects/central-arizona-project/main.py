"""The Central Arizona Project as a route with height and water (Water in the West, map 8).

    uv run main.py [--fetch] [--dem colorado_elevation.tif] [--year 2018]

Joins the main stem of the aqueduct from Reclamation's conveyance lines (USBR_DIR), puts the
14 plants on it, and calculates the water level and the water that is left at each mile.
Writes `output/central_arizona_project.gpkg` (`route`, `branches`, `plants`), `plants.csv`,
`profile.csv` and `deliveries.csv`. --fetch downloads the plants from CAP's open data.
"""
import argparse
import csv
import json
import os
import re
import urllib.request
from pathlib import Path

import dotenv
import geopandas as gpd
import numpy as np
import rasterio
from scipy.optimize import nnls
from shapely.geometry import LineString, Point

import deliveries

dotenv.load_dotenv(dotenv.find_dotenv())
OUT = Path(__file__).parent / 'output'
CRS = 26912
MILE, FOOT = 1609.344, 0.3048
PROJECT = '0344'
PLANTS_URL = ('https://services1.arcgis.com/osPHyJW29upTLmlM/arcgis/rest/services/'
              'Pumping_Plants/FeatureServer/0/query?where=1%3D1&outFields=*&outSR=4326&f=geojson')

# Names on the main stem. The canal lines already go through Bouse Hills, Little Harquahala and
# Hassayampa, so the pump pipes there are out. So are the decommissioned siphons, the Waddell
# Canal and the Tucson Pipeline to the city.
MAIN = re.compile(
    r'^(Hayden-Rhodes|Buckskin|Centennial Wash|Jackrabbit|Hassayampa River|Agua Fria Siphon New'
    r'|New River Siphon New|Salt River Siphon New|Fannin|Tucson Aqueduct(?!.*Tucson Tunnel)'
    r'|Picacho Pump|Brady Pump|Red Rock Pump|Sandario|Brawley|Twin Peaks|San Xavier'
    r'|Black Mountain)')
BRANCH = re.compile(r'^(Waddell Canal|Tucson Pipeline|Tucson Aqueduct.*Tucson Tunnel)')
INLET = (-114.105, 34.290)
PUBLISHED_MILES = 336

# Lift in feet, read by eye from a bar chart (CAP, 2015). `aqueduct` groups the plants for the
# printed sums (CAWCD financial report 2025, table P), which correct the readings.
LIFTS = [
    ('Mark Wilmer', 'Hayden-Rhodes', 824), ('Bouse Hills', 'Hayden-Rhodes', 118),
    ('Little Harquahala', 'Hayden-Rhodes', 113), ('Hassayampa', 'Hayden-Rhodes', 192),
    ('Salt-Gila', 'Fannin-McFarland', 84), ('Brady', 'Tucson', 125), ('Picacho', 'Tucson', 198),
    ('Red Rock', 'Tucson', 196), ('Twin Peaks', 'Tucson', 67), ('Sandario', 'Tucson', 84),
    ('Brawley', 'Tucson', 202), ('San Xavier', 'Tucson', 144), ('Snyder Hill', 'Tucson', 280),
    ('Black Mountain', 'Tucson', 282)]
PRINTED = {'Hayden-Rhodes': 1251, 'Fannin-McFarland': 86, 'Tucson': 1569}
SIDE = 'Snyder Hill'       # on the branch to the city of Tucson, not on the main stem
LAKE_HAVASU = 448          # feet, about the usual level


def main_lines(usbr):
    files = sorted((usbr / 'ReclamationConveyanceLines').glob('page_*.geojson'))
    if not files:
        raise SystemExit('No conveyance lines in USBR_DIR. Run projects/reclamation --fetch.')
    lines = gpd.pd.concat([gpd.read_file(f) for f in files], ignore_index=True)
    lines = lines[(lines.usbrproject == PROJECT) & lines.geometry.notna()].to_crs(CRS)
    names = lines.assetname.fillna('')
    return lines[names.str.match(MAIN)], lines[names.str.match(BRANCH)]


def join(lines):
    """One row for each vertex-to-vertex piece in flow order: x, y, mile, type, name."""
    parts = [(r.assetname, r.assettype, np.array(p.coords)[:, :2])
             for r in lines.itertuples() for p in getattr(r.geometry, 'geoms', [r.geometry])]
    here = np.array(gpd.GeoSeries([Point(INLET)], crs=4326).to_crs(CRS)[0].coords[0])
    pieces, mile = [], 0.0
    while parts:
        far = [(np.hypot(*(p[2][end] - here)), i, end)
               for i, p in enumerate(parts) for end in (0, -1)]
        gap, i, end = min(far)
        assert gap < 1000, f'{gap:.0f} m gap before {parts[i][0]} at mile {mile:.1f}'
        name, kind, xy = parts.pop(i)
        xy = xy if end == 0 else xy[::-1]
        if pieces and gap > 0.5:
            xy = np.vstack([here, xy])
        miles = mile + np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))] / MILE
        pieces.append((name, kind, xy, miles))
        here, mile = xy[-1], miles[-1]
    assert abs(mile - PUBLISHED_MILES) < 1.5, mile
    return pieces


def corrected_lifts():
    lifts = {}
    for name, part, read in LIFTS:
        total = sum(r for _, p, r in LIFTS if p == part)
        lifts[name] = read * PRINTED[part] / total
    return lifts


def levels(pieces, plants, dem):
    """Feet lost to slope between plants. The level of open canal is about that of the ground,
    so the loss of each reach (never below zero) is fitted to the ground beside open canal."""
    starts = np.array([p['mile'] for p in plants])
    ends = np.r_[starts[1:], pieces[-1][3][-1]]
    lifted = LAKE_HAVASU + np.cumsum([p['lift_ft'] for p in plants])
    xy = np.vstack([p[2] for p in pieces if p[1] == 'Canal'])
    mile = np.concatenate([p[3] for p in pieces if p[1] == 'Canal'])
    with rasterio.open(dem) as src:
        ground = np.array([v[0] for v in src.sample(xy)]) / FOOT
    rows, want, checks = [], [], []
    for k, (a, b) in enumerate(zip(starts, ends)):
        inside = (mile > a + .5) & (mile < b - .5) if b - a > 3 else np.zeros(len(mile), bool)
        if inside.sum() < 5:
            checks.append(None)
            continue
        share = float(np.median((mile[inside] - a) / (b - a)))
        weight = np.sqrt(b - a)
        rows.append(np.r_[np.ones(k), share, np.zeros(len(plants) - k - 1)] * weight)
        want.append((lifted[k] - np.median(ground[inside])) * weight)
        checks.append((share, float(np.median(ground[inside]))))
    # A weak pull to one common slope, for reaches that the ground does not decide.
    slope = (lifted[-1] - 2800) / ends[-1]
    for k in range(len(plants)):
        unit = np.zeros(len(plants))
        unit[k] = 1
        rows.append(unit)
        want.append(slope * (ends[k] - starts[k]))
    loss, _ = nnls(np.array(rows), np.array(want))
    before = np.r_[0, np.cumsum(loss)[:-1]]
    for p, high, lost, own, check in zip(plants, lifted, before, loss, checks):
        p['level_after_ft'] = high - lost
        p['level_before_ft'] = high - lost - p['lift_ft']
        p['loss_ft'] = own
        if check:
            p['ground_ft'] = check[1]
            p['fit_error_ft'] = high - lost - own * check[0] - check[1]
    return ends


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fetch', action='store_true')
    parser.add_argument('--dem', default=os.getenv('COLORADO_DEM'),
                        help='elevation in metres, EPSG:26912 (projects/colorado-ledger/basemap.py)')
    parser.add_argument('--year', type=int, choices=(2018, 2025), default=2018)
    args = parser.parse_args()
    cap = Path(os.environ['CAP_DIR'])
    plant_file = cap / 'cap-open-data' / 'Pumping_Plants-0.geojson'
    if args.fetch:
        plant_file.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(PLANTS_URL, plant_file)
    lines, branches = main_lines(Path(os.environ['USBR_DIR']))
    pieces = join(lines)
    xy, mile = np.vstack([p[2] for p in pieces]), np.concatenate([p[3] for p in pieces])

    points = gpd.read_file(plant_file).to_crs(CRS)
    points['key'] = (points.STRUCTURE.str.replace(' PUMPING PLANT', '')
                     .str.lower().str.replace('-', ' '))
    lifts, plants, side = corrected_lifts(), [], None
    for name, part, _ in LIFTS:
        point = points[points.key == name.lower().replace('-', ' ')].geometry.iloc[0]
        gap = np.hypot(*(xy - [point.x, point.y]).T)
        assert gap.min() < 600, (name, gap.min())
        row = {'plant': name, 'aqueduct': part, 'mile': float(mile[gap.argmin()]),
               'lift_ft': lifts[name], 'geometry': point}
        if name == SIDE:
            side = row
        else:
            plants.append(row)
    assert all(a['mile'] < b['mile'] for a, b in zip(plants, plants[1:])), 'plants out of order'
    ends = levels(pieces, plants, args.dem)

    rows = deliveries.by_reach(args.year)
    left = sum(r[2] for r in rows)
    for number, plant in enumerate(plants, 1):
        plant['number'] = number
        plant['water_af'] = left                 # what this plant lifts
        left -= sum(r[2] for r in rows if r[0] == plant['plant'])
    assert left == 0, left

    OUT.mkdir(exist_ok=True)
    gpkg = OUT / 'central_arizona_project.gpkg'
    gpkg.unlink(missing_ok=True)
    gpd.GeoDataFrame([{'name': n, 'kind': k, 'mile_start': m[0], 'mile_end': m[-1],
                       'geometry': LineString(p)} for n, k, p, m in pieces],
                     crs=CRS).to_file(gpkg, layer='route')
    branches[['assetname', 'assettype', 'lengthmiles', 'geometry']].to_file(gpkg, layer='branches')
    side.update(number=None, water_af=None)
    gpd.GeoDataFrame(plants + [side], crs=CRS).to_file(gpkg, layer='plants')

    fields = ['number', 'plant', 'aqueduct', 'mile', 'lift_ft', 'level_before_ft',
              'level_after_ft', 'loss_ft', 'ground_ft', 'fit_error_ft', 'water_af']
    with open(OUT / 'plants.csv', 'w', newline='') as f:
        out = csv.DictWriter(f, fields, extrasaction='ignore')
        out.writeheader()
        for p in plants + [side]:
            out.writerow({k: round(v, 1) if isinstance(v, float) else v for k, v in p.items()})
    starts = np.array([p['mile'] for p in plants])
    with open(OUT / 'profile.csv', 'w', newline='') as f:
        out = csv.writer(f)
        out.writerow(['mile', 'x', 'y', 'level_ft', 'plant_number'])
        for (x, y), m in zip(xy, mile):
            k = max(int(np.searchsorted(starts, m, 'right')) - 1, 0)
            p = plants[k]
            share = np.clip((m - starts[k]) / (ends[k] - starts[k]), 0, 1)
            out.writerow([round(m, 3), round(x), round(y),
                          round(p['level_after_ft'] - share * p['loss_ft'], 1), k + 1])
    with open(OUT / 'deliveries.csv', 'w', newline='') as f:
        out = csv.writer(f)
        out.writerow(['reach_after_plant', 'place', f'acre_feet_{args.year}'])
        out.writerows(rows)
    print(f'{mile[-1]:.1f} miles, {len(pieces)} pieces')
    print((OUT / 'plants.csv').read_text())


if __name__ == '__main__':
    main()
