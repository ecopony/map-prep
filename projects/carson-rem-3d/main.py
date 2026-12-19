"""Carson River relative elevation model as a 3D object, rendered in Blender.

The height of the model is the height above the river, not the elevation: the slope of
the valley is gone, the floodplain is a level plate, and old channels are grooves in it.

    uv run main.py fetch            # lidar windows, the river line and roads to input/
    uv run main.py                  # REM, then every look to output/
    uv run main.py --look flood

Rationale and layer notes: output/LAYERS.md. Set BLENDER if Blender is not in the
default macOS place.
"""
import json
import math
import os
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import rasterio
from affine import Affine
from PIL import Image
from rasterio.enums import Resampling
from rasterio.warp import transform, transform_bounds
from rasterio.windows import Window, from_bounds
from scipy import ndimage
from scipy.spatial import cKDTree

BLENDER = os.environ.get('BLENDER') or '/Applications/Blender.app/Contents/MacOS/Blender'
HERE = Path(__file__).resolve().parent
INPUT, OUTPUT, CACHE = HERE / 'input', HERE / 'output', HERE / 'cache'
Image.MAX_IMAGE_PIXELS = None

# The reach of the 2024 map: the Carson River at Dayton, Nevada. West, south, east,
# north in degrees (NAD83).
REACH = (-119.629, 39.208, -119.490, 39.294)
CRS = 'EPSG:26911'   # NAD83 / UTM zone 11N, the projection of the lidar tiles
CELL = 2.0           # metres; the 1 m tiles are read at their 2 m overview
TILES = [f'https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1m/Projects/'
         f'NV_USFSR4_D23/TIFF/USGS_1M_11_{t}_NV_USFSR4_D23.tif'
         for t in ('x27y435', 'x27y436', 'x28y435', 'x28y436')]
OVERPASS = 'https://overpass-api.de/api/interpreter'
MAIN_ROADS = 'motorway|trunk|primary|secondary'
ROADS = MAIN_ROADS + '|tertiary|unclassified|residential'   # OpenStreetMap highway classes


def grid():
    """The grid of the model: its affine transform and its shape, in CRS at CELL."""
    w, s, e, n = transform_bounds('EPSG:4269', CRS, *REACH)
    w, s = math.floor(w / CELL) * CELL, math.floor(s / CELL) * CELL
    shape = (math.ceil((n - s) / CELL), math.ceil((e - w) / CELL))
    return Affine(CELL, 0, w, 0, -CELL, s + shape[0] * CELL), shape


def fetch():
    """Read the part of each lidar tile that is in the reach, at CELL, into one DEM.
    Get the line of the river and the roads from OpenStreetMap."""
    INPUT.mkdir(exist_ok=True)
    affine, shape = grid()
    dem_path = INPUT / 'dem.tif'
    if not dem_path.exists():
        dem = np.full(shape, np.nan, 'float32')
        west, north = affine.c, affine.f
        for url in TILES:
            with rasterio.open(url) as src:
                # Keep the window on the tile: a read past the edge moves the data.
                window = from_bounds(west, north - shape[0] * CELL, west + shape[1] * CELL,
                                     north, src.transform)
                window = window.round_offsets().round_lengths().intersection(
                    Window(0, 0, src.width, src.height))
                step = round(CELL / src.res[0])
                out = (round(window.height / step), round(window.width / step))
                part = src.read(1, window=window, out_shape=out,
                                resampling=Resampling.average, masked=True)
                left, top = src.window_transform(window) * (0, 0)
                r, c = round((north - top) / CELL), round((left - west) / CELL)
                target = dem[r:r + out[0], c:c + out[1]]
                part = part.filled(np.nan)[:target.shape[0], :target.shape[1]]
                target[:] = np.where(np.isnan(target), part, target)
            print(url.rsplit('/', 1)[1], out)
        with rasterio.open(dem_path, 'w', driver='GTiff', width=shape[1], height=shape[0],
                           count=1, dtype='float32', crs=CRS, transform=affine,
                           nodata=np.nan, compress='deflate', predictor=3, tiled=True) as dst:
            dst.write(dem, 1)
    w, s, e, n = REACH
    box = f'({s - 0.02},{w - 0.02},{n + 0.02},{e + 0.02})'
    for name, ways in (('river', 'way["waterway"="river"]["name"="Carson River"]'),
                       ('roads', f'way["highway"~"^({ROADS})(_link)?$"]')):
        path = INPUT / f'{name}.json'
        if not path.exists():
            query = f'[out:json][timeout:90];{ways}{box};out geom;'
            request = urllib.request.Request(
                OVERPASS, data=urllib.parse.urlencode({'data': query}).encode(),
                headers={'User-Agent': 'map-prep'})
            path.write_bytes(urllib.request.urlopen(request, timeout=120).read())
        print(path)
    print(dem_path)


SEARCH = 20          # metres: the lowest DEM cell this near to a river point is the water
SMOOTH = 150         # metres: river points this near share one median water level
SPACING = 10         # metres between river points
NEIGHBORS = 80       # river points that set the water level of one cell (800 m of river)
COARSE = 20          # cells: the water surface is smooth, so it is made on a coarse grid


def river_points(affine, shape):
    """Points along the river line at SPACING, as rows and columns of the grid."""
    points = []
    for way in json.loads((INPUT / 'river.json').read_text())['elements']:
        xs, ys = transform('EPSG:4326', CRS, [p['lon'] for p in way['geometry']],
                           [p['lat'] for p in way['geometry']])
        xy = np.column_stack([xs, ys])
        along = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(xy, axis=0).T))])
        at = np.arange(0, along[-1], SPACING)
        points.append(np.column_stack([np.interp(at, along, xy[:, 0]),
                                       np.interp(at, along, xy[:, 1])]))
    cols, rows = ~affine * np.concatenate(points).T
    inside = (rows >= 0) & (rows < shape[0]) & (cols >= 0) & (cols < shape[1])
    return rows[inside], cols[inside]


def rem():
    """Height above the river: the DEM less a water surface that follows the river
    down the valley. Returns the REM and the grid."""
    with rasterio.open(INPUT / 'dem.tif') as src:
        dem, affine = src.read(1), src.transform
    rows, cols = river_points(affine, dem.shape)
    # The line from OpenStreetMap is not exactly in the channel.
    low = ndimage.minimum_filter(dem, size=2 * round(SEARCH / CELL) + 1)
    level = low[rows.astype(int), cols.astype(int)]
    tree = cKDTree(np.column_stack([rows, cols]))
    level = np.array([np.median(level[near]) for near in
                      tree.query_ball_point(tree.data, SMOOTH / CELL)])
    # Distance-weighted water level for each cell of a coarse grid, then made fine.
    r, c = np.mgrid[COARSE / 2:dem.shape[0]:COARSE, COARSE / 2:dem.shape[1]:COARSE]
    distance, nearest = tree.query(np.column_stack([r.ravel(), c.ravel()]), k=NEIGHBORS)
    weight = 1 / np.maximum(distance, 1) ** 2
    surface = ((level[nearest] * weight).sum(axis=1) / weight.sum(axis=1)).reshape(r.shape)
    surface = np.asarray(Image.fromarray(surface.astype('float32')).resize(
        dem.shape[::-1], Image.BILINEAR))
    return dem - surface, affine


STEP = 2             # cells of the DEM for each cell of the model (4 m)
PLAIN = 8.0          # metres above the river where the floodplain ends and the plateau starts
HILLS = 1.5          # metres: how much of the land above PLAIN is left, as low hills
BED = -1.0           # metres: the lowest that the channel goes
EXAGGERATION = 28    # height of the model against true height
BASE = 4.0           # metres (before exaggeration) of plate below the river
WATER = 2.0          # metres above the river: the level of the flood
SAMPLES = 256

# Height above the river in metres, and the color there. The river is the lightest and
# the plateau is the darkest, as on the 2024 map.
RAMP = [(-1.0, '#ffffff'), (0.3, '#f4f7fb'), (2.0, '#bcd0e8'), (5.0, '#5a8fcc'),
        (8.0, '#1f5cab'), (40.0, '#184f99')]
WALL = '#113f80'
WATER_COLOR = '#1b1464'

LAMP = {'at': (-0.12, -0.10, 1.3), 'color': (1.0, 0.80, 0.58), 'radius': 0.02,
        'cone': 120, 'room': 0.3, 'room_color': (0.6, 0.75, 1.0), 'gain': 1.15}

# A look is one render. All looks have the same lamp; they differ in water and camera.
# tilt: degrees of the camera from the horizon, 90 is a map.
# heading: the compass direction that a tilted camera looks toward.
LOOKS = {
    'dry': {'tilt': 90, 'heading': 0, 'water': False},
    'flood': {'tilt': 90, 'heading': 0, 'water': True},
    'object': {'tilt': 42, 'heading': 325, 'water': True},
    # As dry, with the shade of the real terrain on the land above the floodplain.
    'hills': {'tilt': 90, 'heading': 0, 'water': False, 'relief': True},
}

# The plate has almost no mountains: 850 m of land above the river is 7 m of plate.
# The hills look gets them back as light only, as the hillshade did in 2024.
RELIEF = 3.0                # height of the real terrain in its light pass, against true
RELIEF_FROM = (5.0, 14.0)   # metres above the river: where the shade starts and is full
RELIEF_STRENGTH = 1.0       # power on the shade: 0 is none


def linear(hex_color):
    c = np.array([int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def model(rem_m):
    """Heights of the model in cells and the color of each point. Below PLAIN the
    height is the REM. Above it the land goes flat, with only low hills left."""
    r = ndimage.zoom(rem_m, 1 / STEP, order=1).clip(min=BED)
    metres = PLAIN * np.tanh(r / PLAIN) + HILLS * np.log1p((r - PLAIN).clip(min=0) / PLAIN)
    stops = np.array([v for v, _ in RAMP])
    colors = np.array([linear(c) for _, c in RAMP])
    color = np.stack([np.interp(r, stops, colors[:, i]) for i in range(3)], -1)
    return metres / CELL * EXAGGERATION, color.astype('float32')


def render(look, heights, color, draft=False, name=None):
    """Start Blender and return the path of the image."""
    name = name or look
    CACHE.mkdir(exist_ok=True)
    paths = {k: str(CACHE / k) for k in ('heights.npy', 'colors.npy')}
    thin = 3 if draft else 1
    np.save(paths['heights.npy'], heights[::thin, ::thin].astype('float32'))
    np.save(paths['colors.npy'], color[::thin, ::thin])
    out = CACHE / f'{name}.png'
    spec = {'heights': paths['heights.npy'], 'colors': paths['colors.npy'], 'out': str(out),
            'step': STEP * thin, 'base': BASE / CELL * EXAGGERATION,
            'wall': linear(WALL).tolist(), 'water_color': linear(WATER_COLOR).tolist(),
            'water': WATER / CELL * EXAGGERATION if LOOKS[look]['water'] else None,
            'tilt': LOOKS[look]['tilt'], 'heading': LOOKS[look]['heading'],
            'pixels': heights.shape[1] // thin, 'samples': 64 if draft else SAMPLES,
            'lamp': LAMP}
    spec_path = CACHE / f'{name}-spec.json'
    spec_path.write_text(json.dumps(spec))
    if not Path(BLENDER).exists():
        raise SystemExit(f'No Blender at {BLENDER}. Set BLENDER.')
    run = subprocess.run([BLENDER, '-b', '--factory-startup', '--python',
                          str(HERE / 'scene.py'), '--', str(spec_path)],
                         capture_output=True, text=True)
    if run.returncode or not out.exists():
        raise SystemExit((run.stdout + run.stderr)[-3000:])
    return out


def write(path, data, affine):
    bands = np.moveaxis(np.atleast_3d(data), -1, 0)
    with rasterio.open(path, 'w', driver='GTiff', width=data.shape[1], height=data.shape[0],
                       count=len(bands), dtype=data.dtype, crs=CRS, transform=affine,
                       compress='deflate', predictor=3 if data.dtype.kind == 'f' else 2,
                       tiled=True) as dst:
        dst.write(bands)


def luminance(path):
    """Linear luminance of a render."""
    c = np.asarray(Image.open(path).convert('RGB'), 'float32') / 255
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return c @ np.array([0.2126, 0.7152, 0.0722], 'float32')


def relief(image, rem_m, draft):
    """Multiply the shade of the real terrain onto a render, above the floodplain only.
    The shade is the light on a white model of the terrain under the same lamp, divided
    by the light on a flat plate, so the falloff of the lamp is not there twice."""
    with rasterio.open(INPUT / 'dem.tif') as src:
        dem = ndimage.zoom(src.read(1), 1 / STEP, order=1)
    white = np.full(dem.shape + (3,), 0.8, 'float32')
    terrain = luminance(render('dry', (dem - dem.min()) / CELL * RELIEF, white, draft,
                               'relief-terrain'))
    flat = luminance(render('dry', np.zeros_like(dem), white, draft, 'relief-flat'))
    shade = (terrain / flat.clip(min=0.02)).clip(0.2, 1.8) ** RELIEF_STRENGTH
    r = ndimage.zoom(rem_m, 1 / STEP, order=1)
    t = ((r - RELIEF_FROM[0]) / (RELIEF_FROM[1] - RELIEF_FROM[0])).clip(0, 1)
    weight = np.asarray(Image.fromarray((t * t * (3 - 2 * t)).astype('float32')).resize(
        image.size, Image.BILINEAR))
    c = np.asarray(image.convert('RGB'), 'float32') / 255
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    c = (c * (1 + weight * (shade - 1))[..., None]).clip(0, 1)
    c = np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
    return Image.fromarray((c * 255).round().astype('uint8'))


def build(looks, draft=False):
    rem_m, affine = rem()
    OUTPUT.mkdir(exist_ok=True)
    if not draft:
        write(OUTPUT / 'carson-rem.tif', rem_m.astype('float32'), affine)
    heights, color = model(rem_m)
    for look in looks:
        image = Image.open(render(look, heights, color, draft))
        if LOOKS[look].get('relief'):
            image = relief(image, rem_m, draft)
        name = f'carson-{look}' + ('-draft' if draft else '')
        if LOOKS[look]['tilt'] == 90 and not draft:    # a map: it has a place
            write(OUTPUT / f'{name}.tif', np.asarray(image.convert('RGB')),
                  affine * Affine.scale(STEP))
        image.thumbnail((1800, 1800), Image.LANCZOS)   # the size that git tracks
        image.save(OUTPUT / f'{name}.png')


if __name__ == '__main__':
    args = sys.argv[1:]
    draft = '--draft' in args
    if args[:1] == ['fetch']:
        fetch()
    else:
        looks = [args[args.index('--look') + 1]] if '--look' in args else list(LOOKS)
        build(looks, draft)
