"""The gray relief below map 9, already in the oblique view of page.py.

    uv run relief.py [--fetch] [--ppi 300]

Reads Copernicus GLO-90 tiles (COP90_DIR/tiles); --fetch downloads the missing ones, with no
key. Writes output/relief.png: white is light, middle gray is flat ground.
"""
import argparse
import math
import os
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import dotenv
import numpy as np
import rasterio
from PIL import Image
from PIL.PngImagePlugin import PngInfo
from pyproj import Transformer
from rasterio.merge import merge
from rasterio.warp import Resampling, reproject
from scipy.ndimage import gaussian_filter, map_coordinates

import page

dotenv.load_dotenv(dotenv.find_dotenv())
OUT = Path(__file__).parent / 'output'
CELL = 90
URL = 'https://copernicus-dem-90m.s3.amazonaws.com/{0}/{0}.tif'
LIGHT = page.VIEW - 45                 # from the upper left of the page
# Blur in metres, weight, height factor: fine ridges, ranges, and the large shapes.
SIZES = ((320, .34, 2.0), (1200, .38, 3.6), (4500, .28, 8))


def ground_of_page():
    w, h = page.W, page.H
    return page.MAIN.to_ground([(x, y) for x in np.linspace(-9, w + 9, 60)
                           for y in np.linspace(-9, h + 9, 80)])


def get(path):
    part = path.with_suffix('.part')
    try:
        urllib.request.urlretrieve(URL.format(path.stem), part)
        part.rename(path)
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        print('all sea, no tile:', path.stem)


def tiles(folder, fetch):
    lon, lat = Transformer.from_crs(page.CRS, 4326, always_xy=True).transform(*ground_of_page().T)
    paths = [folder / f'Copernicus_DSM_COG_30_N{south:02d}_00_W{-west:03d}_00_DEM.tif'
             for south, west in sorted({(math.floor(a), math.floor(b)) for a, b in zip(lat, lon)})]
    missing = [p for p in paths if not p.exists()]
    if missing and fetch:
        folder.mkdir(parents=True, exist_ok=True)
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(get, missing))
    elif missing:
        print(len(missing), 'tiles are missing: all sea, or run with --fetch')
    return [p for p in paths if p.exists()]


def elevation(paths):
    ground = ground_of_page()
    x0, y0 = ground.min(0) - 20000
    x1, y1 = ground.max(0) + 20000
    size = math.ceil((y1 - y0) / CELL), math.ceil((x1 - x0) / CELL)
    to = rasterio.transform.from_origin(x0, y1, CELL, CELL)
    data, at = merge([str(p) for p in paths])
    out = np.zeros(size, np.float32)
    reproject(data[0], out, src_transform=at, src_crs=4326, dst_transform=to, dst_crs=page.CRS,
              resampling=Resampling.bilinear)
    return out, x0, y1


def light(z, azimuth, altitude, factor):
    down, right = np.gradient(z * factor, CELL)
    a, h = math.radians(azimuth), math.radians(altitude)
    toward = right * math.sin(a) - down * math.cos(a)
    return (math.sin(h) - math.cos(h) * toward) / np.sqrt(1 + right ** 2 + down ** 2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fetch', action='store_true')
    parser.add_argument('--ppi', type=int, default=300)
    args = parser.parse_args()
    z, x0, y1 = elevation(tiles(Path(os.environ['COP90_DIR']) / 'tiles', args.fetch))
    print('elevation', z.shape, f'{z.min():.0f} to {z.max():.0f} m')
    shade = np.zeros_like(z)
    for blur, weight, factor in SIZES:
        smooth = gaussian_filter(z, blur / CELL)
        one = .6 * light(smooth, LIGHT, 45, factor)
        for turn in (-70, 70, 180):    # weak light from the sky, so no slope is black
            one += .4 / 3 * light(smooth, LIGHT + turn, 60, factor)
        flat = .6 * math.sin(math.radians(45)) + .4 * math.sin(math.radians(60))
        shade += weight * (one - flat)
    w, h = page.WIDTH * args.ppi, page.HEIGHT * args.ppi
    px, py = np.meshgrid((np.arange(w) + .5) * 72 / args.ppi, (np.arange(h) + .5) * 72 / args.ppi)
    ground = page.MAIN.to_ground(np.column_stack((px.ravel(), py.ravel())))
    at = [(y1 - ground[:, 1]) / CELL - .5, (ground[:, 0] - x0) / CELL - .5]
    view = map_coordinates(shade, at, order=1).reshape(h, w)
    print('shade, 2nd to 98th percentile', np.percentile(view, [2, 50, 98]).round(3))
    OUT.mkdir(exist_ok=True)
    info = PngInfo()
    info.add_text('page', page.MAIN.stamp)
    Image.fromarray(np.uint8(np.clip(127.5 + 255 * view, 0, 255))).save(
        OUT / 'relief.png', pnginfo=info)


if __name__ == '__main__':
    main()
