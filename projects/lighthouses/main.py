"""Lighthouses of Washington, or of the West Coast: the terrain at night, lit by them.

    uv run main.py fetch        # download the terrain and water tiles
    uv run main.py --draft      # small and fast, to look at the light
    uv run main.py              # full size
    uv run main.py --look beams # turning beams, not round glows
    uv run main.py --no-render  # grade again from the renders in cache/
    uv run main.py --sheet coast --look beams      # Washington to California (sheet.py)

Writes output/washington-night.png (or -beams.png), the picture under the sheet; finish.py draws the
title, the names and the key on it in VectorCraft. Reads Copernicus GLO-90 tiles from
~/geospatial-resources. Set BLENDER if Blender is not in the default macOS place.
"""
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image
from pyproj import Transformer
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject, transform_bounds
from scipy import ndimage

import lights
from sheet import NAME, S

BLENDER = os.environ.get('BLENDER') or '/Applications/Blender.app/Contents/MacOS/Blender'
HERE = Path(__file__).resolve().parent
OUTPUT, CACHE = HERE / 'output', HERE / 'cache' / S.cache
DEM = Path.home() / 'geospatial-resources' / 'copernicus-dem-90m'
TILES, MASKS = DEM / 'tiles', DEM / 'water'
IMAGERY = Path.home() / 'geospatial-resources' / 'sentinel-2-worldcover-2021'
if S.imagery != 8:                                 # 80 m is in the folder itself
    IMAGERY = IMAGERY / f'{S.imagery * 10}m'
S2_LIST = 'https://esa-worldcover-s2.s3.amazonaws.com/?list-type=2&prefix='
S2 = 'https://esa-worldcover-s2.s3.amazonaws.com/rgbnir/2021'
SOURCE = 'https://copernicus-dem-90m.s3.amazonaws.com'

CRS, PAGE = S.crs, S.page
WIDTH, HEIGHT, WEST, SOUTH = S.width, S.height, S.west, S.south
APRON = S.apron                                    # km of terrain outside the sheet
EXAGGERATION = S.exaggeration

SUFFIX = {'glow': '', 'beams': '-beams'}             # of the files of each look

AMBER = (1.0, 0.72, 0.30)
RED = (1.0, 0.16, 0.06)
LIME = (0.22, 1.0, 0.36)
LAMP_HEIGHT = S.lamp_height                        # km above the ground, in the model
LAMP_GAIN = {'glow': 1.35, 'beams': 3.4}
MOONLIGHT = {'glow': 1.0, 'beams': 1.35}
SHORE = {'glow': 0.0, 'beams': 0.24}              # brightness of the shoreline
AIR = 1.70                                         # light of a beam in the air
SATURATION = 0.75                                  # of the satellite image
GREEN = 0.05                                       # part of the extra green that stays
CIRCLE = 0.34                                      # a lamp that does not turn / a beam
BEAM = S.beam                                      # degrees, half of the beam
SEED = S.seed                                      # for the direction of the beams
LUMA = np.array([0.2126, 0.7152, 0.0722], 'float32')
MOON = {'azimuth': 315, 'elevation': 40, 'softness': 6, 'sky': 0.35}


PROJECT = Transformer.from_crs('EPSG:4326', CRS, always_xy=True)


def to_sheet(lon, lat):
    """Kilometres from the lower left corner of the sheet."""
    x, y = PROJECT.transform(lon, lat)
    return np.asarray(x) / 1000 - WEST, np.asarray(y) / 1000 - SOUTH


def fetch():
    """Download the elevation tiles and their water masks that are not here yet."""
    def get(job):
        cell, kind, path = job
        name = f'Copernicus_DSM_COG_30_{cell}'
        part = f'{name}_DEM.tif' if kind == 'DEM' else f'AUXFILES/{name}_WBM.tif'
        try:
            path.write_bytes(urllib.request.urlopen(f'{SOURCE}/{name}_DEM/{part}').read())
        except urllib.error.HTTPError as err:
            if err.code != 404:                    # 404: a cell with sea only
                raise
    MASKS.mkdir(parents=True, exist_ok=True)
    jobs = []
    for lat in S.cells[0]:
        for lon in S.cells[1]:
            cell = f'N{lat}_00_W{lon}_00'
            jobs += [(cell, 'DEM', TILES / f'Copernicus_DSM_COG_30_{cell}_DEM.tif'),
                     (cell, 'WBM', MASKS / f'Copernicus_DSM_COG_30_{cell}_WBM.tif')]
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(get, [j for j in jobs if not j[2].exists()]))


def warp(tile, bands, out, affine, **kind):
    """Put a tile on the part of the grid `out` that it covers. 0 or NaN means no data."""
    px = affine.a
    with rasterio.open(tile) as src:
        w, s, e, n = transform_bounds(src.crs, CRS, *src.bounds, densify_pts=41)
        c0, c1 = (int(np.clip((v - affine.c) / px + pad, 0, out.shape[-1]))
                  for v, pad in ((w, -3), (e, 3)))
        r0, r1 = (int(np.clip((affine.f - v) / px + pad, 0, out.shape[-2]))
                  for v, pad in ((n, -3), (s, 3)))
        if c0 >= c1 or r0 >= r1:
            return
        view = out[..., r0:r1, c0:c1]
        part = np.full(view.shape, kind['dst_nodata'], 'float32')
        reproject(rasterio.band(src, bands), part, dst_crs=CRS,
                  dst_transform=affine * affine.translation(c0, r0), **kind)
    empty = np.isnan(part) if np.isnan(kind['dst_nodata']) else part <= 0
    view[~empty] = part[~empty]


def mosaic(folder, step, empty, resampling):
    """Tiles on a grid of `step` km that covers the sheet and its apron."""
    path = CACHE / f'{folder.name}-{step}.npy'
    if path.exists():
        return np.load(path)
    shape = (round((HEIGHT + 2 * APRON) / step), round((WIDTH + 2 * APRON) / step))
    affine = from_origin((WEST - APRON) * 1000, (SOUTH + HEIGHT + APRON) * 1000,
                         step * 1000, step * 1000)
    out = np.full(shape, empty, 'float32')
    for lat in S.cells[0]:
        for lon in S.cells[1]:
            for tile in folder.glob(f'*_N{lat}_00_W{lon}_*.tif'):
                warp(tile, 1, out, affine, dst_nodata=np.nan, resampling=resampling)
    np.save(path, out)
    return out


def fetch_imagery():
    """Download the Sentinel-2 mosaic of 2021 at 80 m: the overview, not the 10 m image."""
    IMAGERY.mkdir(parents=True, exist_ok=True)

    def get(cell):
        path = IMAGERY / f'{cell}.tif'
        url = f'{S2}/{cell[:3]}/ESA_WorldCover_10m_2021_v200_{cell}_S2RGBNIR.tif'
        if path.exists():
            return
        if urllib.request.urlopen(f'{S2_LIST}{url.split(".com/")[1]}').read().count(b'<Key>') == 0:
            return                                 # a cell with sea only
        with rasterio.open('/vsicurl/' + url) as src:
            size = src.width // S.imagery
            data = src.read([1, 2, 3], out_shape=(3, size, size))
            profile = {**src.profile, 'width': size, 'height': size, 'count': 3,
                       'transform': src.transform * src.transform.scale(S.imagery), 'blockxsize': 256,
                       'blockysize': 256}
        with rasterio.open(path, 'w', **profile) as dst:
            dst.write(data)
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(get, [f'N{lat}W{lon}' for lat in S.cells[0]
                            for lon in S.cells[1]]))


def imagery(w, h):
    """Reflectance of the ground on the pixels of the sheet, 0 to 1, and where it exists."""
    path = CACHE / f'imagery-{w}.npy'
    if path.exists():
        return np.load(path)
    px = WIDTH * 1000 / w
    affine = from_origin(WEST * 1000, (SOUTH + HEIGHT) * 1000, px, px)
    out = np.zeros((3, h, w), 'float32')
    for tile in sorted(IMAGERY.glob('*.tif')):
        warp(tile, [1, 2, 3], out, affine, src_nodata=0, dst_nodata=0,
             resampling=Resampling.bilinear)
    out = np.moveaxis(out, 0, -1) / 10000
    np.save(path, out)
    return out


def terrain(step):
    """Metres above the sea. The DEM is of the tree tops, so clearings and stands of trees
    are noise at this scale: smooth the low land, and leave the mountains sharp."""
    z = mosaic(TILES, step, 0.0, Resampling.bilinear)
    soft = ndimage.gaussian_filter(z, 0.22 / step)
    sharp = (ndimage.gaussian_filter(z, 1.5 / step) / 700).clip(0, 1)
    return np.where(z <= 0, 0, soft + (z - soft) * sharp)


def water(step):
    """1 for sea, lake or river, 0 for land. Ponds and pieces of narrow rivers under
    S.pond km2 are left out: at this scale they are black specks."""
    kinds = mosaic(MASKS, step, 1.0, Resampling.nearest)
    label, _ = ndimage.label(kinds > 0, structure=np.ones((3, 3)))
    size = np.bincount(label.ravel())
    size[0] = 0
    return (size[label] * step ** 2 > S.pond).astype('float32')


def shoreline(sea, step, w, h):
    """A line 3 pixels wide on the shore of the sea, 0 to 1. Rivers, lakes and channels
    narrower than 2 x S.channel get none: two lines so near make a bright thread."""
    kinds = mosaic(MASKS, step, 1.0, Resampling.nearest)
    wide = ndimage.binary_opening(kinds == 1, np.ones((3, 3)), iterations=round(S.channel / step))
    near = ndimage.binary_dilation(wide, iterations=max(2, round(0.3 / step)))
    a = round(APRON / step)
    near = Image.fromarray(near[a:-a, a:-a].astype('float32')).resize((w, h), Image.BILINEAR)
    soft = ndimage.gaussian_filter(sea, 1.0)
    return (4 * soft * (1 - soft)).clip(0, 1) ** 1.5 * np.asarray(near).clip(0, 1)


def sector(start, end, color, reach, soft=1.5):
    """Light in the directions from start to end, clockwise. None, None: all directions."""
    if start is None:
        return {'beam': None, 'half': 180, 'soft': soft, 'color': color, 'range': reach,
                'gain': CIRCLE, 'air': 0}
    width = (end - start) % 360
    return {'beam': (start + width / 2) % 360, 'half': width / 2, 'soft': soft, 'color': color,
            'range': reach, 'gain': CIRCLE, 'air': 0}


def beam(angle, color, reach):
    return {'beam': angle % 360, 'half': BEAM, 'soft': 0.35 * BEAM, 'color': color,
            'range': reach, 'gain': 1, 'air': AIR}


def pattern(name, colors, reach, rng):
    """The light of one lamp at one moment: beams if it turns, or else a circle."""
    hidden = lights.HIDDEN.get(name)
    if name in lights.TURNS:
        while True:                                # a direction in which it can be seen
            a = rng.uniform(0, 360)
            if hidden is None or (a - hidden[0]) % 360 > (hidden[1] - hidden[0]) % 360:
                break
        if name == 'Point Wilson':                 # steady white, and 3 red flash panels
            return [sector(None, None, AMBER, reach)] + [
                beam(a + turn, RED, reach) for turn in (0, 120, 240)]
        if colors == 'WR':                         # one side of the lens is red
            return [beam(a, AMBER, reach), beam(a + 180, RED, reach)]
        if colors == 'WWR':                        # two white flashes, then a red one
            return [beam(a, AMBER, reach), beam(a + 120, AMBER, reach),
                    beam(a + 240, RED, reach)]
        return [beam(a, LIME if colors == 'G' else AMBER, reach)]
    if name == 'Patos Island':
        (a, b), (c, d) = lights.PATOS_RED
        red = lights.PATOS_RED_RANGE * 1.852
        return [sector(d, a, AMBER, reach), sector(a, b, RED, red),
                sector(b, c, AMBER, reach), sector(c, d, RED, red)]
    color = {'R': RED, 'G': LIME}.get(colors, AMBER)
    return [sector(hidden[1], hidden[0], color, reach) if hidden
            else sector(None, None, color, reach)]


def lamp_specs(z, step, look):
    out, rng = [], np.random.default_rng(SEED)
    for name, lon, lat, reach, colors in lights.on(NAME):
        if not reach:
            continue
        x, y = (float(v) for v in to_sheet(lon, lat))
        row, col = int((HEIGHT + APRON - y) / step), int((x + APRON) / step)
        ground = float(z[row, col]) / 1000 * EXAGGERATION
        if look == 'beams':
            parts = pattern(name, colors, reach / 1000, rng)
        else:                                      # a white flash, then a red one
            red = {'WR': 0.28, 'WWR': 0.2, 'R': 1}.get(colors, 0)
            color = (1 - red) * np.array(AMBER) + red * np.array(RED)
            color = LIME if colors == 'G' else color
            parts = [{**sector(None, None, color, reach / 1000), 'gain': 1}]
        for part in parts:
            out.append({**part, 'name': name, 'x': x, 'y': y, 'z': ground + LAMP_HEIGHT,
                        'lift': LAMP_HEIGHT, 'radius': 0.12 if part['air'] else 0.35,
                        'color': [float(c) for c in part['color']],
                        'power': 100.0 * part['gain'], 'share': 1 / len(parts)})
    return out


def render(z, step, pixels, samples, look):
    np.save(CACHE / 'heights.npy', (z.clip(min=0) / 1000 * EXAGGERATION).astype('float32'))
    spec = {'heights': str(CACHE / 'heights.npy'), 'step': step, 'x0': -APRON, 'y0': -APRON,
            'width': WIDTH, 'height': HEIGHT, 'pixels': pixels, 'samples': samples,
            'lights': lamp_specs(z, step, look), 'moon': MOON,
            'lamps': str(CACHE / f'lamps-{look}-{pixels[0]}')}
    moon = CACHE / f'moon-{pixels[0]}'             # the same for each look
    if not moon.with_suffix('.npy').exists():
        spec['moonlight'] = str(moon)
    (CACHE / 'spec.json').write_text(json.dumps(spec, indent=1))
    run = subprocess.run([BLENDER, '-b', '--factory-startup', '--python',
                          str(HERE / 'scene.py'), '--', str(CACHE / 'spec.json')],
                         capture_output=True, text=True)
    if run.returncode or 'Error' in run.stderr:
        raise SystemExit((run.stdout + run.stderr)[-3000:])


def to_srgb(c):
    c = c.clip(0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def ground_color(w, h):
    """The satellite image as paint for the model, about 0 to 1.2.

    Forest reflects only 2 to 3 percent of the light, so its true color under a lamp is
    black. The curve lifts the dark ground and keeps the hue. The mosaic has holes in the
    brightest snow and no open sea: holes take the color of the nearest pixel, and
    grade() paints all the water.
    """
    img = imagery(w, h)
    hole = (img <= 0).any(axis=2)
    near = ndimage.distance_transform_edt(hole, return_distances=False, return_indices=True)
    img = img[near[0], near[1]]
    y = (img @ LUMA)[..., None].clip(1e-4)
    # Forest is too green under a yellow lamp. Only the green above the other bands goes
    # down, so sand, towns and snow keep their color.
    img = img.copy()
    img[..., 1] -= (1 - GREEN) * (img[..., 1] - img[..., [0, 2]].max(axis=2)).clip(0)
    color = y + (img - y) * SATURATION
    return (color / y * 0.80 * (y / 0.11) ** 0.62).clip(0, 1.25)


def to_linear(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def grade(z, sea, look, w):
    """Lamps + moon, times the color of land and water, plus the glow in the air."""
    lamps, moon = np.load(CACHE / f'lamps-{look}-{w}.npy'), np.load(CACHE / f'moon-{w}.npy')
    h = lamps.shape[0]
    inner = z.shape[1] * APRON / (WIDTH + 2 * APRON)
    a = round(inner)
    sea = sea[a:-a, a:-a]
    # Blur, enlarge, then make the edge sharp again: a smooth shore with no stair steps.
    sea = Image.fromarray(ndimage.gaussian_filter(sea, 0.8)).resize((w, h), Image.BICUBIC)
    sea = ((np.asarray(sea) - 0.5) * 3 + 0.5).clip(0, 1)[..., None]
    land_color = ground_color(w, h)
    sea_color = np.array([0.29, 0.300, 0.385])
    night = np.array([0.0085, 0.0150, 0.0275])        # the moon on flat land
    ground = land_color * (1 - sea) + sea_color * sea
    # Moonlight shows brightness and little color.
    gray = (land_color @ LUMA)[..., None]
    dim = (0.65 * gray + 0.35 * land_color) / 0.42
    moon = moon.mean(axis=2, keepdims=True) / 0.8
    night = night * MOONLIGHT[look] * S.moon
    img = lamps * LAMP_GAIN[look] * S.lamps * ground + moon ** 1.6 * night * (dim * (1 - sea) + 0.30 * sea)

    if SHORE[look]:
        line = shoreline(sea[..., 0], (WIDTH + 2 * APRON) / z.shape[1], w, h)[..., None]
        img += SHORE[look] * line * np.array([0.80, 0.95, 1.0])

    px = w / WIDTH                                 # pixels in 1 km
    for s in lamp_specs(z, (WIDTH + 2 * APRON) / z.shape[1], look):
        r = S.glow * s['range'] ** 0.5
        far = max(s['range'], 5 * r)               # the glow is under 0.00001 there
        x, y = s['x'] * px, (HEIGHT - s['y']) * px
        r0, c0 = max(0, int(y - far * px)), max(0, int(x - far * px))
        part = img[r0:int(y + far * px) + 1, c0:int(x + far * px) + 1]
        rows, cols = np.mgrid[r0:r0 + part.shape[0], c0:c0 + part.shape[1]].astype('float32')
        east, south = (cols - x) / px, (rows - y) / px
        d = np.hypot(east, south)
        halo = 0.9 * np.exp(-(d / (0.16 * r)) ** 2) + 0.10 * np.exp(-d / (0.45 * r))
        core = 3.0 * np.exp(-(d / (0.075 * r)) ** 2)
        halo, core = halo * s['share'], core * s['share']
        if s['air']:                               # the beam in the sea air
            off = (np.degrees(np.arctan2(east, -south)) - s['beam'] + 180) % 360 - 180
            soft = s['soft']
            wedge = ((s['half'] + soft - abs(off)) / (2 * soft)).clip(0, 1)
            wedge = wedge * wedge * (3 - 2 * wedge)
            fade = (1 - d / s['range']).clip(0) ** 1.2 / (1 + d / (7 * S.glow))
            halo = 0.5 * halo + s['air'] * wedge * fade
        part += halo[..., None] * np.array(s['color']) + core[..., None] * [1, 0.9, 0.7]
    img = 1 - np.exp(-1.25 * img)                  # soft shoulder: no hard white
    out = to_srgb(img) * 255 + np.random.default_rng(1).normal(0, 0.8, img.shape)
    return Image.fromarray(out.clip(0, 255).round().astype('uint8'))


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    OUTPUT.mkdir(exist_ok=True)
    if 'fetch' in sys.argv:
        fetch()
        return fetch_imagery()
    draft = '--draft' in sys.argv
    look = sys.argv[sys.argv.index('--look') + 1] if '--look' in sys.argv else 'glow'
    step, pixels = S.draft if draft else S.full
    z = terrain(step)
    if '--no-render' not in sys.argv:
        render(z, step, pixels, 64 if draft else 256, look)
    grade(z, water(step), look, pixels[0]).save(
        CACHE / f'draft-{look}.png' if draft else OUTPUT / f'{S.picture}{SUFFIX[look]}.png')


if __name__ == '__main__':
    main()
