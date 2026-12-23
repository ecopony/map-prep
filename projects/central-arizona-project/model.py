"""The ground, the wall and the water of map 8 as shapes for a 3D scene.

    uv run model.py [--cell 0.7]

Writes output/model.npz in page points: x is page x, s is the depth of the ground (flat page
y / TILT), z is the height. A camera at asin(TILT) above the horizon then gives page.py again:
page y = s * TILT - z * UP.
"""
import argparse
import math
import os
from pathlib import Path

import dotenv
import numpy as np
import pandas as pd
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.spatial import cKDTree

import page
from relief import CELL, elevation, tiles

dotenv.load_dotenv(dotenv.find_dotenv())
OUT = Path(__file__).parent / 'output'
UP = math.sqrt(1 - page.TILT ** 2)     # page height of one unit of z
LAKE = 448
LAND = 7                               # height factor of the land; the wall has about 200
SMOOTH = 750                           # metres of blur, for calm slopes
WIDE = 60000                           # metres; only shapes smaller than this stand up
EDGE = 60                              # points of land outside the page


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--cell', type=float, default=.7, help='points between two grid lines')
    c = parser.parse_args().cell
    w, h = page.WIDTH * 72, page.HEIGHT * 72
    x = np.arange(-EDGE, w + EDGE + c, c)
    s = np.arange(-EDGE, h + EDGE + c * page.TILT, c * page.TILT) / page.TILT
    gx, gs = np.meshgrid(x, s)
    ground = page.to_ground(np.column_stack((gx.ravel(), gs.ravel() * page.TILT)))
    dem, x0, y1 = elevation(tiles(Path(os.environ['COP90_DIR']) / 'tiles', False))
    # Without the wide shapes the plateau does not lift the far half of the page.
    dem = gaussian_filter(dem, SMOOTH / CELL)
    rough = dem[::10, ::10]
    wide = gaussian_filter(rough, WIDE / CELL / 10, mode='nearest')

    def height(xy):
        at = np.array([(y1 - xy[:, 1]) / CELL - .5, (xy[:, 0] - x0) / CELL - .5])
        high = map_coordinates(dem, at, order=1, mode='nearest')
        low = map_coordinates(wide, (at - 4.5) / 10, order=1, mode='nearest')
        return (high - low) * LAND / page.METERS
    line = pd.read_csv(OUT / 'profile.csv')
    xy = line[['x', 'y']].to_numpy(float)
    # The canal is height 0, so that its base is where the flat sheet has it.
    canal = height(xy)
    even = np.convolve(np.pad(canal, 20, 'edge'), np.ones(41) / 41, 'valid')
    far, near = cKDTree(xy).query(ground)
    z = height(ground) - even[near] * np.exp(-(far / 45000) ** 2)
    z = z.reshape(gx.shape).astype('float32')
    foot = page.to_points(xy)
    level = (line.level_ft.to_numpy() - LAKE) * page.FOOT_UP
    print('grid', z.shape, 'land', z.min().round(1), 'to', z.max().round(1), 'points,',
          'along the canal', (canal - even).min().round(1), 'to', (canal - even).max().round(1))
    np.savez(OUT / 'model.npz', z=z, x0=x[0], s0=s[0], cell=c, up=UP, tilt=page.TILT,
             foot=np.column_stack((foot[:, 0], foot[:, 1] / page.TILT)), level=level / UP,
             plant=line.plant_number.to_numpy(), stamp=page.STAMP)


if __name__ == '__main__':
    main()
