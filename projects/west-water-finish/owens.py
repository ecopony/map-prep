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
from mapprep.vectorcraft import Drawing, line_d, paper_texture, path_d
from uphill import MAF, halo
from uphill_3d import BLENDER, screen_shadow

dotenv.load_dotenv(dotenv.find_dotenv())
HERE = Path(__file__).resolve().parent
OWENS = HERE.parent / 'owens-aqueduct'
_spec = importlib.util.spec_from_file_location('owens_page', OWENS / 'page.py')
page = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(page)
W, H = page.W, page.H
BASE = -62                             # points: the bottom of the block below the lake level
WATER = 0.246                          # million acre-feet a year, average 1992-2024

RELIEF = ('#C6C6B8', '#5A5E5B', '#F1F0E7')       # flat ground, shade, light
COLORS = {'Ground': '#C6C6B8', 'Ink': '#23262A', 'Soft ink': '#4C5350', 'Faint': '#ABAD9F',
          'Water': '#A9E0F4', 'Wall': '#2F7FA3', 'Wall line': '#7FC0DA', 'Pipe edge': '#2A6C8B',
          'River': '#3F7C98', 'Ocean': '#8FB0BD', 'Border': '#63695F', 'Shadow': '#2B3230',
          'Panel': '#EFEEE5', 'Soft shadow': '#4C5550', 'Line': '#FAF9F2', 'On wall': '#F4F4F2',
          'Number': '#17506E', 'Title': '#1D6186', 'Salt': '#FBF8F0', 'Shore': '#B4532A'}
CREDIT = ('Aqueduct: California Department of Water Resources (CC BY). Height of the water: estimated',
          'from the ground. Lake levels and area: U.S. Geological Survey, Bulletin 580-L. Water and power:',
          'Los Angeles Department of Water and Power; average of 1992-2024, with the Mono Basin.',
          'Dry date: Great Basin Unified Air Pollution Control District. Relief: produced using',
          'Copernicus WorldDEM-90 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH',
          '2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.',
          'Coast, rivers and borders: Natural Earth. Map by Edward Copony.')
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
    bell = np.exp(-.5 * (np.arange(-24, 25) / 8) ** 2)
    for j in (0, 1):
        v = foot[:, j]
        v = np.r_[2 * v[0] - v[24:0:-1], v, 2 * v[-1] - v[-2:-26:-1]]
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
    lonlat = shapely.box(-127, 30, -109, 43)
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
    edge = shapely.union_all(shapely.boundary(states.geometry.values))
    edge = edge.difference(ocean.buffer(2)).difference(frame.boundary.buffer(1))
    if 'Multi' in edge.geom_type or 'Collection' in edge.geom_type:
        edge = shapely.line_merge(shapely.union_all([g for g in shapely.get_parts(edge)
                                                     if 'Line' in g.geom_type]))
    ref = d.stroke(line_d(edge.simplify(.2)), 'State lines', 'Border', 1.1)
    d.cmd('stroke.set', ids=[ref], dash=[11, 4.5, 0, 4.5])
    d.props(ref, opacity=80)
    rivers = shapely.union_all(natural('Rivers', 'ne_10m_rivers_lake_centerlines',
                                       frame).geometry.values)
    d.props(d.stroke(line_d(rivers.simplify(.15)), 'Rivers', 'River', 1.2), opacity=85)


def places(d, hidden):
    style = dict(font='Baskerville', style='Italic')
    for name, lonlat in {'Los Angeles': (-118.24, 34.05), 'Bakersfield': (-119.02, 35.37),
                         'Fresno': (-119.77, 36.75), 'Mojave': (-118.17, 35.05),
                         'San Francisco': (-122.42, 37.77)}.items():
        x, y = place(lonlat)
        if hidden.contains(shapely.Point(x, y)) or not (20 < x < W - 90 and 270 < y < H - 60):
            continue
        d.dot(x, y, 4, name, 'Ink', 'Ground', 1)
        halo(d, x + 10, y + 6, name, 18, **style)
    for name, lonlat in {'CENTRAL VALLEY': (-120.15, 36.35), 'MOJAVE DESERT': (-117.55, 34.45),
                         'PACIFIC OCEAN': (-119.2, 33.6)}.items():
        x, y = place(lonlat)
        if 90 < x < W - 90 and 270 < y < H - 60:
            halo(d, x, y, name, 14, 'Soft ink', style='SemiBold', justify='center', tracking=380)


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


def locator(d, x0, y0, tall):
    """The West Coast with north up: California, the aqueduct, and the ground of the page."""
    left, right, low, top = -330000, 1010000, 3560000, 4690000
    k = tall / (top - low)

    def small(xy):
        xy = np.asarray(xy, float)
        return np.column_stack((x0 + (xy[:, 0] - left) * k, y0 + (top - xy[:, 1]) * k))
    window = shapely.box(left, low, right, top)
    box = shapely.box(x0, y0, x0 + (right - left) * k, y0 + tall)
    d.shape(path_d(box, 0), 'Locator sea', 'Ocean')
    for s in natural('StatesProvinces', 'ne_10m_admin_1_states_provinces', None).itertuples():
        g = shapely.transform(s.geometry.intersection(window), small).simplify(.15)
        if not g.is_empty:
            ref = d.shape(path_d(g, .5), s.name, 'Faint' if s.name == 'California' else 'Ground')
            d.outline(ref, 'Panel', .8, join='round')
    line, _, _ = read_wall()
    d.stroke(line_d(shapely.LineString(small(line[['x', 'y']].to_numpy())).simplify(.2)),
             'Aqueduct', 'Number', 2.2)
    area = shapely.Polygon(small(page.MAIN.to_ground([(0, 0), (W, 0), (W, H), (0, H)])))
    area = area.intersection(box)
    d.props(d.shape(path_d(area, 0), 'Area of the sheet', 'Ink'), opacity=13)
    d.props(d.stroke(path_d(area, 0), 'Edge of the sheet', 'Ink', .9), opacity=70)
    for s, lonlat in {'CA': (-121.6, 39.3), 'NV': (-116.6, 39.6)}.items():
        x, y = small([degrees(*lonlat)])[0]
        d.props(d.label(x, y + 4, s, 12, 'Ink', style='Medium', justify='center', tracking=120),
                opacity=65)
    x, y = small([degrees(-118.24, 34.05)])[0]
    d.dot(x, y, 2.6, 'Los Angeles', 'Ink', 'Panel', .7)
    return box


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


def draw(stem, inset=None):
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
        north(d, 1150, 1500)

        d.layer('Wall')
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
        halo(d, x + 6, y - 38, 'Intake on the Owens River', 18, style='SemiBold', justify='right')
        halo(d, x + 6, y - 16, '3,810 ft above the sea', 16, 'Number', style='Bold', justify='right')
        x, y = foot[-1]
        halo(d, x + 14, y + 22, 'Sylmar, Los Angeles', 18, style='SemiBold')
        halo(d, x + 14, y + 43, '1,460 ft', 16, 'Number', style='Bold')
        x, y = top[at(214)]
        halo(d, x - 16, y + 4, 'San Francisquito', 15, style='Medium', justify='right')
        halo(d, x - 16, y + 22, '2 power plants', 15, 'Number', style='Bold', justify='right')
        i = at(118)
        x, y = (foot[i] + top[i]) / 2
        d.label(x, y - 12, '0.25', 30, 'On wall', style='Bold', justify='center')
        d.label(x, y + 10, 'million acre-feet a year,', 14.5, 'On wall', style='Medium', justify='center')
        d.label(x, y + 28, 'with no pumps', 14.5, 'On wall', style='Medium', justify='center')

        d.layer('Title')
        illustrated.lettering(d, 60, 116, 'THERE IT IS. TAKE IT.', 62, 'Title', 'left',
                              'Phosphate', 'Inline')
        for i, s in enumerate(('The Los Angeles Aqueduct takes the Owens River 233 miles to the city,',
                               'downhill all the way. The lake at the end of the river went dry.')):
            halo(d, 62, 156 + i * 24, s, 18, style='Medium')

        d.layer('Panel')
        g = shapely.box(40, 1130, 388, 1548)
        d.props(d.shape(path_d(g), 'Panel', 'Panel'), opacity=90)
        locator(d, 60, 1150, 168)
        y = 1350
        d.label(60, y, 'HOW TO READ IT', 13, style='Bold', tracking=90)
        for i, s in enumerate(('The wall is as high as the water is above its',
                               'end in Los Angeles, drawn about 113 times',
                               'too high. The pipe is as wide as the water, at',
                               'the scale of “Uphill Toward Money.”')):
            d.label(60, y + 20 + i * 16.5, s, 13)
        for i, s in enumerate(CREDIT):
            d.label(60, 1448 + i * 12, s, 7.2, 'Soft ink')
        d.layer('Paper')
        paper_texture(paper, W, H, strength=4)
        d.texture(paper)
        d.save(stem)


def block_picture(path, water, ppi, samples):
    model = OWENS / 'output/block.npz'
    if not model.exists() or str(np.load(model)['stamp']) != page.LAKE.stamp:
        raise SystemExit('block.npz is missing or for another page. Run block.py.')
    shore = shapely.get_coordinates(shores()[1913].exterior)[:-1]
    spec = {'model': str(model), 'out': str(path), 'width': W, 'height': H, 'ppi': ppi,
            'samples': samples, 'ground': '#BDBDAE', 'salt': '#D9D3C6', 'side': '#8E8272',
            'base': BASE, 'shore': (shore * [1, -1 / page.TILT]).tolist(),
            'water': '#3E9CC4' if water else None, 'clear': .45, 'pipe': WATER * MAF,
            'pipe color': COLORS['Water']}
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / 'spec.json'
        file.write_text(json.dumps(spec))
        run = subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1',
                              '--python', str(HERE / 'owens_scene.py'), '--', str(file)],
                             capture_output=True, text=True)
    if run.returncode:
        raise SystemExit((run.stdout + run.stderr)[-3000:])
    screen_shadow(path)


def lake_block(d, small, path, lakes):
    e0, n0, e1, n1 = page.BLOCK
    lead(d, small, shapely.transform(shapely.box(e0, n0, e1, n1), page.LAKE.to_points))
    d.image(path, 'Block of land')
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
    ap.add_argument('--ppi', type=int, default=150)
    ap.add_argument('--samples', type=int, default=64)
    args = ap.parse_args()
    picture = None
    if args.lake != 'flat':
        picture = HERE / f'output/owens-{args.lake}-render.png'
        block_picture(picture, args.lake == 'water', args.ppi, args.samples)
    draw(HERE / f'output/owens-{args.lake}-illustrated', picture)
