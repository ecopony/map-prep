"""Context layers for the Colorado sheet, cut to the page, for the RustGIS base map (map 6).

    uv run basemap.py

Reads Natural Earth (NATURAL_EARTH_DIR), HydroRIVERS (HYDROSHEDS_DIR) and the Copernicus
elevation (COP90_DIR); writes output/basemap.gpkg and output/elevation.tif. RustGIS makes
the relief from the elevation.
"""
import os
from pathlib import Path

import dotenv
import geopandas as gpd
import rasterio
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.warp import reproject

import page

dotenv.load_dotenv(dotenv.find_dotenv())
OUT = Path(__file__).parent / 'output'
EDGE = 60_000      # metres of data past the page, so that no layer ends inside it
CELL = 300         # metres: near the resolution of the source, about 245 pixels an inch
MIN_BASIN = 4000   # km2: smaller rivers are left out
# Natural Earth has more than one point for some places; the names pick the ones that take water.
CITIES = ('Denver', 'Salt Lake City', 'Las Vegas', 'Los Angeles', 'San Diego', 'Phoenix',
          'Tucson', 'Albuquerque', 'Mexicali')


def main():
    ne, frame = Path(os.environ['NATURAL_EARTH_DIR']), page.PAGE.buffer(EDGE, join_style='mitre')
    window = tuple(gpd.GeoSeries([frame], crs=page.CRS).to_crs(4326).total_bounds)

    def cut(folder, where=None, **kw):
        g = gpd.read_file(ne / folder, bbox=window, **kw)
        g = g if where is None else g[where(g)]
        # Cut in degrees first: UTM has no answer for places far from its center.
        return g.clip(window).to_crs(page.CRS).clip(frame)

    states = cut('StatesProvinces/ne_10m_admin_1_states_provinces')[['adm0_a3', 'name', 'geometry']]
    layers = {
        'ocean': cut('Ocean/ne_10m_ocean')[['geometry']],
        'states': states[states.adm0_a3 == 'USA'],
        'mexico': states[states.adm0_a3 == 'MEX'],
        'lakes': cut('Lakes/ne_10m_lakes')[['name', 'scalerank', 'geometry']],
        'cities': cut('PopulatedPlaces/ne_50m_populated_places_simple', lambda g: g.name.isin(CITIES))
        [['name', 'geometry']],
    }
    # The border alone, without the coast: where the states and Mexico touch.
    border = layers['states'].union_all().boundary.intersection(layers['mexico'].union_all().buffer(500))
    layers['border'] = gpd.GeoDataFrame(geometry=[border], crs=page.CRS)
    rivers = gpd.read_file(
        Path(os.environ['HYDROSHEDS_DIR']) / 'HydroRIVERS_v10_na/HydroRIVERS_v10_na_shp/HydroRIVERS_v10_na.shp',
        bbox=window, columns=['HYRIV_ID', 'MAIN_RIV', 'UPLAND_SKM'], where=f'UPLAND_SKM >= {MIN_BASIN}')
    colorado = rivers.loc[rivers[rivers.within(gpd.GeoSeries.from_xy([-115], [32.2]).buffer(.5)[0])]
                          .UPLAND_SKM.idxmax(), 'MAIN_RIV']
    rivers['colorado'] = rivers.MAIN_RIV == colorado
    layers['rivers'] = rivers.to_crs(page.CRS).clip(frame).drop(columns='MAIN_RIV')

    path = OUT / 'basemap.gpkg'
    path.unlink(missing_ok=True)
    for name, g in layers.items():
        g.to_file(path, layer=name)
        print(name, len(g))
    print('cities:', sorted(layers['cities'].name), '| basin rivers:', int(rivers.colorado.sum()))

    left, bottom, right, top = frame.bounds
    shape = int((top - bottom) / CELL), int((right - left) / CELL)
    with rasterio.open(Path(os.environ['COP90_DIR']) / 'cop90_12arcsec.tif') as src, rasterio.open(
            OUT / 'elevation.tif', 'w', driver='GTiff', height=shape[0], width=shape[1], count=1,
            dtype='float32', crs=page.CRS, transform=from_origin(left, top, CELL, CELL),
            compress='deflate', predictor=3, tiled=True) as dst:
        # Cubic: bilinear leaves the grid of the source visible in a hillshade.
        reproject(rasterio.band(src, 1), rasterio.band(dst, 1), resampling=Resampling.cubic)
        print('elevation', dst.shape)


if __name__ == '__main__':
    main()
