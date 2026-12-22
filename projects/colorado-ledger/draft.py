"""A draft of the Minard band (map 6): the ledger as a band along the Colorado River.

    uv run draft.py

Reads output/ledger.csv, HydroRIVERS (HYDROSHEDS_DIR) and Natural Earth (NATURAL_EARTH_DIR)
and writes output/band-draft.png. The finished sheet comes later, in west-water-finish.
"""
import os
from pathlib import Path

import dotenv
import geopandas as gpd
import matplotlib
import numpy as np
import pandas as pd
from pyproj import Transformer
from scipy.ndimage import gaussian_filter1d
from shapely import LineString, MultiPoint, Point, box, unary_union
from shapely.ops import linemerge

matplotlib.use('Agg')
import matplotlib.patheffects as pe  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

dotenv.load_dotenv(dotenv.find_dotenv())
HERE = Path(__file__).parent

# Upright on the basin. EPSG:5070, the projection of the national sheets, tilts it by 14 degrees.
CRS = '+proj=aea +lat_1=31 +lat_2=43 +lat_0=37 +lon_0=-111 +datum=NAD83 +units=m'
KM = 10.0         # kilometres of band width for one million acre-feet a year
SMOOTH = 55       # kilometres: how much the course of the river is rounded
DRIFT = 90        # kilometres in which the band returns to the river after an offtake
SHEET = (17, 22)  # inches
CENTER, SCALE = (-30e3, 45e3), 73e3  # metres: middle of the sheet, and one inch

LAND, NEIGHBOR, SEA, STATE = '#EFE2C6', '#F2E8D6', '#CBDAD6', '#FFFAEE'
WATER, USE, AIR, STORED, UNKNOWN = '#1B5A80', '#C0692E', '#7C9FAD', '#5E9DBF', '#9A9084'
INK, SOFT = '#33241A', '#6B5A4A'
SANS, SERIF = 'Avenir Next', 'Baskerville'

SOURCES = {'colorado': (-105.85, 40.22), 'green': (-109.9, 43.25), 'san_juan': (-106.95, 37.25),
           'gunnison': (-106.85, 38.66), 'virgin': (-112.9, 37.2),
           'little_colorado': (-109.4, 34.4), 'gila': (-108.3, 33.1)}
project = Transformer.from_crs(4326, CRS, always_xy=True).transform


def at(lon, lat):
    return np.array(project(lon, lat))


def courses(folder):
    """The line of each river from its source to the sea."""
    path = Path(folder) / 'HydroRIVERS_v10_na/HydroRIVERS_v10_na_shp/HydroRIVERS_v10_na.shp'
    g = gpd.read_file(path, bbox=(-117, 31, -104.5, 44), columns=['HYRIV_ID', 'NEXT_DOWN', 'UPLAND_SKM'],
                      where='UPLAND_SKM >= 150').set_index('HYRIV_ID').to_crs(CRS)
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
        return Transformer.from_crs(CRS, 4326, always_xy=True).transform(*self.p[i])

    def grow(self, a, b, maf):
        """Gain (or lose) water evenly between two places."""
        self.width += maf * np.clip((np.arange(len(self.p)) - a) / max(b - a, 1), 0, 1)

    def step(self, i, side, maf):
        """Gain or lose water at one place on one bank (1 left, -1 right). The other bank stays."""
        self.width[i:] += maf
        self.shift[i:] += side * maf / 2 * np.exp(-np.arange(len(self.p) - i) / DRIFT)

    def edge(self, i, side):
        return side * self.width[i] / 2 + self.shift[i]

    def point(self, i, offset):
        return self.p[i] + self.left[i] * offset * KM * 1000

    def take(self, lonlat, side, maf):
        """Take water off one bank; gives the middle of the strip and its direction."""
        i = self.near(lonlat)
        start = self.point(i - 1, self.edge(i - 1, side) - side * maf / 2)
        self.step(i, side, -maf)
        return start, self.t[i]

    def join(self, i, side, maf):
        """Receive water on one bank; gives where the middle of the new strip starts."""
        self.step(i, side, maf)
        return self.point(i, self.edge(i, side) - side * maf / 2), self.t[i]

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

    fig = plt.figure(figsize=SHEET, facecolor=SEA)
    ax = fig.add_axes((0, 0, 1, 1))
    half = np.array(SHEET) * SCALE / 2
    ax.set(xlim=(CENTER[0] - half[0], CENTER[0] + half[0]),
           ylim=(CENTER[1] - half[1], CENTER[1] + half[1]), aspect='equal')
    ax.axis('off')
    frame = box(CENTER[0] - half[0], CENTER[1] - half[1], CENTER[0] + half[0], CENTER[1] + half[1])

    def fill(shape, color, z, alpha=1.0, **kw):
        gpd.GeoSeries([shape]).plot(ax=ax, color=color, zorder=z, alpha=alpha, linewidth=0, aspect=None, **kw)

    ne = Path(os.environ['NATURAL_EARTH_DIR'])
    countries = gpd.read_file(ne / 'Countries/ne_50m_admin_0_countries').to_crs(CRS)
    states = gpd.read_file(ne / 'StatesProvinces/ne_50m_admin_1_states_provinces_lakes').to_crs(CRS)
    us = states[(states.adm0_a3 == 'USA') & states.intersects(frame)]
    ocean = gpd.read_file(ne / 'Ocean/ne_10m_ocean', bbox=(-125, 20, -95, 50)).to_crs(CRS)
    countries[countries.ADM0_A3 == 'MEX'].plot(ax=ax, color=NEIGHBOR, zorder=1, aspect=None)
    us.plot(ax=ax, color=LAND, edgecolor=STATE, linewidth=1.6, zorder=1.1, aspect=None)
    ocean.plot(ax=ax, color=SEA, zorder=1.2, aspect=None)
    usa = us.union_all()
    gpd.GeoSeries([usa.boundary]).plot(ax=ax, color=INK, linewidth=.9, zorder=1.3, aspect=None)
    gpd.GeoSeries(list(lines.values())).plot(ax=ax, color=WATER, linewidth=.7, alpha=.45, zorder=1.4, aspect=None)

    def label(p, name, maf=None, ha='left', va='center', size=13, z=9, color=INK):
        rows = [(row, 'medium', size) for row in name.split('\n')]
        rows += [] if maf is None else [(f'{abs(maf) + 1e-6:.2f}', 'bold', size + 2)]
        step = 15.5e3
        top = p[1] + {'center': (len(rows) - 1) / 2, 'top': 0, 'bottom': len(rows) - 1}[va] * step
        for k, (text, weight, points) in enumerate(rows):
            t = ax.text(p[0], top - k * step, text, ha=ha, va='center', fontsize=points, family=SANS,
                        weight=weight, color=color, zorder=z)
            t.set_path_effects([pe.withStroke(linewidth=3.5, foreground=LAND)])

    def offtake(band, place, side, item, name, end, heading, color=USE, ha='left', gap=(12, 0),
                va='center', pull=.45):
        """A ribbon that leaves the band; `item` is a ledger item, or a number."""
        maf = abs(sum(r[i] for i in item) if isinstance(item, (list, tuple)) else r[item])
        start, direction = band.take(place, side, maf)
        path = curve(start, direction, at(*end), unit(heading), pull)
        fill(ribbon(path, maf), color, 4)
        label(path[-1] + np.array(gap) * 1000, name, maf, ha, va)

    def evaporate(band, place, side, item, name, end, heading, ha='left', gap=(10, 0), va='center'):
        """Evaporation: the ribbon breaks up into drops, because nobody receives it."""
        maf = abs(sum(r[i] for i in item) if isinstance(item, (list, tuple)) else r[item])
        start, direction = band.take(place, side, maf)
        path = curve(start, direction, at(*end), unit(heading))
        for k in range(0, 56, 7):
            fill(ribbon(path[k:k + 6], maf * (1 - k / 110)), AIR, 4, 1 - k / 160)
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
    evaporate(green, (-109.75, 41.35), 1, 'evap_flaming_gorge', 'Evaporation,\nFlaming Gorge', (-108.9, 41.35), 0)
    offtake(green, (-109.35, 40.45), -1, 'export_green', 'To the Wasatch Front\nand Cheyenne', (-111.5, 40.8), 170, ha='right', gap=(-10, 0))
    offtake(green, (-109.7, 39.95), -1, 'irrigation_green', 'Farms along\nthe Green', (-111.2, 39.75), 190, ha='right', gap=(-10, 0))
    offtake(green, (-109.95, 39.45), -1, ['other_use_green', 'moved_green'], 'Towns, power and\nother use', (-111.1, 39.05), 200, ha='right', gap=(-10, 0))

    san_juan = Band(branch('san_juan', (-109.75, 37.2), meet_san_juan, 1), 25)
    san_juan.grow(0, san_juan.near((-108.0, 36.7)), r.natural_san_juan)
    end, direction = san_juan.join(san_juan.near((-108.75, 37.0)), -1, r.moved_san_juan)
    moved = curve(transfer_start, transfer_dir, end + direction * 4000, direction, .6)
    label(at(-108.55, 37.72), 'To the San Juan', r.moved_san_juan)
    offtake(san_juan, (-107.5, 36.85), 1, 'export_san_juan', 'To the Rio Grande', (-106.6, 36.2), -20)
    offtake(san_juan, (-108.3, 36.75), 1, 'irrigation_san_juan', 'Farms along\nthe San Juan', (-107.65, 35.75), -60)
    offtake(san_juan, (-109.05, 37.1), 1, 'other_use_san_juan', 'Towns, power\nand other use', (-108.95, 36.05), -80, ha='center', gap=(0, -26))
    fill(ribbon(moved, -r.moved_colorado), STORED, 4)

    for band, i, side in ((green, meet_green, -1), (san_juan, meet_san_juan, 1)):
        maf = band.width[-1]
        end, direction = main_line.join(i, side, maf)
        tail = curve(band.p[-1], band.t[-1], end + direction * 6000, direction)
        fill(unary_union([band.shape(), ribbon(tail, maf)]), WATER, 5)

    ferry = main_line.near((-111.6, 36.87))
    main_line.grow(meet_green, ferry, r.natural_other + r.unexplained_lees_ferry)

    def pour(place, side, item, name, start, heading, ha, gap=(-12, 0), va='center'):
        end, direction = main_line.join(main_line.near(place), side, r[item])
        path = curve(at(*start), unit(heading), end + direction * 5000, direction)
        fill(ribbon(path, r[item]), STORED, 6)
        label(at(*start) + np.array(gap) * 1000, name, r[item], ha, va)

    pour((-111.05, 37.1), -1, 'storage_upper', 'Drawn from storage,\nPowell and others', (-111.9, 38.0), -70,
         'center', (0, 10), 'bottom')
    evaporate(main_line, (-111.25, 37.0), 1, 'evap_powell', 'Evaporation,\nLake Powell', (-110.5, 36.15), -70,
              ha='center', gap=(0, -12), va='top')

    # Grand Canyon to Hoover Dam
    hoover = main_line.near((-114.74, 36.01))
    main_line.grow(ferry, hoover - 60, r.canyon_springs + r.paria + r.little_colorado + r.unexplained_hoover)
    label(at(-111.85, 35.25), 'Grand Canyon springs\nand small rivers', r.canyon_springs + r.paria
          + r.little_colorado + r.unexplained_hoover, 'center', color=WATER)
    end, direction = main_line.join(hoover - 75, -1, r.virgin)
    fill(ribbon(curve(at(-112.9, 37.3), unit(215), end, direction), r.virgin), WATER, 5)
    label(at(-112.85, 37.42), 'Virgin River', r.virgin, 'center', 'bottom', color=WATER)
    pour(main_line.place(hoover - 50), -1, 'storage_mead', 'Drawn from storage,\nLake Mead', (-114.45, 37.35), -80,
         'center', (0, 10), 'bottom')
    offtake(main_line, main_line.place(hoover - 22), -1, 'nevada', 'Las Vegas', (-115.75, 36.35), 180, ha='right',
            gap=(-8, 0))
    evaporate(main_line, main_line.place(hoover - 4), 1, 'evap_mead', 'Evaporation,\nLake Mead', (-113.75, 35.4), -40, gap=(6, -4))

    # Hoover Dam to the border
    evaporate(main_line, (-114.6, 35.05), 1, ['evap_mohave', 'evap_havasu'], 'Evaporation, Lakes\nMohave and Havasu',
              (-113.6, 34.62), -20, gap=(6, 0))
    offtake(main_line, (-114.35, 34.6), -1, 'mwd', 'Los Angeles, San Diego\nColorado River Aqueduct', (-117.0, 34.15), 180,
            ha='left', gap=(-28, 14), va='bottom')
    offtake(main_line, (-114.3, 34.35), 1, 'cap', 'Phoenix and Tucson\nCentral Arizona Project', (-112.0, 33.75), -15)
    offtake(main_line, (-114.4, 34.0), 1, 'crit', 'Colorado River\nIndian Reservation', (-113.35, 33.3), -30)
    offtake(main_line, (-114.6, 33.75), -1, 'palo_verde', 'Palo Verde farms', (-115.6, 33.75), 175, ha='right', gap=(-8, 0))
    offtake(main_line, (-114.55, 33.55), 1, 'unexplained_border', 'Not explained: probably\nplants and the ground',
            (-113.35, 32.85), -20, color=UNKNOWN)
    main_line.grow(main_line.near((-114.55, 33.5)), main_line.near((-114.6, 32.9)),
                   r.evap_lower_dams + r.california_other + r.bill_williams + r.gila)
    offtake(main_line, (-114.55, 33.3), -1, 'coachella', 'Coachella Valley', (-116.1, 33.4), 170, ha='right', gap=(-8, 0))
    offtake(main_line, (-114.5, 33.1), -1, 'imperial', 'IMPERIAL VALLEY', (-115.8, 32.92), 185, ha='right', gap=(-10, 0))
    offtake(main_line, (-114.5, 33.0), 1, 'arizona_other', 'Yuma farms and\nother Arizona users', (-113.0, 32.3), -20)
    offtake(main_line, (-114.72, 32.72), -1, ['mexico_treaty', 'mexico_excess'], 'Mexicali Valley,\nMexico', (-115.7, 32.25), 200,
            ha='right', gap=(-10, 0))
    offtake(main_line, (-114.8, 32.55), 1, 'mexico_bypass', 'Salty drain water to the\nSanta Clara wetland', (-114.3, 31.95), -40, gap=(8, -6))
    border = main_line.near((-114.8, 32.5))
    print('left in the band at the border:', round(main_line.width[border + 2], 3), 'MAF')
    fill(main_line.shape(0, border), WATER, 5)
    label(at(-115.35, 31.45), 'After Mexico, nothing\nis left in the ledger', 0, 'center')

    for lonlat, name, item, ha in (((-109.35, 42.45), 'Green River', 'natural_green', 'left'),
                                   ((-107.6, 40.45), 'Upper Colorado and Gunnison', 'natural_colorado', 'center'),
                                   ((-106.45, 37.95), 'San Juan River', 'natural_san_juan', 'center')):
        label(at(*lonlat), f'{name},\nnatural flow', r[item], ha, color=WATER)
    label(at(-109.75, 37.75), 'Small rivers', r.natural_other + r.unexplained_lees_ferry, color=WATER)

    for i, name in ((ferry, 'Lees Ferry'), (hoover, 'Hoover Dam')):
        a, b = main_line.point(i, main_line.edge(i, 1)), main_line.point(i, main_line.edge(i, -1))
        ax.plot(*zip(a, b), color='white', lw=1.4, zorder=7)
        print(name, round(main_line.width[i], 2))
        middle = (a + b) / 2 + main_line.t[i] * 34e3
        for text, dy, points in ((name, 8e3, 12), (f'{main_line.width[i]:.1f}', -9e3, 18)):
            ax.text(middle[0], middle[1] + dy, text, color='white', fontsize=points, weight='bold',
                    family=SANS, ha='center', va='center', zorder=8)

    ax.text(.05, .955, 'The River That Doesn’t Reach the Sea', transform=ax.transAxes, fontsize=36,
            family=SERIF, weight='bold', color=INK, va='top', zorder=10)
    ax.text(.05, .925, 'The Colorado River, drawn as wide as its water. Each gain and each\n'
            'use, in million acre-feet a year. Average of 2006–2025.', transform=ax.transAxes, fontsize=16, family=SANS, color=INK,
            va='top', linespacing=1.4, zorder=10)

    # Inset: the promise and the river, on the scale of the band.
    x, y = CENTER[0] + .14 * SHEET[0] * SCALE, CENTER[1] - .36 * SHEET[1] * SCALE
    natural = pd.read_csv(HERE / 'output/ledger_by_year.csv').natural_lees_ferry.mean() / 1000
    for k, (name, maf, color) in enumerate((('Promised: 1922 Compact and Mexico', 16.5, '#CDB58F'),
                                            ('The river before any use, 1906–2025', 14.59, STORED),
                                            ('The river before any use, 2006–2025', natural, WATER))):
        fill(box(x, y - k * 46e3, x + maf * KM * 1000, y - k * 46e3 + 18e3), color, 8)
        ax.text(x, y - k * 46e3 + 21e3, f'{name}: {maf:.1f}', fontsize=12.5, family=SANS, color=INK, zorder=9)
    for k, (name, color) in enumerate((('Water in the river', WATER), ('Taken for use', USE), ('Lost to the air', AIR),
                                       ('Drawn from storage, or moved between rivers', STORED), ('Not explained', UNKNOWN))):
        yy = y + 230e3 - k * 24e3
        fill(box(x, yy, x + 26e3, yy + 12e3), color, 8)
        ax.text(x + 34e3, yy + 6e3, name, fontsize=12.5, family=SANS, color=INK, va='center', zorder=9)
    fig.savefig(HERE / 'output/band-draft.png', dpi=120)


if __name__ == '__main__':
    main()
