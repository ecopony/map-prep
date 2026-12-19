"""Columbia River Gorge as a stack of cut sheets, rendered in Blender.

The 2024 map (Hood River to The Dalles) drew terraced terrain with a shadow line below
each band. Here each elevation band is a real sheet, and a lamp makes the shadows.

    uv run main.py fetch            # the elevation window to input/
    uv run main.py                  # every look to output/
    uv run main.py --look lamp --draft

Rationale and layer notes: output/LAYERS.md. Set BLENDER if Blender is not in the
default macOS place.
"""
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import rasterio
from affine import Affine
from PIL import Image
from rasterio.enums import Resampling
from rasterio.warp import reproject, transform_bounds
from rasterio.windows import Window, from_bounds
from scipy import ndimage

BLENDER = os.environ.get('BLENDER') or '/Applications/Blender.app/Contents/MacOS/Blender'
HERE = Path(__file__).resolve().parent
INPUT, OUTPUT, CACHE = HERE / 'input', HERE / 'output', HERE / 'cache'

# The area of the 2024 map, measured from its town labels. West, south, east, north in
# degrees (NAD83).
AREA = (-121.62, 45.54, -121.00, 45.845)
CRS = 'EPSG:26910'   # NAD83 / UTM zone 10N
CELL = 20.0          # metres
TILE = ('https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/historical/'
        'n46w122/USGS_13_n46w122_20261109.tif')


def grid():
    """The grid of the model: its affine transform and its shape, in CRS at CELL."""
    w, s, e, n = transform_bounds('EPSG:4269', CRS, *AREA)
    w, s = math.floor(w / CELL) * CELL, math.floor(s / CELL) * CELL
    shape = (math.ceil((n - s) / CELL), math.ceil((e - w) / CELL))
    return Affine(CELL, 0, w, 0, -CELL, s + shape[0] * CELL), shape


def fetch():
    """Read the window of the area from the USGS tile (a COG, read by range) at about
    CELL, and put it on the grid."""
    INPUT.mkdir(exist_ok=True)
    affine, shape = grid()
    with rasterio.open(TILE) as src:
        w, s, e, n = AREA
        # Keep the window on the tile: a read past the edge moves the data.
        window = from_bounds(w - 0.03, s - 0.03, e + 0.03, n + 0.03, src.transform)
        window = window.round_offsets().round_lengths().intersection(
            Window(0, 0, src.width, src.height))
        thin = 2                                   # 1/3 arc-second is about 10 m
        out = (round(window.height / thin), round(window.width / thin))
        part = src.read(1, window=window, out_shape=out, resampling=Resampling.average)
        part_affine = src.window_transform(window) * Affine.scale(
            window.width / out[1], window.height / out[0])
        dem = np.full(shape, np.nan, 'float32')
        reproject(part, dem, src_transform=part_affine, src_crs=src.crs,
                  dst_transform=affine, dst_crs=CRS, resampling=Resampling.bilinear,
                  dst_nodata=np.nan)
    with rasterio.open(INPUT / 'dem.tif', 'w', driver='GTiff', width=shape[1],
                       height=shape[0], count=1, dtype='float32', crs=CRS, transform=affine,
                       nodata=np.nan, compress='deflate', predictor=3, tiled=True) as dst:
        dst.write(dem, 1)
    print(INPUT / 'dem.tif', shape, float(np.nanmin(dem)), float(np.nanmax(dem)),
          int(np.isnan(dem).sum()))


BAND = 40.0          # metres of elevation for each sheet
SMOOTH = 2.0         # cells: the edges of the sheets are smooth, as cut paper
SHEET = 3.0          # cells: the thickness of one sheet in the model (1.5 times true)
LOWEST = 20.0        # metres: the bottom of the first sheet; it holds both pools of the river
EDGE = 0.07          # alternate sheets are this much lighter and darker, so each one shows
BASE = 10.0          # cells of plate below the first sheet
SAMPLES = 256

# The colors of the 2024 map, from the river to the highest ground.
RAMP = ['#170d63', '#2a1590', '#4a1aa6', '#6b1cab', '#8a1fa6', '#a82596', '#c2327f',
        '#d94673', '#e85f5e', '#f2804a', '#f9a83a', '#fbd22f', '#f7ea3c']
WALL = '#0d083d'

LAMP = {'at': (-0.12, -0.10, 0.7), 'color': (1.0, 0.86, 0.70), 'radius': 0.012,
        'cone': 130, 'room': 0.35, 'room_color': (0.6, 0.75, 1.0), 'gain': 1.15}

# tilt: degrees of the camera from the horizon, 90 is a map.
LOOKS = {
    'lamp': {'tilt': 90, 'heading': 0},
    'object': {'tilt': 48, 'heading': 0},
    'turned': {'tilt': 48, 'heading': 340},    # as object, seen from the southeast corner
    'title': {'tilt': 90, 'heading': 0, 'letters': 'paper'},   # map view with the name on the river
    'shiny': {'tilt': 90, 'heading': 0, 'letters': 'metal'},   # as title, in polished metal
    'donut': {'tilt': 90, 'heading': 0, 'letters': 'donut'},   # as title, as donuts with sprinkles
}

# The name of the map as paper letters that float above the river and follow it.
TITLE = 'COLUMBIA RIVER GORGE'
FONT = '/System/Library/Fonts/Palatino.ttc'     # a classical serif, near the 2024 title
INITIAL = 1.35       # the first letter of each word is this much larger, as in 2024
LETTER = 170.0       # cells: the size of the type (the capitals are about 0.7 of it)
LETTER_Z = 44.0      # cells above the river sheet: they float, so they can be wider than the river
LETTER_THICK = 3.0   # cells
LETTER_COLOR = '#f6efdc'
ALONG = (0.05, 0.95) # the part of the river that the name takes
RIVER_SMOOTH = 90.0  # cells: the letters follow the large curves of the river only
WATER_BELOW = 60.0   # metres: water is flat ground lower than this (2 pools of the river)
# The shiny look: polished metal letters with round edges, in the colors of the high
# ground, from pink in the west to yellow in the east. They reflect a panel of bright
# stripes above the plate, which only the metal sees.
METAL_COLORS = ['#ff4f8b', '#ff7a4a', '#ffb133', '#ffe93b']
METAL = {'roughness': 0.08, 'bevel': 2.5, 'thick': 10.0, 'stripe': 230.0, 'angle': 35,
         'sharp': 2.0, 'dark': (0.04, 0.03, 0.10), 'bright': (1.0, 0.95, 0.85),
         'strength': 2.2}


def linear(hex_color):
    c = np.array([int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def model():
    """The sheet number of each cell (0 is the river), as heights in cells and colors."""
    with rasterio.open(INPUT / 'dem.tif') as src:
        dem, affine = src.read(1), src.transform
    # The grid is turned a little against the tile, so its edges have empty cells.
    # Cut the edge with the most of them until none is left.
    while np.isnan(dem).any():
        edges = {'t': np.isnan(dem[0]).mean(), 'b': np.isnan(dem[-1]).mean(),
                 'l': np.isnan(dem[:, 0]).mean(), 'r': np.isnan(dem[:, -1]).mean()}
        e = max(edges, key=edges.get)
        if e == 't':
            dem, affine = dem[1:], affine * Affine.translation(0, 1)
        elif e == 'l':
            dem, affine = dem[:, 1:], affine * Affine.translation(1, 0)
        else:
            dem = dem[:-1] if e == 'b' else dem[:, :-1]
    smooth = ndimage.gaussian_filter(dem, SMOOTH)
    sheet = np.floor((smooth - LOWEST).clip(min=0) / BAND).astype(int)
    colors = np.array([linear(c) for c in RAMP])
    at = np.linspace(0, sheet.max(), len(RAMP))
    color = np.stack([np.interp(sheet, at, colors[:, i]) for i in range(3)], -1)
    color *= (1 + EDGE * np.where(sheet % 2, 1, -1))[..., None]
    return sheet * SHEET, color.astype('float32'), affine, dem


def centerline(dem):
    """The middle of the river for each column, as rows. USGS elevation is exactly flat
    on water; the river is the longest run of water cells in a column."""
    flat = ndimage.maximum_filter(dem, 3) - ndimage.minimum_filter(dem, 3) < 0.05
    water = flat & (dem < WATER_BELOW)
    rows = np.full(dem.shape[1], np.nan)
    for c in range(dem.shape[1]):
        runs, n = ndimage.label(water[:, c])
        if n:
            sizes = np.bincount(runs)[1:]
            if sizes.max() >= 8:
                rows[c] = np.flatnonzero(runs == sizes.argmax() + 1).mean()
    cols = np.arange(len(rows))
    rows = np.interp(cols, cols[~np.isnan(rows)], rows[~np.isnan(rows)])
    return ndimage.gaussian_filter1d(rows, RIVER_SMOOTH, mode='nearest')


# The donut look, after the Blender donut tutorial: fat round letters of dough with pink
# icing and sprinkles in the colors of the map.
DONUT_FONT = '/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf'
DONUT = {'dough': '#c98a45', 'icing': '#ff3d95', 'thick': 10.0, 'round': 7.0, 'fat': 1.5,
         'inset': 4.5, 'icing_thick': 3.0, 'icing_round': 2.5, 'voxel': 1.2,
         'lumps': {'drips': (26.0, 24.0), 'ripples': (8.0, 4.0)}, 'sprinkle': (9.0, 2.6),
         'density': 0.0065, 'size': 0.8,
         'sprinkle_colors': ['#f7ea3c', '#ffffff', '#34189a', '#f79a35', '#57d7ff'],
         'stripe': 230.0, 'angle': 35, 'sharp': 2.0, 'dark': (0.04, 0.03, 0.10),
         'bright': (1.0, 0.95, 0.85), 'strength': 3.5}


def letters(dem, style='paper'):
    """Where each letter of the title goes: equal steps along the river, turned to it."""
    rows = centerline(dem)
    x, y = np.arange(len(rows)) + 0.5, -(rows + 0.5)       # as the scene: y is north
    along = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
    slots = np.cumsum([1.6 if ch == ' ' else 1.0 for ch in TITLE])
    slots = (slots - slots[0]) / (slots[-1] - slots[0])
    at = (ALONG[0] + slots * (ALONG[1] - ALONG[0])) * along[-1]
    items = []
    shades = np.array([linear(c) for c in METAL_COLORS])
    for n, (ch, a) in enumerate(zip(TITLE, at)):
        if ch == ' ':
            continue
        i = int(np.searchsorted(along, a).clip(1, len(x) - 2))
        angle = math.atan2(y[i + 1] - y[i - 1], x[i + 1] - x[i - 1])
        scale = INITIAL if n == 0 or TITLE[n - 1] == ' ' else 1.0
        # Letters are centered on the line. Move a larger one up, to keep one baseline.
        up = (scale - 1) * 0.33 * LETTER
        item = {'char': ch, 'x': float(x[i] - math.sin(angle) * up),
                'y': float(y[i] + math.cos(angle) * up), 'angle': angle, 'scale': scale}
        if style == 'metal':
            t = n / (len(TITLE) - 1) * (len(shades) - 1)
            item['color'] = [float(np.interp(t, range(len(shades)), shades[:, k]))
                             for k in range(3)]
        items.append(item)
    text = {'font': FONT, 'size': LETTER, 'z': LETTER_Z, 'thick': LETTER_THICK,
            'color': linear(LETTER_COLOR).tolist(), 'items': items}
    if style == 'metal':
        text.update(metal=METAL, thick=METAL['thick'])
    if style == 'donut':
        donut = dict(DONUT, dough=linear(DONUT['dough']).tolist(),
                     icing=linear(DONUT['icing']).tolist(),
                     sprinkle_colors=[linear(c).tolist() for c in DONUT['sprinkle_colors']])
        text.update(donut=donut, font=DONUT_FONT, size=LETTER * DONUT['size'],
                    thick=DONUT['thick'] + 2 * DONUT['round'])
    return text


def render(look, heights, color, draft=False, text=None):
    """Start Blender and return the path of the image."""
    CACHE.mkdir(exist_ok=True)
    thin = 2 if draft else 1
    np.save(CACHE / 'heights.npy', heights[::thin, ::thin].astype('float32'))
    np.save(CACHE / 'colors.npy', color[::thin, ::thin])
    out = CACHE / f'{look}.png'
    out.unlink(missing_ok=True)     # Blender returns 0 after a script error: no old image
    spec = {'heights': str(CACHE / 'heights.npy'), 'colors': str(CACHE / 'colors.npy'),
            'out': str(out), 'step': thin, 'base': BASE, 'wall': linear(WALL).tolist(),
            'water': None, 'water_color': [0, 0, 0],
            'tilt': LOOKS[look]['tilt'], 'heading': LOOKS[look]['heading'],
            'pixels': heights.shape[1] // thin, 'samples': 64 if draft else SAMPLES,
            'lamp': LAMP, 'letters': text}
    spec_path = CACHE / f'{look}-spec.json'
    spec_path.write_text(json.dumps(spec))
    if not Path(BLENDER).exists():
        raise SystemExit(f'No Blender at {BLENDER}. Set BLENDER.')
    run = subprocess.run([BLENDER, '-b', '--factory-startup', '--python',
                          str(HERE / 'scene.py'), '--', str(spec_path)],
                         capture_output=True, text=True)
    if run.returncode or not out.exists():
        raise SystemExit((run.stdout + run.stderr)[-3000:])
    return out


def build(looks, draft=False):
    heights, color, affine, dem = model()
    OUTPUT.mkdir(exist_ok=True)
    print('sheets:', int(heights.max() / SHEET) + 1)
    for look in looks:
        text = letters(dem, LOOKS[look]['letters']) if LOOKS[look].get('letters') else None
        image = Image.open(render(look, heights, color, draft, text))
        name = f'gorge-{look}' + ('-draft' if draft else '')
        if LOOKS[look]['tilt'] == 90 and not draft:    # a map: it has a place
            data = np.moveaxis(np.asarray(image.convert('RGB')), -1, 0)
            with rasterio.open(OUTPUT / f'{name}.tif', 'w', driver='GTiff',
                               width=data.shape[2], height=data.shape[1], count=3,
                               dtype='uint8', crs=CRS, transform=affine,
                               compress='deflate', predictor=2, tiled=True) as dst:
                dst.write(data)
        image.thumbnail((1800, 1800), Image.LANCZOS)   # the size that git tracks
        image.save(OUTPUT / f'{name}.png')


if __name__ == '__main__':
    args = sys.argv[1:]
    if args[:1] == ['fetch']:
        fetch()
    else:
        looks = [args[args.index('--look') + 1]] if '--look' in args else list(LOOKS)
        build(looks, '--draft' in args)
