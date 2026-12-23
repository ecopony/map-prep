"""Uphill Toward Money: the Central Arizona Project as a wall as high as its water.

    uv run uphill.py [--flat] [--print FOLDER]

The page, the relief, the water level and the deliveries come from
projects/central-arizona-project; run its main.py and relief.py first. Rivers, lakes and
borders come from the base map of map 6 (COLORADO_CONTEXT, basemap.gpkg). 17 x 22 in.
The wall has light and folds; --flat makes it one flat blue, in files of its own.
--print also writes a PNG at 300 dpi and a PDF to FOLDER; they are too large for git.
"""
import argparse
import importlib.util
import os
import subprocess
import tempfile
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from PIL import Image
from pyproj import Transformer
from shapely.affinity import translate

import illustrated
from mapprep.vectorcraft import DEFAULT_CLI, Drawing, line_d, paper_texture, path_d

HERE = Path(__file__).resolve().parent
CAP = HERE.parent / 'central-arizona-project'
# colorado.py also imports a module with the name `page`, so load this one by its path.
_spec = importlib.util.spec_from_file_location('cap_page', CAP / 'page.py')
page = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(page)

W, H = page.WIDTH * 72, page.HEIGHT * 72
MAF = 20                               # points of width for 1 million acre-feet a year
FOOT = page.FOOT_UP
LAKE = 448                             # feet, as in main.py

# Relief: flat ground, shade, light. Names that charcoal shares keep one color, such as the water.
RELIEF = {'charcoal': ('#38393a', '#101011', '#8b8c8e'), 'tan': ('#CDB297', '#74533F', '#F3E6D4')}
CHARCOAL = {'Ground': '#38393a', 'Ink': '#F4F4F2', 'Soft ink': '#B9BABB', 'Faint': '#77797B',
            'State name': '#D2D3D3', 'Water': '#A9E0F4', 'Wall': '#2F7FA3', 'Wall line': '#7FC0DA',
            'River': '#5F7F8D', 'Border': '#9A9B9D', 'Shadow': '#000000', 'Panel': '#222324',
            'Soft shadow': '#000000', 'Line': '#1B1C1D', 'On wall': '#F4F4F2', 'Number': '#A9E0F4',
            'Title': '#A9E0F4', 'Star': '#A9E0F4', 'Star edge': '#A9E0F4', 'Ray dark': '#000000',
            'Ray light': '#F4F4F2'}
# Sand with a little pink: the user wants no yellow paper after map 6, and rejected dark browns.
TAN = {**CHARCOAL, 'Ground': '#CDB297', 'Ink': '#2A201B', 'Soft ink': '#5E4A3B', 'Faint': '#B9977A',
       'State name': '#20150F', 'River': '#3F7C98', 'Border': '#6E5646', 'Shadow': '#3A2416',
       'Panel': '#F1E6D7', 'Soft shadow': '#5A3E2B', 'Line': '#FBF3E7', 'Number': '#17506E',
       'Title': '#1D6186', 'Star': '#C8632B', 'Star edge': '#FFF6E6', 'Ray dark': '#A5482A',
       'Ray light': '#FFF3DC'}
LOOKS = {'charcoal': CHARCOAL, 'tan': TAN}
COLORS = dict(CHARCOAL)
LOOK = {'name': 'charcoal'}


def use(look):
    """Choose the colors of the sheet, before draw()."""
    COLORS.update(LOOKS[look])
    LOOK['name'] = look



degrees = Transformer.from_crs(4326, page.CRS, always_xy=True).transform
CITIES = {'Phoenix': (-112.07, 33.45), 'Tucson': (-110.97, 32.22), 'Yuma': (-114.62, 32.69)}
STATES = {'ARIZONA': (-110.75, 34.95), 'NEW MEXICO': (-107.9, 34.6), 'CALIFORNIA': (-115.35, 33.62),
          'MEXICO': (-112.78, 31.42)}
CREDIT = ('Aqueduct: U.S. Bureau of Reclamation. Plants, lifts and water delivered in 2018 and 2025:',
          'Central Arizona Project. The place where each user takes its water is estimated. Rivers:',
          'HydroRIVERS, Lehner & Grill (2013), hydrosheds.org. Relief: produced using Copernicus',
          'WorldDEM-90 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided',
          'under COPERNICUS by the European Union and ESA; all rights reserved. Borders: Natural',
          'Earth. Electricity of homes: U.S. Energy Information Administration. Map by Edward Copony.')


def to_page(geom):
    return shapely.transform(geom, page.to_points)


def place(lonlat):
    return page.to_points([degrees(*lonlat)])[0]


def halo(d, x, y, s, size, color='Ink', weight=3.4, opacity=70, **style):
    ref = d.label(x, y, s, size, 'Ground', **style)
    d.props(d.outline(ref, 'Ground', weight, join='round'), opacity=opacity, name=f'{s} halo')
    d.label(x, y, s, size, color, **style)


def ground_picture(path):
    """The gray relief in the colors of the sheet."""
    relief = Image.open(CAP / 'output/relief.png')
    if relief.info.get('page') != page.STAMP:
        raise SystemExit('relief.png is for another page. Run relief.py again.')
    shade = (np.asarray(relief, np.float32) - 127.5) / 255
    rgb = [np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)], np.float32)
           for c in RELIEF[LOOK['name']]]
    down = np.clip(-shade / .26, 0, 1)[..., None]
    up = np.clip(shade / .11, 0, 1)[..., None]
    Image.fromarray(np.uint8(rgb[0] + (rgb[1] - rgb[0]) * down + (rgb[2] - rgb[0]) * up)).save(
        path, quality=93)


# ---------- the wall ----------
def read_wall():
    line = pd.read_csv(CAP / 'output/profile.csv')
    plants = pd.read_csv(CAP / 'output/plants.csv').dropna(subset='number').reset_index(drop=True)
    foot = page.to_points(line[['x', 'y']].to_numpy())
    return line, plants, foot


def quads(foot, up):
    a, b = np.arange(len(foot) - 1), np.arange(1, len(foot))
    top = foot - np.column_stack((np.zeros(len(foot)), up))
    rings = np.stack((foot[a], foot[b], top[b], top[a], foot[a]), 1)
    return shapely.union_all(shapely.buffer(shapely.polygons(rings), .05))


def build_wall():
    """The wall, the band on its top edge, and the page position of each plant's step."""
    line, plants, foot = read_wall()
    number = line.plant_number.to_numpy()
    wall, band, steps = [], [], []
    for p in plants.itertuples():
        on = np.flatnonzero(number == p.number)
        on = np.r_[on, min(on[-1] + 1, len(line) - 1)]
        level = line.level_ft.to_numpy()[on].copy()
        level[-1] = level[-2]
        up = (level - LAKE) * FOOT
        wall.append(quads(foot[on], up))
        thick = p.water_af / 1e6 * MAF
        top = foot[on] - np.column_stack((np.zeros(len(on)), up))
        keep = np.r_[True, np.hypot(*np.diff(top, axis=0).T) > .01]
        edge = shapely.LineString(top[keep]).simplify(.15)
        # The band hangs from the top edge, so its upper side is the true height.
        band.append(translate(edge, 0, thick / 2).buffer(thick / 2, cap_style='flat'))
        x, base = foot[on[0]]
        low = max((p.level_before_ft - LAKE) * FOOT - thick, 0)
        band.append(shapely.box(x - thick / 2, top[0, 1], x + thick / 2, base - low))
        steps.append((x, top[0, 1], thick))
    return shapely.union_all(wall), shapely.union_all(band).buffer(.6).buffer(-.6), steps, plants


def wall_picture(path, ppi=300, smooth=3.0):
    """The wall with light from the left: a clear picture the size of the sheet.

    Each face takes its light from the direction of the canal, evened out over `smooth` miles,
    and gets darker toward the ground. Far parts are drawn first, so near folds hide them.
    """
    line, _, foot = read_wall()
    k = ppi / 72
    mile = line.mile.to_numpy()
    across, depth = foot[:, 0], -foot[:, 1] / page.TILT
    even = np.arange(mile[0], mile[-1], .1)
    size = int(smooth / .1)
    bell = np.exp(-.5 * (np.arange(-3 * size, 3 * size + 1) / size) ** 2)

    def slope(v):
        v = np.gradient(np.interp(even, mile, v))
        v = np.convolve(np.pad(v, 3 * size, 'edge'), bell / bell.sum(), 'valid')
        return np.interp(mile, even, v)
    tx, td = slope(across), slope(depth)
    length = np.hypot(tx, td)
    # The normal of the side that the reader sees, against a light from the left and the front.
    side = np.where(tx >= 0, 1, -1)
    light = (side * td * -.8 + np.abs(tx) * .6) / length
    face = np.clip(.95 + .21 * (light - .6), .75, 1.12)   # more than this hides the steps
    top = foot[:, 1] - (line.level_ft.to_numpy() - LAKE) * FOOT

    w, h = int(W * k), int(H * k)
    out = np.zeros((h, w, 4), np.float32)
    color = np.array([int(COLORS['Wall'][i:i + 2], 16) for i in (1, 3, 5)], np.float32)
    for i in np.argsort(foot[:-1, 1] + foot[1:, 1]):
        a, b = across[i] * k, across[i + 1] * k
        if a == b:
            continue
        lo, hi = min(a, b), max(a, b)
        for c in range(max(int(lo), 0), min(int(np.ceil(hi)) + 1, w)):
            f = np.clip((c - a) / (b - a), 0, 1)
            y0 = (top[i] + (top[i + 1] - top[i]) * f) * k
            y1 = (foot[i, 1] + (foot[i + 1, 1] - foot[i, 1]) * f) * k
            rows = np.arange(max(int(round(y0)), 0), min(int(round(y1)), h))
            if not len(rows):
                continue
            up = (y1 - rows) / k                       # points above the ground
            share = up / max((y1 - y0) / k, 1)
            tone = (face[i] + (face[i + 1] - face[i]) * f) * (.74 + .40 * share)
            tone *= 1 - .30 * np.exp(-up / 14)         # little light reaches the foot
            out[rows, c, :3] = np.clip(color * tone[:, None], 0, 255)
            out[rows, c, 3] = 255
    Image.fromarray(np.uint8(out)).save(path)


def heights(wall):
    """Lines of equal height on the wall, in feet above the sea."""
    line, _, foot = read_wall()
    level = line.level_ft.to_numpy()
    out = {}
    for feet in (1000, 1500, 2000, 2500):
        on = level > feet
        up = np.column_stack((np.zeros(on.sum()), np.full(on.sum(), (feet - LAKE) * FOOT)))
        out[feet] = shapely.LineString(foot[on] - up).simplify(.2)
    return out


# ---------- type ----------
def draw_plants(d, steps, plants):
    def lift(p):
        return f'+{5 * round(p.lift_ft / 5)} ft'

    last_y = steps[-1][1] - 34
    for i, ((x, y, thick), p) in enumerate(zip(steps, plants.itertuples())):
        if i == 0:
            halo(d, x - 24, y + 22, p.plant, 23, style='SemiBold', justify='right')
            halo(d, x - 24, y + 49, lift(p), 25, 'Number', style='Bold', justify='right')
        elif i < 5:
            dx, dy = {1: (-20, -26), 2: (-20, -22), 3: (-26, 6), 4: (-14, -24)}[i]
            halo(d, x + dx, y + dy, p.plant, 15, style='Medium', justify='right')
            halo(d, x + dx, y + dy + 18, lift(p), 16, 'Number', style='Bold', justify='right')
        else:
            ty = last_y + (len(steps) - 1 - i) * 25
            tx = steps[5][0] - 78 + (i - 5) * 13
            d.props(d.stroke(f'M{tx + 7:.1f} {ty - 5:.1f}L{x:.1f} {y:.1f}', f'To {p.plant}',
                             'Soft ink', .7), opacity=80)
            halo(d, tx, ty, lift(p), 15.5, 'Number', style='Bold', justify='right')
            halo(d, tx - 62, ty, p.plant, 15, style='Medium', justify='right')


def draw_places(d):
    for name, lonlat in STATES.items():
        x, y = place(lonlat)
        tan = LOOK['name'] == 'tan'                # dark letters: bolder, on a weaker shadow
        style = dict(style='SemiBold' if tan else 'Medium', justify='center', tracking=620)
        # The name floats above the land: the light of the wall, and a soft edge in 4 steps.
        for weight, opacity in ((6.5, 9), (4.6, 11), (2.8, 14), (1.2, 17)):
            ref = d.label(x + 5, y + 6.5, name, 16, 'Shadow', **style)
            if tan:
                weight, opacity = weight * 1.3, opacity * .3
            d.multiply(d.outline(ref, 'Shadow', weight, join='round'), opacity)
        d.label(x, y, name, 16, 'State name', **style)


def draw_rays(d):
    """The flag of Arizona in gray: 13 rays above Phoenix. The blue wall is its lower half."""
    x, y = place(CITIES['Phoenix'])
    far = 2 * H
    turn = np.radians(np.linspace(180, 360, 14))
    for i, (a, b) in enumerate(zip(turn[:-1], turn[1:])):
        ray = shapely.Polygon([(x, y), (x + far * np.cos(a), y + far * np.sin(a)),
                               (x + far * np.cos(b), y + far * np.sin(b))])
        ray = ray.intersection(shapely.box(0, 0, W, H))
        strong = {'charcoal': (13, 6.5), 'tan': (15, 24)}[LOOK['name']]
        color, opacity = ('Ray dark', strong[0]) if i % 2 == 0 else ('Ray light', strong[1])   # 7 red, 6 gold on the flag
        d.props(d.shape(path_d(ray, 0), f'Ray {i + 1}', color), opacity=opacity)


def star(x, y, r):
    turn = np.radians(np.arange(10) * 36 - 90)
    size = np.where(np.arange(10) % 2 == 0, r, r * .382)
    return shapely.Polygon(np.column_stack((x + size * np.cos(turn), y + size * np.sin(turn))))


def draw_cities(d, flag=False):
    """Above the wall: Tucson is behind it."""
    for name, lonlat in CITIES.items():
        x, y = place(lonlat)
        if flag and name == 'Phoenix':
            ref = d.shape(path_d(star(x, y, 13), 0), 'Star', 'Star')
            if LOOK['name'] != 'charcoal':
                d.outline(ref, 'Star edge', 1.1, join='miter')
        else:
            d.dot(x, y, 4, name, 'On wall' if name == 'Tucson' else 'Ink', 'Ground', 1)
        dx, dy, justify = {'Phoenix': (10, 14, 'left'), 'Tucson': (-10, 5, 'right'),
                           'Yuma': (-10, 6, 'right')}[name]
        if flag and name == 'Phoenix':
            dx, dy = 16, 17
        style = dict(font='Baskerville', style='Italic', justify=justify)
        if name == 'Tucson' or (name == 'Phoenix' and LOOK['name'] == 'tan'):   # wall or shadow
            d.label(x + dx, y + dy, name, 19, 'On wall', **style)
        else:
            halo(d, x + dx, y + dy, name, 19, **style)


def draw_north(d, x, y, long=58):
    """A plain arrow to the north. In this view north is to the left and a little up."""
    strong = 65 if LOOK['name'] == 'charcoal' else 90
    b = np.radians(page.VIEW)
    way = np.array([-np.sin(b), -page.TILT * np.cos(b)])
    way /= np.hypot(*way)
    side = np.array([-way[1], way[0]])
    tail, tip = np.array([x, y]) - way * long / 2, np.array([x, y]) + way * long / 2
    d.props(d.stroke('M{:.1f} {:.1f}L{:.1f} {:.1f}'.format(*tail, *tip), 'North', 'Soft ink', 1.1),
            opacity=strong)
    barbs = [tip - way * 9 + side * 4.5, tip, tip - way * 9 - side * 4.5]
    d.props(d.stroke(line_d(shapely.LineString(barbs)), 'North head', 'Soft ink', 1.1), opacity=strong)
    at = tip + way * 13
    d.props(d.label(at[0], at[1] + 5, 'N', 14, 'Soft ink', style='Medium', justify='center'),
            opacity=strong + 10)


def small_map(d, x0, y0, wide):
    """The states with north up, the aqueduct, and a clear box over the ground of the page."""
    left, right, low, top = -190000, 1110000, 3270000, 4210000
    scale = wide / (right - left)

    def small(xy):
        xy = np.asarray(xy, float)
        return np.column_stack((x0 + (xy[:, 0] - left) * scale, y0 + (top - xy[:, 1]) * scale))
    states = gpd.read_file(gpd_file(), layer='states').to_crs(page.CRS)
    window = shapely.box(left, low, right, top)
    phoenix = shapely.Point(degrees(*CITIES['Phoenix']))
    for state in states.itertuples():
        g = state.geometry.intersection(window)
        if g.is_empty:
            continue
        ref = d.shape(path_d(shapely.transform(g, small).simplify(.1), 0), state.name,
                      'Faint' if g.contains(phoenix) else 'Ground')
        d.outline(ref, 'Panel', .8, join='round')
    line, _, _ = read_wall()
    route = shapely.LineString(small(line[['x', 'y']].drop_duplicates().to_numpy())).simplify(.2)
    d.stroke(line_d(route), 'Aqueduct', 'Number', 2)
    x, y = small([degrees(-111.65, 35.05)])[0]
    d.props(d.label(x, y + 4, 'AZ', 12, 'Ink', style='Medium', justify='center', tracking=120),
            opacity=65)
    corners = shapely.Polygon(small(page.to_ground([(0, 0), (W, 0), (W, H), (0, H)])))
    d.props(d.shape(path_d(corners, 0), 'Area of the sheet', 'Ink'), opacity=13)
    d.props(d.stroke(path_d(corners, 0), 'Edge of the sheet', 'Ink', .9), opacity=70)


def draw_borders(d, frame):
    """Dash and dot on a soft wide band. A line that two states share is drawn once."""
    def lines(layer):
        g = gpd.read_file(gpd_file(), layer=layer).to_crs(page.CRS).geometry
        g = [shapely.boundary(s) if 'Poly' in s.geom_type else s for s in g]
        return shapely.union_all(shapely.intersection(to_page(np.array(g)), frame))
    border = lines('border')
    states = lines('states').difference(border.buffer(1.5))
    names = shapely.box(640, 425, 1048, 640)       # the plant names and their lines
    for g, name, weight, dash, strong in (
            (states.difference(names), 'State lines', 1.1, [11, 4.5, 0, 4.5], 85),
            (states.intersection(names), 'State line behind names', 1.1, [11, 4.5, 0, 4.5], 32),
            (border, 'Border with Mexico', 1.5, [15, 5, 0, 5, 0, 5], 85)):
        if 'Multi' in g.geom_type:
            g = shapely.line_merge(g)
        d.props(d.stroke(line_d(g.simplify(.15)), f'{name}, band', 'Border', 6),
                opacity=13 * strong / 85)
        ref = d.stroke(line_d(g.simplify(.15)), name, 'Border', weight)
        d.cmd('stroke.set', ids=[ref], dash=dash)
        d.props(ref, opacity=strong)


def gpd_file():
    path = os.environ.get('COLORADO_CONTEXT')
    if not path or not Path(path).exists():
        raise SystemExit('Set COLORADO_CONTEXT to basemap.gpkg of projects/colorado-ledger.')
    return path


def heading(d, x, y, s):
    d.label(x, y, s, 13, 'Ink', style='Bold', tracking=90)


def draw_panel(d, x0, y0, x1, y1, water='band'):
    g = shapely.box(x0, y0, x1, y1)
    d.props(d.shape(path_d(g), 'Panel', 'Panel'), opacity=88)
    x, y = x0 + 22, y0 + 32
    heading(d, x, y, 'HOW TO READ IT')
    for i, s in enumerate(('The wall is as high as the water is above Lake',
                           'Havasu. It is drawn about 200 times too high.',
                           'Each step up is a pumping plant. Between the',
                           'plants the water runs slowly down.')):
        d.label(x, y + 21 + i * 17, s, 13.5)
    y += 21 + 4 * 17 + 12
    d.shape(path_d(shapely.box(x, y - MAF / 2, x + 44, y + MAF / 2), 0), 'Key band', 'Water')
    d.label(x + 58, y - 3, f'The {water} is the water still in the canal.', 13.5)
    d.label(x + 58, y + 14, 'This wide: 1 million acre-feet a year.', 13.5)
    y += 48
    heading(d, x, y, 'WHAT IT TAKES')
    for i, s in enumerate(('The 14 lifts add up to 2,906 feet. The 14th, Snyder',
                           'Hill, is on a branch to the city of Tucson. In 2013',
                           'the project needed 2.8 million megawatt-hours: more',
                           'than 200,000 Arizona homes use in a year.')):
        d.label(x, y + 21 + i * 17, s, 13.5)
    small_map(d, x1 - 22 - 172, y0 + 24, 172)
    for i, s in enumerate(CREDIT):
        d.label(x, y1 - 76 + i * 12.4, s, 10, 'Soft ink')


def draw_water(d, steps):
    """The water that is left, on the wall below the band."""
    notes = ((steps[0][0] + 28, steps[0][1] + 64, '1.48', 'million acre-feet'),
             (steps[4][0] + 26, steps[4][1] + 56, '1.01', 'past Phoenix'),
             (steps[6][0] + 14, steps[6][1] + 76, '0.23', 'past the farms'),
             (steps[6][0] + 14, steps[6][1] + 94, '', 'of Pinal County'),
             (steps[12][0] + 5, steps[12][1] + 72, '0.04', 'to the'),
             (steps[12][0] + 5, steps[12][1] + 88, '', 'end'))
    for x, y, number, words in notes:
        if number:
            d.label(x, y, number, 21, 'On wall', style='Bold')
        d.label(x, y + 18, words, 13.5, 'On wall', style='Medium')


def draw_land(d):
    """Borders, rivers and lakes."""
    frame = shapely.box(0, 0, W, H)
    draw_borders(d, frame)
    g = to_page(gpd.read_file(gpd_file(), layer='rivers').to_crs(page.CRS).geometry.values)
    g = shapely.union_all(shapely.intersection(g, frame)).simplify(.15)
    d.props(d.stroke(line_d(g), 'Rivers', 'River', 1.3), opacity=90)
    lakes = shapely.union_all(to_page(gpd.read_file(gpd_file(), layer='lakes')
                                      .to_crs(page.CRS).geometry.values)).intersection(frame)
    d.shape(path_d(lakes, 1), 'Lakes', 'River')


def draw(stem, folded=True, scene=None, model=None, flag=False):
    """scene: a render of uphill_3d.py in place of the relief, the wall and the band.
    model: a render with only the wall, the band and their shadow, on the relief of this sheet.
    """
    solid = scene or model
    wall, band, steps, plants = build_wall()
    frame = shapely.box(0, 0, W, H)
    d = Drawing('Uphill Toward Money', W, H, COLORS)
    with tempfile.TemporaryDirectory() as folder:
        picture, paper = Path(folder) / 'ground.jpg', Path(folder) / 'paper.jpg'
        d.layer('Relief')
        d.background('Ground')
        if scene:
            d.image(scene, 'Render')
        else:
            ground_picture(picture)
            d.image(picture, 'Relief')
            if flag:
                d.layer('Rays')
                draw_rays(d)
            d.layer('Water and borders')
            draw_land(d)

        d.layer('Places')
        draw_places(d)
        draw_north(d, 584, 1536)

        d.layer('Wall')
        _, _, base = read_wall()
        if model:
            d.image(model, 'Wall, water and shadow')
        if not solid:
            foot = shapely.union_all([wall]).intersection(frame)
            shadows = (((20, 15, 8), (14, 10.5, 10), (9, 7, 14), (5, 4, 18), (2.5, 2, 24)) if folded
                       else ((9, 7, 14), (5, 4, 20), (2.5, 2, 26)))
            for dx, dy, opacity in shadows:
                d.shadow(translate(foot, dx, dy), 'Wall shadow', opacity)
            if folded:
                d.shape(path_d(wall.buffer(-.4), 0), 'Wall', 'Wall')
                shaded = Path(folder) / 'wall.png'
                wall_picture(shaded)
                d.image(shaded, 'Light on the wall')
            else:
                d.props(d.shape(path_d(wall, 0), 'Wall', 'Wall'), opacity=86)
        for feet, line in heights(wall).items():
            line = line.difference(band) if solid else line     # the render has the band
            d.props(d.stroke(line_d(line), f'{feet:,} feet', 'Wall line', .8), opacity=55)
        if not solid:
            d.stroke(line_d(shapely.LineString(base).simplify(.1)), 'Aqueduct on the ground', 'Ink', 1.1)
            d.shadow(translate(band, 1.5, 4), 'Band shadow', 34)
            d.shape(path_d(band, 0), 'Water in the canal', 'Water')

        d.layer('Labels')
        draw_plants(d, steps, plants)
        draw_water(d, steps)
        draw_cities(d, flag)
        end_x, end_y = base[-1]
        last = pd.read_csv(CAP / 'output/profile.csv').level_ft.iloc[-1]
        halo(d, end_x + 8, end_y - (last - LAKE) * FOOT + 2, f'{5 * round(last / 5):,.0f} ft', 19,
             'Number', style='Bold')
        x, y = base[0]
        halo(d, x + 4, y + 26, 'Lake Havasu, on the Colorado River', 16, style='SemiBold')
        halo(d, x + 4, y + 45, '450 ft above the sea', 14, 'Number', style='Bold')
        for feet in (1000, 1500, 2000, 2500):
            top = end_y - (feet - LAKE) * FOOT
            halo(d, end_x + 8, top + 4, f'{feet:,}', 12, 'Soft ink')

        d.layer('Title')
        illustrated.lettering(d, 60, 116, 'UPHILL TOWARD MONEY', 62, 'Title', 'left',
                              'Phosphate', 'Inline')
        for i, s in enumerate((
                'The Central Arizona Project takes water from the Colorado River and lifts it over the',
                'desert to Phoenix, Tucson and the farms between them, along 336 miles of canal.')):
            halo(d, 62, 156 + i * 24, s, 18, style='Medium')
        halo(d, 62, 226, '“Water flows uphill toward money.”', 21, 'Number', font='Baskerville',
             style='Italic')
        halo(d, 62, 246, 'A saying in the West', 13, 'Soft ink')

        d.layer('Panel')
        draw_panel(d, 632, 1178, 1184, 1548, 'pipe' if solid else 'band')
        for i, s in enumerate(('Water delivered in 2018, before the', 'cuts on the Colorado: 1.48 million',
                               'acre-feet. In 2025: 0.87 million.')):
            halo(d, 62, 1492 + i * 19, s, 15, style='Medium')

        d.layer('Paper')
        paper_texture(paper, W, H, strength=4)
        d.texture(paper)
        d.save(stem)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--print', dest='folder', type=Path, help='write the print files here')
    ap.add_argument('--flat', action='store_true', help='the wall in one flat blue')
    ap.add_argument('--flag', action='store_true', help='13 gray rays and a star, after the flag')
    args = ap.parse_args()
    name = 'uphill' + '-flat' * args.flat + '-flag' * args.flag
    stem = HERE / f'output/{name}-illustrated'
    draw(stem, folded=not args.flat, flag=args.flag)
    if args.folder:
        cli = os.environ.get('VECTORCRAFT_CLI') or DEFAULT_CLI
        for kind in ('png', 'pdf'):
            subprocess.run([cli, 'run', '--in', f'{stem}.vectorcraft', '--export',
                            str(args.folder.expanduser() / f'{name}-print.{kind}'), '--ppi', '300'],
                           check=True)
