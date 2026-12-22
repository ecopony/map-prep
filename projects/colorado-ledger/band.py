"""The Minard band of the Colorado River (map 6): the shapes, not a picture.

    uv run band.py

Reads output/ledger.csv and HydroRIVERS (HYDROSHEDS_DIR) and writes output/band.gpkg, in the
projection of page.py: `band`, `ribbons`, `gauges` and `labels`. VectorCraft draws them.
"""
import os
from pathlib import Path

import dotenv
import geopandas as gpd
import numpy as np
import pandas as pd
from pyproj import Transformer
from scipy.ndimage import gaussian_filter1d
from shapely import LineString, MultiPoint, Point, box, unary_union
from shapely.ops import linemerge

import page

dotenv.load_dotenv(dotenv.find_dotenv())
HERE = Path(__file__).parent

KM = 10.0         # kilometres of band width for one million acre-feet a year
SMOOTH = 55       # kilometres: how much the course of the river is rounded
DRIFT = 90        # kilometres in which the band returns to the river after an offtake
RAMP = 30         # kilometres in which the band takes a gain or loss on one bank
# What a ribbon is.
WATER, USE, AIR, STORED, UNKNOWN = 'water', 'use', 'evaporation', 'storage', 'unexplained'
INK, SOFT = 'ink', 'soft'

SOURCES = {'colorado': (-105.85, 40.22), 'green': (-109.9, 43.25), 'san_juan': (-106.95, 37.25),
           'gunnison': (-106.85, 38.66), 'virgin': (-112.9, 37.2),
           'little_colorado': (-109.4, 34.4), 'gila': (-108.3, 33.1)}
project = Transformer.from_crs(4326, page.CRS, always_xy=True).transform


def at(lon, lat):
    return np.array(project(lon, lat))


def courses(folder):
    """The line of each river from its source to the sea."""
    path = Path(folder) / 'HydroRIVERS_v10_na/HydroRIVERS_v10_na_shp/HydroRIVERS_v10_na.shp'
    g = gpd.read_file(path, bbox=(-117, 31, -104.5, 44), columns=['HYRIV_ID', 'NEXT_DOWN', 'UPLAND_SKM'],
                      where='UPLAND_SKM >= 150').set_index('HYRIV_ID').to_crs(page.CRS)
    lines = {}
    for name, source in SOURCES.items():
        i, ids = g.distance(Point(at(*source))).idxmin(), []
        while i in g.index:
            ids.append(i)
            i = g.NEXT_DOWN[i]
        lines[name] = linemerge(list(g.geometry[ids]))
    return lines


class Band:
    """A river as wide as its water. Offsets are positive on the left bank."""

    def __init__(self, xy, smooth=SMOOTH):
        line = LineString(xy)
        n = int(line.length // 1000)
        p = np.array([line.interpolate(i * 1000).coords[0] for i in range(n + 1)])
        self.p = gaussian_filter1d(p, smooth, axis=0, mode='nearest') if smooth else p
        t = np.gradient(self.p, axis=0)
        self.t = t / np.linalg.norm(t, axis=1)[:, None]
        self.left = np.c_[-self.t[:, 1], self.t[:, 0]]
        self.width = np.zeros(len(self.p))
        self.shift = np.zeros(len(self.p))

    def near(self, lonlat):
        return int(np.linalg.norm(self.p - at(*lonlat), axis=1).argmin())

    def place(self, i):
        return Transformer.from_crs(page.CRS, 4326, always_xy=True).transform(*self.p[i])

    def grow(self, a, b, maf):
        """Gain (or lose) water evenly between two places."""
        self.width += maf * np.clip((np.arange(len(self.p)) - a) / max(b - a, 1), 0, 1)

    def step(self, i, side, maf, ramp=RAMP):
        """Gain or lose water on one bank (1 left, -1 right) from place i. The other bank stays."""
        far = np.arange(len(self.p) - i)
        s = np.clip(far / ramp, 0, 1)
        part = maf * s * s * (3 - 2 * s)
        self.width[i:] += part
        self.shift[i:] += side * part / 2 * np.exp(-np.maximum(far - ramp, 0) / DRIFT)

    def edge(self, i, side):
        return side * self.width[i] / 2 + self.shift[i]

    def point(self, i, offset):
        return self.p[i] + self.left[i] * offset * KM * 1000

    def take(self, lonlat, side, maf, ramp=RAMP):
        """Take water off one bank; gives the middle of the strip and its direction. The strip
        starts below the band, which uncovers it on the length of the ramp."""
        i = self.near(lonlat)
        start = self.point(i, self.edge(i, side) - side * maf / 2)
        self.step(i, side, -maf, ramp)
        return start, self.t[i]

    def join(self, i, side, maf, ramp=RAMP):
        """Receive water on one bank; gives the middle of the new strip, from where it touches
        the band to where the band covers it, and its first direction."""
        old = [self.edge(k, side) for k in range(len(self.p))]
        self.step(i, side, maf, ramp)
        last = min(i + ramp + 2, len(self.p) - 1)
        strip = [self.point(k, old[k] + side * maf / 2) for k in range(i, last + 1)]
        return np.array(strip), self.t[i]

    def shape(self, a=0, b=None):
        b = b or len(self.p) - 1
        q = [(self.point(i, self.edge(i, 1)), self.point(i, self.edge(i, -1))) for i in range(a, b + 1)]
        return unary_union([MultiPoint([*q[k], *q[k + 1]]).convex_hull.buffer(60) for k in range(len(q) - 1)])


def curve(p0, d0, p1, d1, pull=.45):
    p0, p1 = np.array(p0), np.array(p1)
    k = np.linalg.norm(p1 - p0) * pull
    s = np.linspace(0, 1, 60)[:, None]
    a, b = p0 + np.array(d0) * k, p1 - np.array(d1) * k
    return (1 - s)**3 * p0 + 3 * (1 - s)**2 * s * a + 3 * (1 - s) * s**2 * b + s**3 * p1


def unit(degrees):
    return np.array([np.cos(np.radians(degrees)), np.sin(np.radians(degrees))])


def ribbon(path, maf):
    return LineString(path).buffer(maf * KM * 500, cap_style='flat')


def main():
    r = pd.read_csv(HERE / 'output/ledger.csv').set_index('item').maf
    lines = courses(os.environ['HYDROSHEDS_DIR'])
    raw = {k: np.array(v.coords) for k, v in lines.items()}

    out = {'band': [], 'ribbons': [], 'air': [], 'gauges': [], 'labels': []}

    def fill(shape, kind, z, name='', maf=None):
        out['band' if z == 5 else 'ribbons'].append(
            {'name': name, 'kind': kind, 'maf': maf, 'geometry': shape})

    def label(p, name, maf=None, ha='left', va='center', size=13, color=INK):
        # `p` is the end of the ribbon and a small gap; the finish sets the type there.
        out['labels'].append({'text': name, 'maf': None if maf is None else abs(round(maf, 3)), 'ha': ha,
                              'va': va, 'tone': color, 'geometry': Point(p)})

    def offtake(band, place, side, item, name, end, heading, color=USE, ha='left', gap=(12, 0),
                va='center', pull=.45, ramp=RAMP):
        """A ribbon that leaves the band; `item` is a ledger item, or a number."""
        maf = abs(sum(r[i] for i in item) if isinstance(item, (list, tuple)) else r[item])
        start, direction = band.take(place, side, maf, ramp)
        path = curve(start, direction, at(*end), unit(heading), pull)
        fill(ribbon(path, maf), color, 4, name=name, maf=maf)
        label(path[-1] + np.array(gap) * 1000, name, maf, ha, va)

    def evaporate(band, place, side, item, name, end, heading, ha='left', gap=(10, 0), va='center',
                 ramp=RAMP):
        """Evaporation: only a line. The finish breaks it up into drops, because nobody receives it."""
        maf = abs(sum(r[i] for i in item) if isinstance(item, (list, tuple)) else r[item])
        start, direction = band.take(place, side, maf, ramp)
        path = curve(start, direction, at(*end), unit(heading))
        out['air'].append({'name': name, 'maf': maf, 'geometry': LineString(path)})
        label(path[-1] + np.array(gap) * 1000, name, maf, ha, va, color=SOFT)

    # The three rivers of the Upper Basin, each from its source to its meeting place.
    main_line = Band(raw['colorado'])
    meet_green, meet_san_juan = main_line.near((-109.9, 38.2)), main_line.near((-110.6, 37.25))

    main_line.grow(0, main_line.near((-109.2, 38.9)), r.natural_colorado)
    offtake(main_line, (-106.7, 39.95), 1, 'export_colorado', 'Tunnels to Denver and\nthe Front Range', (-105.3, 39.6), 0,
            ha='center', gap=(5, -12), va='top')
    offtake(main_line, (-107.8, 39.5), 1, 'irrigation_colorado', 'Farms, upper\nColorado', (-106.95, 38.85), -40,
            gap=(8, -8))
    offtake(main_line, (-108.7, 39.05), 1, ['other_use_colorado', 'evap_blue_mesa'], 'Towns and\nother use',
            (-107.95, 38.4), -50, gap=(6, -8))
    transfer_start, transfer_dir = main_line.take((-109.15, 38.75), 1, -r.moved_colorado)

    def branch(name, cut, join_index, side):
        """A tributary band, bent so that it ends beside the main band."""
        line = raw[name]
        k = int(np.linalg.norm(line - at(*cut), axis=1).argmin())
        return line[:k]

    green = Band(branch('green', (-110.05, 38.9), meet_green, -1))
    green.grow(0, green.near((-109.6, 40.0)), r.natural_green)
    evaporate(green, (-109.75, 41.35), 1, 'evap_flaming_gorge', 'Evaporation,\nFlaming Gorge', (-108.75, 41.45), 10)
    offtake(green, (-109.35, 40.45), -1, 'export_green', 'To the Great Basin\nin Utah and Cheyenne', (-111.5, 40.8), 170, ha='right', gap=(0, 9),
            va='bottom')
    offtake(green, (-109.7, 39.95), -1, 'irrigation_green', 'Farms along\nthe Green', (-111.2, 39.75), 190, ha='right', gap=(-10, 0))
    offtake(green, (-109.95, 39.45), -1, ['other_use_green', 'moved_green'], 'Towns, power and\nother use', (-111.1, 39.05), 200, ha='right', gap=(-10, 0))

    san_juan = Band(branch('san_juan', (-109.75, 37.2), meet_san_juan, 1), 25)
    san_juan.grow(0, san_juan.near((-108.0, 36.7)), r.natural_san_juan)
    strip, direction = san_juan.join(san_juan.near((-108.75, 37.0)), -1, r.moved_san_juan)
    moved = [*curve(transfer_start, transfer_dir, strip[0], direction, .6), *strip[1:]]
    label(at(-108.85, 37.72), 'To the San Juan', r.moved_san_juan)
    offtake(san_juan, (-107.5, 36.85), 1, 'export_san_juan', 'To the Rio Grande', (-106.6, 36.2), -20)
    offtake(san_juan, (-108.3, 36.75), 1, 'irrigation_san_juan', 'San Juan\narea farms', (-107.65, 35.75), -60)
    offtake(san_juan, (-109.05, 37.1), 1, 'other_use_san_juan', 'Towns, power\nand other use', (-108.95, 36.05), -80, ha='center', gap=(0, -26))
    fill(ribbon(moved, -r.moved_colorado), STORED, 4, name='To the San Juan', maf=-r.moved_colorado)

    for band, i, side in ((green, meet_green, -1), (san_juan, meet_san_juan, 1)):
        maf = band.width[-1]
        strip, direction = main_line.join(i, side, maf, 60)
        last = len(band.p) - 1
        tail = [*curve(band.point(last, band.shift[last]), band.t[-1], strip[0], direction), *strip[1:]]
        fill(unary_union([band.shape(), ribbon(tail, maf)]), WATER, 5,
             name='Green' if band is green else 'San Juan', maf=maf)

    ferry = main_line.near((-111.6, 36.87))
    main_line.grow(meet_green, ferry, r.natural_other + r.unexplained_lees_ferry)

    def pour(place, side, item, name, start, heading, ha, gap=(-12, 0), va='center', ramp=RAMP):
        strip, direction = main_line.join(main_line.near(place), side, r[item], ramp)
        path = [*curve(at(*start), unit(heading), strip[0], direction), *strip[1:]]
        fill(ribbon(path, r[item]), STORED, 4, name=name, maf=r[item])
        label(at(*start) + np.array(gap) * 1000, name, r[item], ha, va)

    pour((-111.05, 37.1), -1, 'storage_upper', 'Drawn from storage,\nPowell and others', (-111.9, 38.0), -70,
         'center', (0, 10), 'bottom', 24)
    evaporate(main_line, (-111.25, 37.0), 1, 'evap_powell', 'Evaporation,\nLake Powell', (-110.48, 36.06), -65,
              ha='center', gap=(0, -12), va='top', ramp=20)

    # Grand Canyon to Hoover Dam
    hoover = main_line.near((-114.74, 36.01))
    main_line.grow(ferry, hoover - 60, r.canyon_springs + r.paria + r.little_colorado + r.unexplained_hoover)
    label(at(-111.3, 35.1), 'Grand Canyon springs\nand small rivers', r.canyon_springs + r.paria
          + r.little_colorado + r.unexplained_hoover, 'center', color=WATER)
    strip, direction = main_line.join(hoover - 75, -1, r.virgin, 20)
    fill(ribbon([*curve(at(-112.9, 37.3), unit(215), strip[0], direction), *strip[1:]], r.virgin), WATER, 5,
         name='Virgin', maf=r.virgin)
    label(at(-112.85, 37.42), 'Virgin River', r.virgin, 'center', 'bottom', color=WATER)
    pour(main_line.place(hoover - 50), -1, 'storage_mead', 'Drawn from storage,\nLake Mead', (-114.45, 37.35), -80,
         'center', (0, 10), 'bottom', 24)
    offtake(main_line, main_line.place(hoover - 22), -1, 'nevada', 'Southern Nevada', (-115.75, 36.35), 180, ha='right',
            gap=(-8, 0), ramp=20)
    evaporate(main_line, main_line.place(hoover - 26), 1, 'evap_mead', 'Evaporation,\nLake Mead', (-113.35, 35.3), -25, gap=(8, -4), ramp=24)

    # Hoover Dam to the border
    evaporate(main_line, (-114.6, 35.05), 1, ['evap_mohave', 'evap_havasu'], 'Evaporation, Lakes\nMohave and Havasu',
              (-113.25, 34.6), -15, gap=(8, 0))
    offtake(main_line, (-114.35, 34.6), -1, 'mwd', 'Los Angeles, San Diego\nColorado River Aqueduct', (-117.0, 34.15), 180,
            ha='left', gap=(-28, 14), va='bottom')
    offtake(main_line, (-114.3, 34.35), 1, 'cap', 'Phoenix and Tucson\nCentral Arizona Project', (-112.17, 33.78), -15)
    offtake(main_line, (-114.4, 34.0), 1, 'crit', 'Colorado River\nIndian Reservation', (-113.45, 33.3), -30)
    offtake(main_line, (-114.6, 33.75), -1, 'palo_verde', 'Palo Verde farms', (-115.6, 33.75), 175, ha='right', gap=(-8, 0))
    offtake(main_line, (-114.55, 33.55), 1, 'unexplained_border', 'Not explained: probably\nplants and the ground',
            (-113.35, 32.78), -20, color=UNKNOWN)
    main_line.grow(main_line.near((-114.55, 33.5)), main_line.near((-114.6, 32.9)),
                   r.evap_lower_dams + r.california_other + r.bill_williams + r.gila)
    offtake(main_line, (-114.55, 33.3), -1, 'coachella', 'Coachella Valley', (-116.1, 33.4), 170, ha='right', gap=(-8, 0))
    offtake(main_line, (-114.5, 33.1), -1, 'imperial', 'IMPERIAL VALLEY', (-115.8, 32.92), 185, ha='right', gap=(-10, 0))
    offtake(main_line, (-114.5, 33.0), 1, 'arizona_other', 'Yuma farms and\nother Arizona users', (-113.0, 32.3), -20)
    offtake(main_line, (-114.72, 32.72), -1, ['mexico_treaty', 'mexico_excess'], 'Mexicali Valley,\nMexico', (-115.7, 32.25), 200,
            ha='right', gap=(-10, 0), ramp=18)
    offtake(main_line, (-114.8, 32.55), 1, 'mexico_bypass', 'Salty drain water to the\nSanta Clara wetland', (-114.25, 31.72), -45, gap=(8, -6), ramp=5)
    border = main_line.near((-114.8, 32.5))
    print('left in the band at the border:', round(main_line.width[border + 2], 3), 'MAF')
    fill(main_line.shape(0, border), WATER, 5, name='Colorado')
    label(at(-115.28, 31.4), 'Below Mexico’s dam, little\nor no water is left. In 2014\na release reached the Gulf.', 0, 'center')

    for lonlat, name, item, ha in (((-109.35, 42.45), 'Green River', 'natural_green', 'left'),
                                   ((-107.6, 40.45), 'Upper Colorado and Gunnison', 'natural_colorado', 'center'),
                                   ((-106.45, 37.95), 'San Juan River', 'natural_san_juan', 'center')):
        label(at(*lonlat), f'{name},\nnatural flow', r[item], ha, color=WATER)
    label(at(-110.78, 32.72), 'Gila River:\nalmost all used\nupstream', r.gila, 'center', color=WATER)
    label(at(-110.03, 37.53), 'Small rivers', r.natural_other + r.unexplained_lees_ferry, color=WATER)

    for i, name in ((ferry, 'Lees Ferry'), (hoover, 'Hoover Dam')):
        a, b = main_line.point(i, main_line.edge(i, 1)), main_line.point(i, main_line.edge(i, -1))
        out['gauges'].append({'name': name, 'maf': round(main_line.width[i], 2), 'geometry': LineString([a, b])})
        print(name, round(main_line.width[i], 2))
        if abs(main_line.width[i] - r['gauge_' + name.split()[0].lower().replace('lees', 'lees_ferry')]) > .005:
            raise SystemExit(f'the band does not agree with the gauge at {name}')

    if abs(main_line.width[border + 2]) > .005:
        raise SystemExit('the band does not end at zero')
    path = HERE / 'output/band.gpkg'
    path.unlink(missing_ok=True)
    for name, rows in out.items():
        g = gpd.GeoDataFrame([{**row, 'name': row['name'].replace('\n', ' ')} if 'name' in row else row
                              for row in rows], crs=page.CRS)
        g.to_file(path, layer=name)
        print(name, len(g), 'all on the page:', bool(g.within(page.PAGE).all()))


if __name__ == '__main__':
    main()
