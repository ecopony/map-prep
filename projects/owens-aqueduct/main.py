"""Layers of map 9: the Los Angeles Aqueduct, its water level, and the shores of Owens Lake.

    uv run main.py

Writes output/profile.csv, output/owens_aqueduct.gpkg and the elevation of the lake
(output/lake_dem.tif, metres). See output/LAYERS.md for sources and limits.
"""
import os
import urllib.request
from pathlib import Path

import dotenv
import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import shapely
from pyproj import Transformer
from rasterio.features import shapes
from rasterio.merge import merge
from rasterio.warp import Resampling, reproject
from scipy import ndimage

import page

dotenv.load_dotenv(dotenv.find_dotenv())
OUT = Path(__file__).parent / 'output'
SOURCE = Path(os.environ['OWENS_DIR'])
TILES = Path(os.environ['COP90_DIR']) / 'tiles'
URL = 'https://copernicus-dem-90m.s3.amazonaws.com/{0}/{0}.tif'
FEET = 3.28084
MILE = 1609.344
STEP = 400                             # metres between two rows of the profile
INTAKE = 3812                          # feet: the ground at the intake
SHORES = {1872: 3597, 1905: 3567, 1913: 3577}      # feet, USGS Bulletin 580-L, p. 254
SURVEY_1913 = 97.2                     # square miles, the same page
LAKE_BOX = (388000, 4008000, 428000, 4060000)      # EPSG:26911


def tile(name):
    path = TILES / f'{name}.tif'
    if not path.exists():
        part = path.with_suffix('.part')
        urllib.request.urlretrieve(URL.format(name), part)
        part.rename(path)
    return path


def ground(box, cell, names):
    """Copernicus GLO-90 in EPSG:26911, metres."""
    files = [str(tile(f'Copernicus_DSM_COG_30_{n}_00_DEM')) for n in names]
    data, at = merge(files)
    x0, y0, x1, y1 = box
    to = rasterio.transform.from_origin(x0, y1, cell, cell)
    out = np.zeros((round((y1 - y0) / cell), round((x1 - x0) / cell)), np.float32)
    reproject(data[0], out, src_transform=at, src_crs=4326, dst_transform=to,
              dst_crs=page.CRS, resampling=Resampling.bilinear)
    return out, to


def route():
    """The 147 parts of the source, which are in no order, as one line from the intake."""
    g = gpd.read_file(SOURCE / 'dwr_los_angeles_aqueduct.geojson').to_crs(page.CRS).geometry[0]
    parts = [shapely.get_coordinates(p) for p in g.geoms]
    first = max(range(len(parts)), key=lambda i: parts[i][:, 1].max())
    line = parts.pop(first)
    if line[0, 1] < line[-1, 1]:
        line = line[::-1]
    while parts:
        gap, i, back = min((np.hypot(*(p[e] - line[-1])), i, e)
                           for i, p in enumerate(parts) for e in (0, -1))
        if gap > 80:
            raise SystemExit(f'A gap of {gap:.0f} m in the aqueduct')
        p = parts.pop(i)
        line = np.vstack((line, p[::-1] if back else p))
    far = np.r_[0, np.cumsum(np.hypot(*np.diff(line, axis=0).T))]
    keep = np.r_[True, np.diff(far) > 0]
    return line[keep], far[keep]


# Known water levels at the end of the line. The ground cannot show the two power plants: a median
# makes a slope of each drop. Fairmont is the spill level of the reservoir (LADWP daily report);
# the drops are the static heads: 935 feet as planned (Los Angeles Public Library, DWP photos) and
# 540 as rebuilt (CSUN, Water Works; the plan has 570). The canyon floor at the plants agrees.
FAIRMONT = (-118.43, 34.704, 3033)
PLANTS = ((-118.4545, 34.5903, 935), (-118.5245, 34.5341, 540))


def with_plants(level, mile, xy):
    """The level with the two drops in San Francisquito Canyon, each in half a mile."""
    to_page = Transformer.from_crs(4326, page.CRS, always_xy=True).transform

    def row(lon, lat):
        return int(np.hypot(*(xy - to_page(lon, lat)).T).argmin())
    level = level.copy()
    at, feet = row(*FAIRMONT[:2]), FAIRMONT[2]
    start = int(np.searchsorted(mile, mile[at] - 20))
    level[start:at] = np.interp(mile[start:at], [mile[start], mile[at]], [level[start], feet])
    for lon, lat, head in PLANTS:
        foot = row(lon, lat)
        level[at:foot - 1] = feet
        level[foot - 1] = feet - head / 2
        at, feet = foot, feet - head
    level[at:] = np.minimum(level[at:], feet)
    return level


def never_up(v):
    """The nearest line that never rises, by medians: pools of rows that break the rule."""
    pools = []
    for x in v:
        pools.append(([x], x))
        while len(pools) > 1 and pools[-2][1] < pools[-1][1]:
            last = pools.pop()[0]
            rows = pools.pop()[0] + last
            pools.append((rows, float(np.median(rows))))
    return np.concatenate([[level] * len(rows) for rows, level in pools])


def main():
    OUT.mkdir(exist_ok=True)
    line, far = route()
    at = np.arange(0, far[-1], STEP)
    xy = np.column_stack([np.interp(at, far, line[:, j]) for j in (0, 1)])
    names = [f'N{n}_00_W{w}' for n, w in ((34, 119), (35, 119), (36, 119), (34, 118), (35, 118),
                                          (36, 118))]
    dem, to = ground((330000, 3780000, 440000, 4110000), 90, names)
    rc = [(to.f - xy[:, 1]) / 90 - .5, (xy[:, 0] - to.c) / 90 - .5]
    land = ndimage.map_coordinates(dem, rc, order=1) * FEET
    level = np.minimum(never_up(ndimage.median_filter(land, 31)), INTAKE)
    level = with_plants(ndimage.gaussian_filter1d(level, 2), at / MILE, xy)
    assert (np.diff(level) <= 0).all(), 'the water goes up'
    profile = pd.DataFrame({'mile': at / MILE, 'x': xy[:, 0], 'y': xy[:, 1],
                            'ground_ft': land, 'level_ft': level}).round(2)
    profile.to_csv(OUT / 'profile.csv', index=False)
    print(f'{far[-1] / MILE:.1f} miles, level {level[0]:.0f} to {level[-1]:.0f} ft')

    lake, to = ground(LAKE_BOX, 60, ('N36_00_W118', 'N36_00_W119'))
    r, c = int((to.f - 4031500) / 60), int((414800 - to.c) / 60)     # the middle of the bed
    rows = []
    for year, feet in SHORES.items():
        group, _ = ndimage.label(lake * FEET <= feet)
        if not group[r, c]:
            raise SystemExit(f'No water in the middle of the lake at {feet} ft')
        wet = ndimage.binary_fill_holes(group == group[r, c])
        wet = ndimage.binary_opening(wet, iterations=3)              # no river arms
        g = max((shapely.geometry.shape(s) for s, v in
                 shapes(np.uint8(wet), transform=to) if v), key=lambda s: s.area)
        g = g.buffer(150).buffer(-300).buffer(150).simplify(20)
        rows.append({'year': year, 'level_ft': feet, 'sq_miles': g.area / MILE ** 2,
                     'level_m': feet / FEET, 'geometry': g})
        print(year, feet, 'ft', round(rows[-1]['sq_miles'], 1), 'square miles')
    shores = gpd.GeoDataFrame(rows, crs=page.CRS)
    got = shores.set_index('year').sq_miles[1913]
    if abs(got - SURVEY_1913) > 3:
        raise SystemExit(f'1913 shore: {got:.1f} square miles, the survey has {SURVEY_1913}')
    path = OUT / 'owens_aqueduct.gpkg'
    path.unlink(missing_ok=True)
    gpd.GeoDataFrame({'name': ['Los Angeles Aqueduct'], 'miles': [far[-1] / MILE]},
                     geometry=[shapely.LineString(line)], crs=page.CRS).to_file(
        path, layer='aqueduct')
    shores.to_file(path, layer='shores')
    shores[shores.year == 1913].to_file(path, layer='lake_1913')
    with rasterio.open(OUT / 'lake_dem.tif', 'w', driver='GTiff', dtype='float32', count=1,
                       height=lake.shape[0], width=lake.shape[1], crs=page.CRS, transform=to,
                       compress='deflate') as f:
        f.write(lake, 1)


if __name__ == '__main__':
    main()
