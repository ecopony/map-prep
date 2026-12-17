"""Backdrops for the Act I maps at national scale, without an OpenTopography key.

    uv run main.py --act-one
    uv run national.py

Made for the RustGIS versions of the maps. Run main.py first: this reads the ocean layer of
output/rainfall.gpkg. Both scripts write to output/ and cache/ in the current directory.
"""
import os

import dotenv
import geopandas as gpd
import numpy as np
import rasterio
from osgeo import gdal
from rasterio import features
from scipy.ndimage import gaussian_filter
from shapely.geometry import box

from mapprep import dem, earthenv, hillshade, raster
from mapprep import natural_earth as ne

dotenv.load_dotenv(dotenv.find_dotenv())
gdal.UseExceptions()

MAP_BOUNDS = (-140, 16.5, -56, 57)
CRS = 'EPSG:5070'
NATIONAL = 3000  # metres per pixel

# Ocean look: raise GENERALIZE_KM for broader shapes, lower RELIEF for a flatter floor.
OCEAN_RES = 2000        # metres
GENERALIZE_KM = 14      # Gaussian sigma for the tint; the relief uses 1.5 times this
RELIEF = 0.07           # share of the tint's brightness that the relief can move
DEPTHS = [-8000, -5500, -4000, -2500, -1000, -200, 0]
BLUES = np.array([[190, 211, 224], [198, 217, 228], [203, 220, 231], [209, 224, 233],
                  [215, 228, 236], [220, 232, 239], [223, 234, 240]], float)


def relief():
    """Multidirectional hillshade with the ocean cut out, and its national copy."""
    elevation = dem.fetch_cop90_public(
        (-140, 16, -56, 57), os.path.join(os.environ['COP90_DIR'], 'cop90_12arcsec.tif'))
    hillshade.from_dem(elevation, 'cache/hillshade_raw.tif', z_factor=3, multi_directional=True)
    with rasterio.open('cache/hillshade_raw.tif') as src:
        shade, profile = src.read(1), src.profile
    ocean = gpd.read_file('output/rainfall.gpkg', layer='ocean')
    shade[features.rasterize(ocean.geometry, out_shape=shade.shape,
                             transform=profile['transform']).astype(bool)] = 0
    rows_per_degree = round(1 / profile['transform'].a)
    shade[int((57 - MAP_BOUNDS[1]) * rows_per_degree):] = 0  # the ocean layer ends here
    profile.update(nodata=0, compress='deflate', tiled=True)
    out = 'output/relief_cop90_12arcsec.tif'
    with rasterio.open(out, 'w', **profile) as dst:
        dst.write(shade, 1)
    raster.build_overviews(out)
    raster.coarsen(out, 'output/relief_national_3km.tif', CRS, NATIONAL, nodata=0)


def woodland():
    earthenv.treecover('output/woodland_treecover.tif', MAP_BOUNDS)
    raster.coarsen('output/woodland_treecover.tif', 'cache/treecover_3km.tif', CRS, NATIONAL,
                   nodata=255)
    with rasterio.open('cache/treecover_3km.tif') as src:
        cover, profile = src.read(1), src.profile
    cover[cover < 15] = 255  # thin cover stays transparent
    profile.update(compress='deflate', tiled=True, blockxsize=256, blockysize=256)
    with rasterio.open('output/treecover_national_3km.tif', 'w', **profile) as dst:
        dst.write(cover, 1)


def ocean_depth():
    """Depth tint with soft sea-floor relief, as one RGB raster."""
    source = dem.fetch_etopo((-178, 2, -25, 75), os.path.join(
        os.environ['ETOPO_DIR'], 'etopo2022_60s_bed_north_america.tif'))
    gdal.Warp('cache/etopo_5070.tif', source, dstSRS=CRS, xRes=OCEAN_RES, yRes=OCEAN_RES,
              resampleAlg='bilinear', outputBounds=(-2700000, -600000, 2600000, 3700000))
    with rasterio.open('cache/etopo_5070.tif') as src:
        depth, profile = np.minimum(src.read(1).astype('float32'), 0), src.profile
    sigma = GENERALIZE_KM * 1000 / OCEAN_RES
    tint = gaussian_filter(depth, sigma)
    rgb = np.stack([np.interp(tint, DEPTHS, BLUES[:, band]) for band in range(3)])
    # Light from the north-west; x25 because the smoothing flattens the slopes.
    gy, gx = np.gradient(gaussian_filter(depth, sigma * 1.5) * 25 / OCEAN_RES)
    azimuth, altitude = np.radians(315), np.radians(45)
    east, north = np.sin(azimuth) * np.cos(altitude), np.cos(azimuth) * np.cos(altitude)
    shade = (np.sin(altitude) - east * gx + north * gy) / np.sqrt(1 + gx**2 + gy**2)
    rgb *= 1 + np.clip((shade - np.sin(altitude)) * RELIEF, -0.04, 0.025)
    profile.update(count=3, dtype='uint8', nodata=None, compress='deflate', tiled=True,
                   blockxsize=256, blockysize=256, photometric='RGB')
    with rasterio.open('output/ocean_depth_rgb.tif', 'w', **profile) as dst:
        dst.write(np.clip(rgb, 0, 255).round().astype('uint8'))


def ocean_wide():
    """One ocean polygon well past the frame, so its edge never shows on the page."""
    ocean = ne.ocean()
    ocean.geometry = ocean.geometry.make_valid()
    merged = gpd.clip(ocean, box(-175, 0, -30, 75)).union_all().segmentize(0.5)
    gpd.GeoDataFrame(geometry=[merged], crs=ocean.crs).to_file(
        'output/ocean_wide.gpkg', layer='ocean_wide', driver='GPKG')


if __name__ == '__main__':
    os.makedirs('cache', exist_ok=True)
    for make in (relief, woodland, ocean_depth, ocean_wide):
        print(make.__name__, flush=True)
        make()
