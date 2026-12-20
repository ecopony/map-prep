"""Vintage USGS sheets with relief and shadows rendered in Blender.

A scanned sheet gets modern terrain: inside the neatline the land stands up from the
paper, and it throws soft shadows on the margin. Blender (Cycles) renders light only, on
a white model of the whole sheet; this script multiplies that light onto the scan.

    uv run main.py fetch nehalem     # download the scan and the DEM window to input/
    uv run main.py nehalem           # prepare, render, composite to output/
    uv run main.py nehalem --look lamp   # or --look bold, --look lamp-bold

Rationale and layer notes: output/LAYERS.md. Set BLENDER if Blender is not in the
default macOS place.
"""
import json
import math
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image, ImageDraw
from rasterio.enums import Resampling
from rasterio.warp import reproject, transform
from rasterio.windows import Window, from_bounds

BLENDER = os.environ.get('BLENDER') or '/Applications/Blender.app/Contents/MacOS/Blender'
HERE = Path(__file__).resolve().parent
INPUT, OUTPUT, CACHE = HERE / 'input', HERE / 'output', HERE / 'cache'
Image.MAX_IMAGE_PIXELS = None                      # the scans are large

USGS = 'https://prd-tnm.s3.amazonaws.com/StagedProducts'

# neatline: west, south, east, north in degrees, in the datum of the printed sheet.
SHEETS = {
    'nehalem': {
        'scan': f'{USGS}/Maps/HistoricalTopo/GeoTIFF/OR/OR_Nehalem_280907_1985_24000_geo.tif',
        'dem': f'{USGS}/Elevation/13/TIFF/historical/n46w124/USGS_13_n46w124_20261109.tif',
        'neatline': (-124.0, 45.625, -123.875, 45.75),
        'datum': 'EPSG:4267',                      # NAD27
    },
}

STEP = 2             # scan pixels for each cell of the model
RENDER_SCALE = 0.5   # render pixels for each scan pixel
EXAGGERATION = 2.0   # height of the terrain against its true height
SAMPLES = 256
SHADOW = 1.0         # power on the light below 1.0: more is darker shade
HIGHLIGHT = 0.5      # part of the light above 1.0 that is kept on lit slopes

# A look is one way to light the sheet. white: the percentile of the light on flat
# paper that becomes 1.0. files: the names in output/ of the image and of its light.
# A look can replace EXAGGERATION, SHADOW and HIGHLIGHT with its own `exaggeration`,
# `shadow` and `highlight`.
LOOKS = {
    # A distant sun. The light is the same on the whole sheet, so flat paper keeps the
    # colors of the scan.
    'sun': {'kind': 'sun', 'sun_azimuth': 315, 'sun_elevation': 45, 'sun_softness': 8,
            'sky': 0.4, 'white': 50, 'files': ('relief', 'shade')},
    # The sun look with more relief: a lower and wider sun, higher terrain, less sky,
    # and the full gain on lit slopes. The sun is a little warm and the sky gets the
    # opposite color, so lit slopes are warm, shade is cool and flat paper is the scan.
    'bold': {'kind': 'sun', 'sun_azimuth': 315, 'sun_elevation': 40, 'sun_softness': 15,
             'sun_color': (1.0, 0.95, 0.85), 'sky': 0.3, 'exaggeration': 2.5,
             'highlight': 1.0, 'white': 50, 'files': ('bold', 'bold-shade')},
    # A warm table lamp outside the frame, up and to the left. at: x, y and height of
    # the lamp in sheet widths, from the top left corner of the sheet. The paper is
    # brightest below the lamp, the shadows spread away from it, and the room adds a
    # weak cool light.
    'lamp': {'kind': 'lamp', 'at': (-0.15, -0.10, 1.6), 'color': (1.0, 0.80, 0.58),
             'radius': 0.03, 'cone': 120, 'room': 0.18, 'room_color': (0.6, 0.75, 1.0),
             'white': 99, 'files': ('lamp', 'lamp-shade')},
    # The lamp look with more relief: higher terrain and the full gain on lit slopes.
    # The lamp is higher and farther out, so its light is more level across the sheet,
    # and it is warmer. white 90: the paper nearest to the lamp goes a little past
    # white.
    'lamp-bold': {'kind': 'lamp', 'at': (-0.30, -0.20, 2.2), 'color': (1.0, 0.76, 0.50),
                  'radius': 0.03, 'cone': 120, 'room': 0.16, 'room_color': (0.6, 0.75, 1.0),
                  'exaggeration': 3.0, 'highlight': 1.0, 'white': 90,
                  'files': ('lamp-bold', 'lamp-bold-shade')},
}
PREVIEW = 1600       # height in pixels of the PNG that git tracks


def fetch(name):
    """Download the scan, and only the part of the DEM tile that covers the sheet."""
    sheet = SHEETS[name]
    INPUT.mkdir(exist_ok=True)
    scan = INPUT / f'{name}-scan.tif'
    if not scan.exists():
        urllib.request.urlretrieve(sheet['scan'], scan)
    dem = INPUT / f'{name}-dem.tif'
    if not dem.exists():
        w, s, e, n = sheet['neatline']
        with rasterio.open(sheet['dem']) as src:   # a range read: the tile is 500 MB
            window = from_bounds(w - 0.02, s - 0.02, e + 0.02, n + 0.02, src.transform)
            # Keep the window on the tile: a read past the edge moves the data, and
            # the georeferencing does not move with it.
            window = window.round_offsets().round_lengths().intersection(
                Window(0, 0, src.width, src.height))
            profile = {**src.profile, 'width': window.width, 'height': window.height,
                       'transform': src.window_transform(window), 'compress': 'deflate'}
            with rasterio.open(dem, 'w', **profile) as dst:
                dst.write(src.read(window=window))
    print(scan, dem, sep='\n')


def read_scan(path):
    """The scan as RGB, with its georeferencing."""
    with rasterio.open(path) as src:
        if src.count == 1:                         # a palette image
            palette = np.zeros((256, 3), 'uint8')
            for i, color in src.colormap(1).items():
                palette[i] = color[:3]
            rgb = palette[src.read(1)]
        else:
            rgb = np.moveaxis(src.read([1, 2, 3]), 0, -1)
        return rgb, src.transform, src.crs


def model(name, shape, affine, crs, exaggeration=EXAGGERATION):
    """Heights of the model in scan pixels on a grid of STEP pixels, and the mask of
    the cells inside the neatline. Outside the neatline the model is flat paper."""
    sheet = SHEETS[name]
    w, s, e, n = sheet['neatline']
    xs, ys = transform(sheet['datum'], crs, [w, e, e, w], [n, n, s, s])
    corners = [~affine * xy for xy in zip(xs, ys)]            # column, row
    grid = (math.ceil(shape[0] / STEP), math.ceil(shape[1] / STEP))
    img = Image.new('L', grid[::-1], 0)
    ImageDraw.Draw(img).polygon([(c / STEP, r / STEP) for c, r in corners], fill=1)
    inside = np.asarray(img, dtype=bool)

    metres = np.zeros(grid, 'float32')
    with rasterio.open(INPUT / f'{name}-dem.tif') as dem:
        reproject(rasterio.band(dem, 1), metres, dst_transform=affine * affine.scale(STEP),
                  dst_crs=crs, dst_nodata=0, resampling=Resampling.cubic)
    metres = np.where(inside, metres.clip(min=0), 0)          # the sea is paper level
    pixel = abs(affine.a) * crs.linear_units_factor[1]        # metres for each scan pixel
    return metres / pixel * exaggeration, inside, corners


def render(name, look, heights, inside, shape):
    """Start Blender and return the light on the sheet as RGB: 1.0 is open flat paper
    (sun), or the brightest flat paper (lamp)."""
    CACHE.mkdir(exist_ok=True)
    light = {k: v for k, v in LOOKS[look].items() if k != 'files'}
    paths = {k: str(CACHE / f'{name}-{k}') for k in ('heights.npy', 'inside.npy')}
    paths.update({k: str(CACHE / f'{name}-{look}-{k}') for k in
                  ('light.exr', 'light.npy', 'spec.json')})
    np.save(paths['heights.npy'], heights.astype('float32'))
    np.save(paths['inside.npy'], inside)
    spec = {'heights': paths['heights.npy'], 'inside': paths['inside.npy'],
            'exr': paths['light.exr'], 'out': paths['light.npy'], 'step': STEP,
            'width': shape[1], 'height': shape[0], 'top': float(heights.max()),
            'render_scale': RENDER_SCALE, 'samples': SAMPLES, 'light': light}
    Path(paths['spec.json']).write_text(json.dumps(spec))
    if not Path(BLENDER).exists():
        raise SystemExit(f'No Blender at {BLENDER}. Set BLENDER.')
    run = subprocess.run([BLENDER, '-b', '--factory-startup', '--python',
                          str(HERE / 'scene.py'), '--', paths['spec.json']],
                         capture_output=True, text=True)
    if run.returncode or not Path(paths['light.npy']).exists():
        raise SystemExit((run.stdout + run.stderr)[-3000:])
    rgb = np.load(paths['light.npy'])
    # Sun: most of the flat paper and sea is in the open, so its median is the flat
    # value. Each band has its own median, so a sun with a color leaves no tint on the
    # paper. Lamp: the brightest flat paper is the white of the image.
    flat = np.asarray(Image.fromarray(heights == 0).resize(rgb.shape[1::-1], Image.NEAREST))
    if light['kind'] == 'sun':
        rgb = rgb / np.percentile(rgb[flat], light['white'], axis=0)
    else:
        rgb = rgb / np.percentile((rgb @ LUMA)[flat], light['white'])
    return np.dstack([Image.fromarray(rgb[..., i]).resize(shape[::-1], Image.BICUBIC)
                      for i in range(3)])


LUMA = np.array([0.2126, 0.7152, 0.0722], 'float32')


def tone(light, shadow=SHADOW, highlight=HIGHLIGHT):
    """Shade below 1.0 gets the `shadow` power; lit slopes keep the `highlight` part of
    their gain. The tone is on the brightness, so the color of the light does not change."""
    light = light.clip(min=0)
    for r in range(0, light.shape[0], 512):        # blocks keep the memory small
        y = (light[r:r + 512] @ LUMA).clip(min=1e-6)
        toned = np.where(y < 1, y ** shadow, 1 + (y - 1) * highlight)
        light[r:r + 512] *= (toned / y)[..., None]
    return light


def to_linear(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def to_srgb(c):
    c = c.clip(0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def composite(rgb, light):
    """The scan with the light multiplied on, in linear light. Row by row blocks keep
    the memory small."""
    out = np.empty_like(rgb)
    for r in range(0, rgb.shape[0], 512):
        block = to_linear(rgb[r:r + 512] / np.float32(255)) * light[r:r + 512]
        out[r:r + 512] = np.rint(to_srgb(block) * 255)
    return out


def write(path, data, affine, crs):
    """An 8-bit GeoTIFF on the grid of the scan; data is rows x columns (x bands)."""
    bands = np.moveaxis(np.atleast_3d(data), -1, 0)
    with rasterio.open(path, 'w', driver='GTiff', width=data.shape[1], height=data.shape[0],
                       count=len(bands), dtype='uint8', crs=crs, transform=affine,
                       compress='deflate', predictor=2, tiled=True,
                       photometric='rgb' if len(bands) == 3 else 'minisblack') as dst:
        dst.write(bands)


def build(name, look='sun'):
    spec = LOOKS[look]
    image, shade_name = spec['files']
    rgb, affine, crs = read_scan(INPUT / f'{name}-scan.tif')
    heights, inside, _ = model(name, rgb.shape[:2], affine, crs,
                               spec.get('exaggeration', EXAGGERATION))
    light = tone(render(name, look, heights, inside, rgb.shape[:2]),
                 spec.get('shadow', SHADOW), spec.get('highlight', HIGHLIGHT))
    relief = composite(rgb, light)
    OUTPUT.mkdir(exist_ok=True)
    write(OUTPUT / f'{name}-{image}.tif', relief, affine, crs)
    # For a Multiply blend over the scan in a GIS: the light, encoded like the scan.
    # Light with no color needs one band only.
    shade = np.rint(to_srgb(light) * 255).astype('uint8')
    gray = spec['kind'] == 'sun' and 'sun_color' not in spec
    write(OUTPUT / f'{name}-{shade_name}.tif', shade[..., 0] if gray else shade, affine, crs)
    preview = Image.fromarray(relief)
    preview.thumbnail((PREVIEW, PREVIEW), Image.LANCZOS)
    preview.save(OUTPUT / f'{name}-{image}.png')


if __name__ == '__main__':
    args = sys.argv[1:]
    look = 'sun'
    if '--look' in args:
        i = args.index('--look')
        look = args[i + 1]
        del args[i:i + 2]
    if args[:1] == ['fetch']:
        for name in args[1:] or SHEETS:
            fetch(name)
    else:
        for name in args or SHEETS:
            build(name, look)
