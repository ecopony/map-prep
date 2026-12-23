"""Map 9: the Los Angeles Aqueduct as a wall that falls to the city, and dry Owens Lake.

    uv run owens.py [--lake flat|block|water] [--ppi 150] [--samples 64]

The page, the water level, the shores and the relief come from projects/owens-aqueduct; run its
main.py, relief.py and block.py first. 17 x 22 in, the pair of uphill.py (map 8): the same blue, the same
width of water, and a wall made the same way.
--lake: the enlarged lake flat on the land, or as a cut block from Blender (owens_scene.py) with an
empty basin, or the block with the water of 1913 as a clear layer.
"""
import argparse
import importlib.util
import json
import os
import subprocess
import tempfile
from pathlib import Path

import dotenv
import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from PIL import Image
from pyproj import Transformer
from shapely.affinity import translate

import illustrated
from mapprep.vectorcraft import DEFAULT_CLI, Drawing, line_d, paper_texture, path_d
from uphill import MAF, halo
from uphill_3d import BLENDER, MIX_LIGHT, screen_shadow

dotenv.load_dotenv(dotenv.find_dotenv())
HERE = Path(__file__).resolve().parent
OWENS = HERE.parent / 'owens-aqueduct'
_spec = importlib.util.spec_from_file_location('owens_page', OWENS / 'page.py')
page = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(page)
W, H = page.W, page.H
WATER = 0.246                          # million acre-feet a year, average 1992-2024

RELIEF = ('#C6C6B8', '#5A5E5B', '#F1F0E7')       # flat ground, shade, light
COLORS = {'Ground': '#C6C6B8', 'Ink': '#23262A', 'Soft ink': '#4C5350', 'Faint': '#ABAD9F',
          'Water': '#A9E0F4', 'Wall': '#2F7FA3', 'Wall line': '#7FC0DA', 'Pipe edge': '#2A6C8B',
          'River': '#3F7C98', 'Ocean': '#8FB0BD', 'Border': '#63695F', 'Shadow': '#2B3230',
          'Panel': '#EFEEE5', 'Soft shadow': '#4C5550', 'Line': '#FAF9F2', 'On wall': '#F4F4F2',
          'Number': '#17506E', 'Title': '#1D6186', 'Salt': '#FBF8F0', 'Shore': '#B4532A'}
# How the block looks where it is cut. Heights and widths are points of the scene.
CUTS = {'skin': {'color': '#A3A596', 'skin': 11, 'base': -40},
        'stone': {'color': '#A9AB9C', 'base': -44},
        'striped': {'color': '#A3A596', 'base': -48,
                    'lines': {'every': 12, 'width': 1.3, 'color': '#D6D7CA'}},
        'banded': {'color': '#A3A596', 'base': -48,
                   'lines': {'every': 16, 'width': 8, 'color': '#B7B9AB'}},
        'lines': {'color': '#59635F', 'base': -52,
                  'lines': {'every': 13, 'width': 1.1, 'color': '#C9CCC0'}},
        'fade': {'color': '#8D9286', 'base': -90, 'fade': True}}
CREDIT = ('Aqueduct: California Department of Water Resources (CC BY).',
          'Height of the water: estimated from the ground, reservoir levels and',
          'the drop at 2 power plants. Lake: U.S. Geological Survey, Bulletin',
          '580-L. Water: Los Angeles Department of Water and Power, average of',
          '1992-2024, with the Mono Basin. Dry date: Great Basin Unified Air',
          'Pollution Control District. Relief: produced using Copernicus',
          'WorldDEM-90 © DLR e.V. 2010-2014 and © Airbus Defence and Space',
          'GmbH 2014-2018 provided under COPERNICUS by the European Union',
          'and ESA; all rights reserved. Coast, rivers and borders: Natural Earth.',
          'Map by Edward Copony.')
degrees = Transformer.from_crs(4326, page.CRS, always_xy=True).transform


def rgb(name):
    return np.array([int(name[i:i + 2], 16) for i in (1, 3, 5)], np.float32)


def place(lonlat, on=page.MAIN):
    return on.to_points([degrees(*lonlat)])[0]


def ground_picture(path):
    relief = Image.open(OWENS / 'output/relief.png')
    if relief.info.get('page') != page.MAIN.stamp:
        raise SystemExit('relief.png is for another page. Run relief.py again.')
    shade = (np.asarray(relief, np.float32) - 127.5) / 255
    flat, dark, light = map(rgb, RELIEF)
    down = np.clip(-shade / .30, 0, 1)[..., None]
    up = np.clip(shade / .12, 0, 1)[..., None]
    Image.fromarray(np.uint8(flat + (dark - flat) * down + (light - flat) * up)).save(
        path, quality=93)


# ---------- the wall ----------
def read_wall():
    line = pd.read_csv(OWENS / 'output/profile.csv')
    foot = page.MAIN.to_points(line[['x', 'y']].to_numpy())
    # The canal without its small bends, which would make the wall look corrugated.
    n = 36
    bell = np.exp(-.5 * (np.arange(-n, n + 1) / 12) ** 2)
    for j in (0, 1):
        v = foot[:, j]
        v = np.r_[2 * v[0] - v[n:0:-1], v, 2 * v[-1] - v[-2:-n - 2:-1]]
        foot[:, j] = np.convolve(v, bell / bell.sum(), 'valid')
    up = (line.level_ft.to_numpy() - line.level_ft.iloc[-1]) * page.FOOT_UP
    return line, foot, foot - np.column_stack((np.zeros(len(up)), up))


def quads(foot, top):
    rings = np.stack((foot[:-1], foot[1:], top[1:], top[:-1], foot[:-1]), 1)
    return shapely.union_all(shapely.buffer(shapely.polygons(rings), .05))


def wall_picture(path, ppi=300):
    """The wall with light on its folds, as in uphill.py. Far parts are drawn first."""
    line, foot, top = read_wall()
    k = ppi / 72
    slope = [np.gradient(v) for v in (foot[:, 0], -foot[:, 1] / page.TILT)]
    bell = np.exp(-.5 * (np.arange(-36, 37) / 12) ** 2)
    tx, td = (np.convolve(np.pad(v, 36, 'edge'), bell / bell.sum(), 'valid') for v in slope)
    side = np.where(tx >= 0, 1, -1)
    light = (side * td * -.8 + np.abs(tx) * .6) / np.hypot(tx, td)
    face = np.clip(.97 + .24 * (light - .3), .72, 1.14)
    w, h = round(W * k), round(H * k)
    out = np.zeros((h, w, 4), np.float32)
    color = rgb(COLORS['Wall'])
    for i in np.argsort(foot[:-1, 1] + foot[1:, 1]):
        a, b = foot[i, 0] * k, foot[i + 1, 0] * k
        if a == b:
            continue
        for c in range(max(int(min(a, b)), 0), min(int(np.ceil(max(a, b))) + 1, w)):
            f = np.clip((c - a) / (b - a), 0, 1)
            y0 = (top[i, 1] + (top[i + 1, 1] - top[i, 1]) * f) * k
            y1 = (foot[i, 1] + (foot[i + 1, 1] - foot[i, 1]) * f) * k
            rows = np.arange(max(int(round(y0)), 0), min(int(round(y1)), h))
            if len(rows):
                rise = (y1 - rows) / k
                tone = (face[i] + (face[i + 1] - face[i]) * f) * (.76 + .36 * rise / max(
                    (y1 - y0) / k, 1)) * (1 - .30 * np.exp(-rise / 14))
                out[rows, c, :3] = np.clip(color * tone[:, None], 0, 255)
                out[rows, c, 3] = 255
    Image.fromarray(np.uint8(out)).save(path)


def pipe(d, line, wide, name):
    """Water as a round pipe: a dark edge, the color, a light line. `wide` is the true width."""
    d.stroke(line_d(line), f'{name}, edge', 'Pipe edge', wide + 1.6)
    d.stroke(line_d(line), name, 'Water', wide)
    d.props(d.stroke(line_d(translate(line, 0, -wide * .18)), f'{name}, light', 'Line', wide * .22),
            opacity=80)


# ---------- land ----------
def natural(theme, layer, frame, on=page.MAIN):
    folder = Path(os.environ['NATURAL_EARTH_DIR']) / theme / layer
    g = gpd.read_file(folder / f'{layer}.shp')
    lonlat = shapely.box(-131, 26, -105, 48)
    g = g[g.intersects(lonlat)].copy()
    g['geometry'] = shapely.make_valid(g.geometry.values)
    g['geometry'] = g.geometry.intersection(lonlat)
    g = g.to_crs(page.CRS)
    if frame is not None:
        g['geometry'] = shapely.intersection(shapely.transform(g.geometry.values, on.to_points), frame)
    return g[~g.geometry.is_empty]


def draw_land(d, frame):
    ocean = shapely.union_all(natural('Ocean', 'ne_10m_ocean', frame).geometry.values)
    d.props(d.shape(path_d(ocean, 1), 'Ocean', 'Ocean'), opacity=92)
    states = natural('StatesProvinces', 'ne_10m_admin_1_states_provinces', frame)
    home = states[states.name == 'California'].geometry.union_all()
    away = states[states.name != 'California'].geometry.union_all()
    d.shadow(away.difference(home), 'Neighbors', 30)
    edge = shapely.union_all(shapely.boundary(states[states.name != 'California'].geometry.values))
    edge = edge.difference(home.buffer(1.5)).difference(ocean.buffer(2))
    edge = edge.difference(frame.boundary.buffer(1))
    ref = d.stroke(line_d(shapely.line_merge(edge).simplify(.2)), 'State lines', 'Border', 1)
    d.cmd('stroke.set', ids=[ref], dash=[11, 4.5, 0, 4.5])
    line = home.boundary.difference(frame.boundary.buffer(1)).simplify(.15)
    d.stroke(line_d(line), 'California', 'Line', 1.6)
    rivers = shapely.union_all(natural('Rivers', 'ne_10m_rivers_lake_centerlines',
                                       frame).geometry.values)
    d.props(d.stroke(line_d(rivers.simplify(.15)), 'Rivers', 'River', 1.2), opacity=85)


def places(d, hidden):
    style = dict(font='Baskerville', style='Italic')
    for name, lonlat in {'Los Angeles': (-118.24, 34.05), 'Bakersfield': (-119.02, 35.37),
                         'Fresno': (-119.77, 36.75), 'San Francisco': (-122.42, 37.77),
                         'Sacramento': (-121.49, 38.58), 'San Diego': (-117.16, 32.72),
                         'Las Vegas': (-115.14, 36.17)}.items():
        x, y = place(lonlat)
        if hidden.contains(shapely.Point(x, y)) or not (20 < x < W - 90 and 20 < y < H - 60):
            continue
        d.dot(x, y, 3.6, name, 'Ink', 'Ground', 1)
        west = name == 'San Francisco'
        halo(d, x + (-10 if west else 10), y + 6, name, 17, justify='right' if west else 'left',
             **style)
    halo(d, *place((-120.75, 37.0)), 'CALIFORNIA', 17, style='SemiBold', justify='center',
         tracking=420)
    for name, x, y, side in (('NEVADA', 1184, 770, 'right'), ('PACIFIC', 104, 236, 'center'),
                             ('OCEAN', 104, 256, 'center')):
        d.props(d.label(x, y, name, 14, 'Line', style='SemiBold', justify=side, tracking=380),
                opacity=85)


def north(d, x, y, long=54):
    b = np.radians(page.VIEW)
    way = np.array([-np.sin(b), -page.TILT * np.cos(b)])
    way /= np.hypot(*way)
    side = np.array([-way[1], way[0]])
    tip, tail = np.array([x, y]) + way * long / 2, np.array([x, y]) - way * long / 2
    d.stroke(line_d(shapely.LineString([tail, tip])), 'North', 'Soft ink', 1.1)
    d.stroke(line_d(shapely.LineString([tip - way * 9 + side * 4.5, tip,
                                        tip - way * 9 - side * 4.5])), 'North head', 'Soft ink', 1.1)
    at = tip + way * 13
    d.label(at[0], at[1] + 5, 'N', 14, 'Soft ink', style='Medium', justify='center')


def locator(d, x0, y0, wide):
    """The lower 48 with north up, California dark, and the ground of the page."""
    albers = Transformer.from_crs(4326, 5070, always_xy=True).transform
    path = Path(os.environ['NATURAL_EARTH_DIR']) / 'StatesProvinces/ne_50m_admin_1_states_provinces_lakes'
    g = gpd.read_file(path / f'{path.name}.shp')
    g = g[(g.iso_a2 == 'US') & ~g.name.isin(['Alaska', 'Hawaii'])].to_crs(5070)
    left, low, right, top = g.total_bounds
    k = wide / (right - left)

    def small(xy):
        return np.column_stack((x0 + (xy[:, 0] - left) * k, y0 + (top - xy[:, 1]) * k))
    for s in g.itertuples():
        ref = d.shape(path_d(shapely.transform(s.geometry, small).simplify(.1), .3), s.name,
                      'Number' if s.name == 'California' else 'Faint')
        d.outline(ref, 'Panel', .6, join='round')
    edge = np.array([(x, y) for x, y in shapely.get_coordinates(shapely.segmentize(
        shapely.box(0, 0, W, H).exterior, 60))])
    lonlat = Transformer.from_crs(page.CRS, 4326, always_xy=True).transform(
        *page.MAIN.to_ground(edge).T)
    area = shapely.Polygon(small(np.column_stack(albers(*lonlat))))
    d.props(d.stroke(path_d(area, 0), 'Edge of the sheet', 'Ink', .9), opacity=75)


# ---------- the lake ----------
def shores():
    g = gpd.read_file(OWENS / 'output/owens_aqueduct.gpkg', layer='shores').set_index('year')
    return {y: shapely.transform(s, page.LAKE.to_points) for y, s in g.geometry.items()}


def lead(d, small, large):
    """Two thin lines from the small lake to the enlarged one."""
    for pick in (np.argmin, np.argmax):
        a, b = (shapely.get_coordinates(g) for g in (small, large))
        a, b = a[pick(a[:, 0])], b[pick(b[:, 0])]
        d.props(d.stroke(line_d(shapely.LineString([a, b])), 'To the lake', 'Ink', .8), opacity=60)


def draw(stem, inset=None, model=None):
    line, foot, top = read_wall()
    wall = quads(foot, top)
    frame = shapely.box(0, 0, W, H)
    lakes = shores()
    small = gpd.read_file(OWENS / 'output/owens_aqueduct.gpkg', layer='lake_1913').geometry[0]
    small = shapely.transform(small, page.MAIN.to_points)
    d = Drawing('There It Is. Take It.', W, H, COLORS)
    with tempfile.TemporaryDirectory() as folder:
        picture, paper, shaded = (Path(folder) / n for n in ('ground.jpg', 'paper.jpg', 'wall.png'))
        d.layer('Relief')
        d.background('Ground')
        ground_picture(picture)
        d.image(picture, 'Relief')
        d.layer('Water and borders')
        draw_land(d, frame)
        d.layer('Places')
        places(d, wall.buffer(6))
        north(d, 86, 1140)

        d.layer('Wall')
        if model:
            d.image(model, 'Wall and water')
        else:
            for dx, dy, opacity in ((20, 15, 8), (14, 10.5, 10), (9, 7, 14), (5, 4, 18), (2.5, 2, 24)):
                d.shadow(translate(wall, dx, dy), 'Wall shadow', opacity)
            d.shape(path_d(wall.buffer(-.4), 0), 'Wall', 'Wall')
            wall_picture(shaded)
            d.image(shaded, 'Light on the wall')
        rise = foot[:, 1] - top[:, 1]
        for feet in (2000, 2500, 3000, 3500):
            up = (feet - line.level_ft.iloc[-1]) * page.FOOT_UP
            on = rise > up
            level = shapely.LineString(foot[on] - [0, up]).simplify(.2)
            d.props(d.stroke(line_d(level), f'{feet:,} feet', 'Wall line', .8), opacity=50)
            x, y = foot[0, 0], foot[0, 1] - up
            halo(d, x + 9, y + 4, f'{feet:,}', 12, 'Soft ink')
        if not model:
            edge = shapely.LineString(top).simplify(.3)
            d.shadow(translate(edge.buffer(WATER * MAF / 2 + 1), 1.5, 4), 'Pipe shadow', 30)
            pipe(d, edge, WATER * MAF, 'Water in the aqueduct')

        d.layer('Owens Lake')
        ref = d.shape(path_d(small, 0), 'Owens Lake, true size', 'Salt')
        d.outline(ref, 'Shore', 1.5, join='round')
        if inset:
            lake_block(d, small, inset, lakes)
        else:
            lead(d, small, lakes[1913])
            lake_flat(d, lakes)
        lake_words(d)

        d.layer('Labels')
        at = lambda mile: int(np.argmin(abs(line.mile - mile)))
        x, y = top[0]
        halo(d, x + 26, y - 34, 'Intake on the Owens River', 17, style='SemiBold', justify='right')
        halo(d, x + 26, y - 14, '3,810 ft above the sea', 15.5, 'Number', style='Bold', justify='right')
        x, y = foot[-1]
        halo(d, x + 18, y + 2, 'Sylmar, Los Angeles', 17, style='SemiBold')
        halo(d, x + 18, y + 21, '1,460 ft', 15.5, 'Number', style='Bold')
        x, y = top[at(214)]
        halo(d, x - 16, y + 4, 'San Francisquito', 15, style='Medium', justify='right')
        halo(d, x - 16, y + 22, '2 power plants', 15, 'Number', style='Bold', justify='right')
        i = at(112)
        x, y = (foot[i] + top[i]) / 2
        d.label(x, y - 12, '0.25', 30, 'On wall', style='Bold', justify='center')
        d.label(x, y + 10, 'million acre-feet a year,', 14.5, 'On wall', style='Medium', justify='center')
        d.label(x, y + 28, 'moved by gravity alone', 14.5, 'On wall', style='Medium', justify='center')

        d.layer('Title')
        for i, s in enumerate(('THERE', 'IT IS.', 'TAKE IT.')):
            illustrated.lettering(d, 1180, 356 + i * 62, s, 66, 'Title', 'right', 'Phosphate',
                                  'Inline')
        for i, s in enumerate(('The Los Angeles Aqueduct', 'takes the Owens River', '233 miles to the city,',
                               'downhill all the way.', 'The lake at the end of', 'the river went dry.')):
            d.label(1180, 514 + i * 21, s, 16.5, 'Line', style='Medium', justify='right')

        d.layer('Panel')
        g = shapely.box(36, 1200, 284, 1548)
        d.props(d.shape(path_d(g), 'Panel', 'Panel'), opacity=90)
        locator(d, 52, 1210, 140)
        d.label(52, 1317, 'HOW TO READ IT', 12, style='Bold', tracking=90)
        for i, s in enumerate(('The wall is as high as the water is', 'above its end in Los Angeles, drawn',
                               f'about {round(page.EXAGGERATION, -1):.0f} times too high. The pipe',
                               'is as wide as the water it carries.')):
            d.label(52, 1334 + i * 14.5, s, 12)
        # The scale of map 8. The second band is the water of this aqueduct.
        for y, water, words in ((1401, 1, '1 million acre-feet a year'),
                                (1422, .25, '250,000: this aqueduct')):
            wide = water * MAF
            d.shape(path_d(shapely.box(52, y - wide / 2, 96, y + wide / 2), 0),
                    f'Key band, {water} million', 'Water')
            d.label(106, y + 4, words, 12)
        for i, s in enumerate(CREDIT):
            d.label(52, 1450 + i * 10.1, s, 6.6, 'Soft ink')
        d.layer('Paper')
        paper_texture(paper, W, H, strength=4)
        d.texture(paper)
        d.save(stem)


def blender(scene, spec):
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / 'spec.json'
        file.write_text(json.dumps(spec))
        run = subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1',
                              '--python', str(HERE / scene), '--', str(file)],
                             capture_output=True, text=True)
    if run.returncode:
        raise SystemExit((run.stdout + run.stderr)[-3000:])


def wall_render(path, ppi, samples, style):
    """The wall and the pipe in the scene of map 8. The pipe lies on the wall."""
    _, foot, top = read_wall()
    up, wide = np.sqrt(1 - page.TILT ** 2), WATER * MAF
    with tempfile.TemporaryDirectory() as folder:
        model = Path(folder) / 'wall.npz'
        np.savez(model, foot=foot / [1, page.TILT], level=(foot[:, 1] - top[:, 1] + wide) / up,
                 plant=np.ones(len(foot), int), tilt=page.TILT, up=up)
        blender('uphill_scene.py', {
            'mix': True, 'model': str(model), 'width': W, 'height': H, 'wall': COLORS['Wall'],
            'water': COLORS['Water'], 'joint': '#7FBBD2', 'thick': 2.4, 'crop': None,
            'pipes': [[1, wide]], 'first_lift': False, 'light': MIX_LIGHT, 'samples': samples,
            'ppi': ppi, 'styles': {style: str(path)}, 'blend': None})
    screen_shadow(path)


def block_picture(path, water, ppi, samples, cut):
    model = OWENS / 'output/block.npz'
    if not model.exists() or str(np.load(model)['stamp']) != page.LAKE.stamp:
        raise SystemExit('block.npz is missing or for another page. Run block.py.')
    shore = shapely.get_coordinates(shores()[1913].exterior)[:-1]
    spec = {'model': str(model), 'out': str(path), 'width': W, 'height': H, 'ppi': ppi,
            'samples': samples, 'ground': '#BDBDAE', 'salt': '#D9D3C6', 'cut': CUTS[cut],
            'base': CUTS[cut]['base'], 'gap': 48, 'sun': 42, 'shore': (shore * [1, -1 / page.TILT]).tolist(),
            'water': '#3E9CC4' if water else None, 'clear': .45, 'pipe': WATER * MAF,
            'pipe color': COLORS['Water']}
    blender('owens_scene.py', spec)
    screen_shadow(path)


def lake_block(d, small, path, lakes):
    # The corners as the camera shows them: the land is higher there than the lake.
    m = np.load(OWENS / 'output/block.npz')
    x, y, z = m['xyz'][[0, 0, -1, -1], [0, -1, -1, 0]].T
    lead(d, small, shapely.Polygon(np.column_stack((x, -y * m['tilt'] - z * m['up']))))
    # The far edge as the camera sees it: the highest land at each place across the page. The
    # block has the color of the map behind it, so a soft shade and a light line part the two.
    px = m['xyz'][..., 0].ravel()
    py = (-m['xyz'][..., 1] * m['tilt'] - m['xyz'][..., 2] * m['up']).ravel()
    bins = np.floor(px / 1.5).astype(int)
    high = pd.Series(py).groupby(bins).min()
    ridge = shapely.LineString(np.column_stack(((high.index + .5) * 1.5, high))).simplify(.25)
    for wide, opacity in zip(range(24, 1, -2), (2, 2, 3, 3, 4, 4, 5, 5, 6, 7, 8, 9)):
        d.props(d.stroke(line_d(ridge), 'Shade behind the ridge', 'Soft shadow', wide),
                opacity=opacity, blend='Multiply')
    d.image(path, 'Block of land')
    pipe_end = m['pipe'][np.argmin(m['pipe'][:, 1] * -1)]
    end = shapely.Point(pipe_end[0], -pipe_end[1] * m['tilt'] - pipe_end[2] * m['up'])
    d.stroke(line_d(ridge.difference(end.buffer(5))), 'Ridge', 'Line', 1.1)
    ref = d.stroke(path_d(lakes[1913], 0), 'Shore of 1913', 'Shore', 1.8)
    d.cmd('stroke.set', ids=[ref], dash=[8, 5])


def lake_flat(d, lakes):
    """The lake on the land: the dry bed, and the water that is gone as a clear layer."""
    lake = lakes[1913]
    for r, opacity in ((26, 9), (17, 10), (9, 12)):
        d.props(d.shape(path_d(lake.buffer(r), 0), 'Calm land', 'Ground'), opacity=opacity * 3)
    line = pd.read_csv(OWENS / 'output/profile.csv')
    near = line[(line.y > 4014000) & (line.y < 4051000)][['x', 'y']].to_numpy()
    d.shape(path_d(lake, 0), 'Dry bed', 'Salt')
    d.outline(d.shape(path_d(lakes[1872], 0), 'Shore of 1872', 'Salt'), 'Number', 1)
    d.shape(path_d(lake, 0), 'Dry bed', 'Salt')
    ref = d.stroke(path_d(lake, 0), 'Shore of 1913', 'Shore', 2)
    d.cmd('stroke.set', ids=[ref], dash=[8, 5])
    pipe(d, shapely.LineString(page.LAKE.to_points(near)).simplify(.3), WATER * MAF, 'Aqueduct')


def lake_words(d):
    x, y = page.LAKE.at
    d.label(x + 32, y - 14, 'Owens Lake', 34, 'Shore', font='Baskerville', style='Bold', justify='center')
    for i, s in enumerate(('97 square miles of water in 1913.', 'Dry by 1926.')):
        d.label(x + 32, y + 9 + i * 18, s, 14.5, style='Medium', justify='center')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--lake', choices=('flat', 'block', 'water'), default='block')
    ap.add_argument('--cut', choices=CUTS, default='striped')
    ap.add_argument('--ppi', type=int, default=150)
    ap.add_argument('--samples', type=int, default=64)
    ap.add_argument('--wall', choices=('flat', 'model'), default='model')
    ap.add_argument('--style', default='satin', help='the pipe; see STYLES in uphill_scene.py')
    ap.add_argument('--reuse', action='store_true', help='draw with the last renders, no Blender')
    ap.add_argument('--print', dest='folder', type=Path, help='write the print files here')
    args = ap.parse_args()
    picture = None
    if args.lake != 'flat':
        picture = HERE / f'output/owens-{args.lake}-render.png'
        if not args.reuse:
            block_picture(picture, args.lake == 'water', args.ppi, args.samples, args.cut)
    model = None
    if args.wall == 'model':
        model = HERE / 'output/owens-wall-render.png'
        if not args.reuse:
            wall_render(model, args.ppi, args.samples, args.style)
    draw(HERE / f'output/owens-{args.lake}-illustrated', picture, model)
    if args.folder:
        args.folder.expanduser().mkdir(parents=True, exist_ok=True)
        cli = os.environ.get('VECTORCRAFT_CLI') or DEFAULT_CLI
        for kind in ('png', 'pdf'):
            subprocess.run([cli, 'run', '--in', str(HERE / f'output/owens-{args.lake}-illustrated.vectorcraft'),
                            '--export', str(args.folder.expanduser() / f'owens-print.{kind}'),
                            '--ppi', '300'], check=True)
