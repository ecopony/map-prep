"""The land around Owens Lake as a cut block for Blender (map 9).

    uv run block.py

Reads the files of main.py and writes output/block.npz in page points of page.LAKE, for
owens_scene.py: height 0 is the lake level of February 1913. The basin is as much too deep as the
wall is too high (page.EXAGGERATION). Above the lake the heights are pressed, because the
mountains at that factor would hide everything: no height scale is true there.
"""
import math
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import geometry_mask
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates

import page

OUT = Path(__file__).parent / 'output'
UP = math.sqrt(1 - page.TILT ** 2)     # as in model.py of map 8
LEVEL = 3577 / 3.28084                 # metres, February 1913
CEILING, RISE = 2300, 4.5              # metres of height left for the mountains, and first slope


def main():
    lake = gpd.read_file(OUT / 'owens_aqueduct.gpkg', layer='lake_1913')
    with rasterio.open(OUT / 'lake_dem.tif') as f:
        z, to = f.read(1), f.transform
    wet = ~geometry_mask(lake.geometry, z.shape, to)
    # The dust-control ponds have walls a metre high. At this factor they would be ridges.
    depth = np.clip(LEVEL - z, 0, None) * wet
    weight = gaussian_filter(wet.astype(float), 9)
    depth = np.where(wet, gaussian_filter(depth, 9) / np.maximum(weight, .01), 0)
    shore = np.clip(distance_transform_edt(wet) / 8, 0, 1)
    depth *= shore * (2 - shore)
    print(f'depth of the bed: {depth.max() * 3.28084:.0f} ft; the survey of 1913 has 29.6')
    high = np.clip(gaussian_filter(z, 1.2) - LEVEL, 0, None)
    out = np.where(wet, -depth * page.EXAGGERATION, CEILING * (1 - np.exp(-high * RISE / CEILING)))
    # Points of height in the scene. The camera shows UP of each one on the page.
    out = out / page.LAKE.meters / UP

    def read(grid, x, y, order=1):
        return map_coordinates(grid, [(to.f - y) / to.a - .5, (x - to.c) / to.a - .5], order=order)
    x0, y0, x1, y1 = page.BLOCK
    e, n = np.meshgrid(np.arange(x0, x1 + 1, 40.), np.arange(y0, y1 + 1, 40.))
    flat = page.LAKE.to_points(np.column_stack((e.ravel(), n.ravel())))
    xyz = np.column_stack((flat[:, 0], -flat[:, 1] / page.TILT, read(out, e, n).ravel()))
    line = pd.read_csv(OUT / 'profile.csv')
    inside = line.x.between(x0, x1) & line.y.between(y0, y1)
    ax, ay = line.x[inside].to_numpy(), line.y[inside].to_numpy()
    pipe = page.LAKE.to_points(np.column_stack((ax, ay)))
    pipe = np.column_stack((pipe[:, 0], -pipe[:, 1] / page.TILT, read(out, ax, ay)))
    np.savez(OUT / 'block.npz', xyz=xyz.reshape(*e.shape, 3), pipe=pipe, up=UP, tilt=page.TILT,
             salt=read(gaussian_filter(wet.astype(float), 1), e, n), stamp=page.LAKE.stamp)
    print('factor', round(page.EXAGGERATION), 'heights, points', out.min().round(), out.max().round())


if __name__ == '__main__':
    main()
