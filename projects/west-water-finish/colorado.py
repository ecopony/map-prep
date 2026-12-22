"""The River That Doesn't Reach the Sea: the Colorado as a band as wide as its water.

    uv run colorado.py

Unlike the other sheets the base map comes from RustGIS, as an SVG (COLORADO_BASEMAP). The
band, its labels and the numbers come from projects/colorado-ledger, and so does the page:
17 x 22 in, in the projection of page.py. After Minard, 1869.
"""
import os
import sys
import tempfile
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
import shapely.ops
from pyproj import Transformer
from shapely.affinity import translate

import illustrated
from mapprep.vectorcraft import Drawing, dot_d, line_d, paper_texture, path_d

HERE = Path(__file__).resolve().parent
LEDGER = HERE.parent / 'colorado-ledger'
sys.path.append(str(LEDGER))
import page  # noqa: E402

BAND = LEDGER / 'output/band.gpkg'
W, H = page.WIDTH * 72, page.HEIGHT * 72
MAF = 10_000 * 72 / page.METERS_PER_INCH   # points of width for 1 million acre-feet (band.KM)

COLORS = {**illustrated.COLORS, 'Land': '#EFE2C6', 'Water': '#1B5A80', 'Water deep': '#123F5C',
          'Use': '#C0692E', 'Air': '#4C7F95', 'Storage': '#5E9DBF', 'Storage deep': '#3E7A9A', 'Unexplained': '#8D8375',
          'Promise': '#CDB58F', 'State name': '#8A7657', 'Soft ink': '#6A5844', 'Panel': '#F4EAD3',
          'White': '#FFFDF6'}
INK = {'use': 'Use', 'storage': 'Storage', 'unexplained': 'Unexplained'}
TONE = {'ink': 'Ink', 'soft': 'Soft ink', 'water': 'Water deep'}

STATES = {'WYOMING': (-107.3, 43.35), 'UTAH': (-113.2, 39.0), 'NEVADA': (-116.6, 38.7),
          'COLORADO': (-105.35, 38.3), 'NEW MEXICO': (-105.75, 35.45), 'ARIZONA': (-110.9, 34.2),
          'CALIFORNIA': (-117.0, 35.6), 'MEXICO': (-111.6, 30.75)}
# City: side of its name.
CITIES = {'Denver': 'left', 'Salt Lake City': 'below', 'San Diego': 'right', 'Phoenix': 'right',
          'Tucson': 'right', 'Albuquerque': 'right', 'Las Vegas': 'left', 'Mexicali': 'below'}
NOTES = (('HOW TO READ IT', ('The band is the water in the river. It gets wider where',
                             'water comes in and narrower where somebody takes it out.')),
         ('TWO WAYS TO COUNT', ('Above Lees Ferry the band starts as natural flow, the river',
                                'before any use, and most uses are estimates. Below it,',
                                'most uses are measured: water taken minus water returned.',
                                'Small differences from the gauges are part of “Small rivers”',
                                'and “Grand Canyon springs.”')))
PANEL = (752, 1070, 1190, 1552)            # left, top, right, bottom

degrees = Transformer.from_crs(4326, page.CRS, always_xy=True).transform


def to_page(geom):
    return shapely.transform(geom, lambda xy: np.column_stack(page.to_points(xy.T)))


def place(lonlat):
    return page.to_points(degrees(*lonlat))


def halo(d, x, y, s, size, color, weight=3.2, opacity=75, **style):
    """Text on a soft outline in the color of the land, because the relief is below it."""
    ref = d.label(x, y, s, size, 'Land', **style)
    d.props(d.outline(ref, 'Land', weight, join='round'), opacity=opacity, name=f'{s} halo')
    d.label(x, y, s, size, color, **style)


def plume(path, width, solid=.48):
    """A loss to the air: a ribbon as wide as the loss, which breaks up into drops."""
    rng = np.random.default_rng(4)
    pitch = min(2.6, max(width / 2, 1.5))
    rows = max(2, round(width / pitch))
    start = path.length * solid
    out, far = [path_d(shapely.ops.substring(path, 0, start).buffer(width / 2, cap_style='flat'), 0)], start
    while far < path.length:
        s = (far - start) / (path.length - start)
        p, q = path.interpolate(far), path.interpolate(min(far + .5, path.length))
        t = np.array([q.x - p.x, q.y - p.y])
        t = t / (np.hypot(*t) or 1)
        spread = width * (1 + 1.9 * s) + 2.5 * s
        for k in range(rows):
            side = ((k + .5) / rows - .5) * spread + rng.normal(0, .15 + .8 * s)
            along = rng.uniform(-.5, .5) * pitch * (.4 + s)
            r = pitch * (.6 - .28 * s) * rng.uniform(.9, 1.1)
            out.append(dot_d(p.x - t[1] * side + t[0] * along, p.y + t[0] * side + t[1] * along, r))
        far += pitch * (.8 + .7 * s)
    return ''.join(out)


def amount(v):
    return '0' if v == 0 else f'{np.floor(v * 100 + .5 + 1e-6) / 100:.2f}'


def draw_labels(d, labels):
    for t in labels.itertuples():
        big = t.text == 'IMPERIAL VALLEY'
        size, number, lead = (17, 25, 25) if big else (13, 17, 17)
        lines = t.text.split('\n')
        x, y = t.geometry.x, t.geometry.y
        tall = len(lines) * 15 + lead
        top = y - {'center': tall / 2, 'top': 0, 'bottom': tall}[t.va]
        style = {'justify': t.ha}
        for i, s in enumerate(lines):
            halo(d, x, top + 12 + 15 * i, s, size, TONE[t.tone], style='SemiBold' if big else 'Medium',
                 **style)
        halo(d, x, top + 12 + 15 * (len(lines) - 1) + lead, amount(t.maf), number, TONE[t.tone],
             style='Bold', **style)


def draw_places(d):
    for name, lonlat in STATES.items():
        x, y = place(lonlat)
        ref = d.label(x, y, name, 14, 'State name', style='Medium', justify='center', tracking=320)
        d.props(ref, opacity=80, name=name)
    cities = gpd.read_file(LEDGER / 'output/basemap.gpkg', layer='cities').set_index('name').geometry
    for name, side in CITIES.items():
        x, y = page.to_points((cities[name].x, cities[name].y))
        dx, dy, justify = {'left': (-7, 4, 'right'), 'right': (7, 4, 'left'), 'above': (0, -7, 'center'),
                           'below': (0, 15, 'center')}[side]
        halo(d, x + dx, y + dy, name, 13, 'Ink', font='Baskerville', style='Italic', justify=justify)


def rect(x0, y0, x1, y1):
    return path_d(shapely.box(x0, y0, x1, y1), 0)


def heading(d, x, y, s):
    d.label(x, y, s, 11.5, 'Ink', style='Bold', tracking=110)


def draw_key(d, x, y):
    d.label(x, y, 'Each sample is as wide as 1 million acre-feet a year.', 11.5, 'Ink')
    rows = (('Water in the river', 'Water'), ('Taken for use', 'Use'), ('Lost to the air', 'Air'),
            ('Drawn from storage, or moved between rivers', 'Storage'),
            ('Not explained by the records', 'Unexplained'))
    for i, (name, color) in enumerate(rows):
        yy = y + 20 + i * 18
        if color == 'Air':
            d.shape(plume(shapely.LineString([(x, yy), (x + 42, yy)]), MAF), 'Key air', 'Air')
        else:
            d.shape(rect(x, yy - MAF / 2, x + 44, yy + MAF / 2), f'Key {name}', color)
        d.label(x + 58, yy + 4.3, name, 12.5, style='Medium')


def draw_promise(d, x, y, wide):
    heading(d, x, y, 'PROMISED AND REAL')
    rows = (('Promised to seven states (1922) and Mexico (1944)', 16.5, 'Promise'),
            ('The river before any use, average of 1906–2025', 14.6, 'Water'),
            ('The river before any use, average of 2006–2025', 12.7, 'Water'))
    for i, (name, maf, color) in enumerate(rows):
        yy = y + 19 + i * 33
        d.label(x, yy, name, 11.5)
        d.shape(rect(x, yy + 5, x + (wide - 36) * maf / 16.5, yy + 5 + MAF), name, color)
        d.label(x + (wide - 36) * maf / 16.5 + 6, yy + 15, f'{maf:.1f}', 13, style='Bold')


def draw_storage(d, x, y, wide, tall):
    """The two lakes as areas, one on the other: what paid for the difference."""
    s = pd.read_csv(LEDGER / 'output/storage.csv')
    heading(d, x, y, 'WATER IN LAKE POWELL AND LAKE MEAD')
    d.label(x, y + 15, 'Million acre-feet on the first day of each month, 2006 to January 2026', 11.5)
    top, base, left, right = y + 34, y + 34 + tall, x + 22, x + wide - 34
    px = np.linspace(left, right, len(s))
    total = (s.powell + s.mead).to_numpy()
    unit = tall / 30

    def area(lo, hi):
        ring = [*zip(px, base - lo * unit), *zip(px[::-1], base - hi[::-1] * unit)]
        return path_d(shapely.Polygon(ring), 0)

    for v in (10, 20, 30):
        d.props(d.stroke(f'M{left} {base - v * unit}L{right} {base - v * unit}', f'{v}', 'Soft ink', .4),
                opacity=45)
    for v in (0, 10, 20, 30):
        d.label(left - 5, base - v * unit + 3.5, str(v), 10, 'Soft ink', justify='right')
    d.shape(area(np.zeros(len(s)), s.mead.to_numpy()), 'Lake Mead', 'Storage deep')
    d.shape(area(s.mead.to_numpy(), total), 'Lake Powell', 'Storage')
    d.label(left + 12, base - 9, 'Lake Mead', 12, 'White', style='SemiBold')
    d.label(left + 12, base - s.mead[6] * unit - 9, 'Lake Powell', 12, 'Ink', style='SemiBold')
    for year in (2006, 2010, 2015, 2020, 2026):
        i = (year - 2006) * 12
        d.stroke(f'M{px[i]:.1f} {base}v4', f'{year}', 'Soft ink', .6)
        d.label(px[i], base + 14, str(year), 10, 'Soft ink', justify='center')
    d.label(right + 5, base - total[-1] * unit + 4.5, f'{total[-1]:.1f}', 13, style='Bold')
    d.label(left + 2, base - total[0] * unit - 5, f'{total[0]:.1f}', 13, style='Bold')


def draw_panel(d):
    x0, y0, x1, y1 = PANEL
    g = shapely.box(*PANEL)
    d.shadow(translate(g, 2.5, 3.2), 'Panel shadow', 18)
    d.props(d.shape(path_d(g), 'Panel', 'Panel'), opacity=94)
    d.stroke(path_d(g.buffer(-5, join_style='mitre')), 'Panel rule', 'Soft ink', .7)
    x, wide = x0 + 22, x1 - x0 - 44
    draw_key(d, x, y0 + 30)
    draw_promise(d, x, y0 + 156, wide)
    draw_storage(d, x, y0 + 288, wide, 82)
    credit = ('Water: U.S. Bureau of Reclamation use reports (2006–2025, draft), natural flow and storage;',
              'U.S. Geological Survey gauges. Rivers: HydroRIVERS. Relief: Copernicus DEM.',
              'Base map: Natural Earth. After Charles Joseph Minard, 1869. Map by Edward Copony.')
    for i, s in enumerate(credit):
        d.label(x, y1 - 39 + i * 11, s, 8.6, 'Soft ink')


def draw(stem):
    base_map = os.environ.get('COLORADO_BASEMAP')
    if not base_map or not Path(base_map).exists():
        raise SystemExit('Set COLORADO_BASEMAP to the SVG that RustGIS exports.')
    read = {}
    for name in ('band', 'ribbons', 'air', 'gauges', 'labels'):
        read[name] = gpd.read_file(BAND, layer=name)
        read[name]['geometry'] = to_page(read[name].geometry.values)
    main = read['band'].name == 'Colorado'
    # A close rounds the inside of the bends, where the band is wider than the bend.
    read['band'].loc[main, 'geometry'] = read['band'][main].buffer(14).buffer(-14)
    river = shapely.union_all(read['band'].geometry.values).buffer(3).buffer(-3).simplify(.05)
    d = Drawing('The River That Doesn’t Reach the Sea', W, H, COLORS)

    d.layer('Base map (RustGIS)')
    d.image(Path(base_map).expanduser(), 'Base map')
    d.layer('Places')
    draw_places(d)

    d.layer('Ribbons')
    for r in read['ribbons'].sort_values('maf').itertuples():
        for drop, opacity in ((3, 12), (1.5, 16)):
            d.shadow(translate(r.geometry, drop * .75, drop), 'Ribbon shadow', opacity)
        d.shape(path_d(r.geometry.simplify(.05), 0), f'{r.name}, {r.maf:.2f}', INK[r.kind])
    for r in read['air'].itertuples():
        d.shape(plume(r.geometry, r.maf * MAF), f'{r.name}, {r.maf:.2f}', 'Air')

    d.layer('River')
    for drop, opacity in ((6, 10), (3.6, 14), (1.8, 20)):
        d.shadow(translate(river, drop * .75, drop), 'River shadow', opacity)
    d.shape(path_d(river, 0), 'Colorado River', 'Water')
    d.props(d.shape(path_d(river.difference(translate(river, -1.1, -1.4)), 0), 'River edge', 'Water deep'),
            opacity=70)

    d.layer('Gauges')
    for g in read['gauges'].itertuples():
        d.stroke(line_d(g.geometry), g.name, 'White', 1.4)

    d.layer('Labels')
    draw_labels(d, read['labels'])
    for g in read['gauges'].itertuples():
        x, y = g.geometry.centroid.x, g.geometry.centroid.y
        dx, dy = {'Lees Ferry': (-24, 24), 'Hoover Dam': (-10, 30)}[g.name]
        d.label(x + dx, y + dy, g.name, 12, 'White', style='SemiBold', justify='center')
        d.label(x + dx, y + dy + 19, f'{g.maf:.1f}', 19, 'White', style='Bold', justify='center')

    d.layer('Title')
    for y, words in ((112, 'THE RIVER THAT'), (170, 'DOESN’T REACH THE SEA')):
        illustrated.lettering(d, 60, y, words, 58, 'Blue', 'left', 'Phosphate', 'Inline')
    for i, s in enumerate(('The Colorado River, drawn as wide as its water. Each gain and each',
                           'use is in million acre-feet a year, the average of 2006–2025.')):
        halo(d, 62, 204 + i * 22, s, 17, 'Ink', style='Medium')

    y = 392
    for title, lines in NOTES:
        halo(d, 62, y, title, 11.5, 'Ink', style='Bold', tracking=110)
        for i, s in enumerate(lines):
            halo(d, 62, y + 17 + i * 15, s, 12.5, 'Ink', style='Medium')
        y += 17 + len(lines) * 15 + 12

    d.layer('Panel')
    draw_panel(d)

    d.layer('Paper')
    with tempfile.TemporaryDirectory() as folder:
        paper = Path(folder) / 'paper.jpg'
        paper_texture(paper, W, H)
        d.texture(paper)
        d.save(stem)


if __name__ == '__main__':
    draw(HERE / 'output/colorado-illustrated')
