"""Large rivers of the lower 48 with their average flow, for Rivers by Discharge.

    uv run main.py [--out rivers.gpkg]

Reads the HydroRIVERS shapefile for North America (HYDROSHEDS_DIR) and writes the layer
`rivers_by_discharge`. Needs no GDAL library: geopandas reads and writes with pyogrio.
"""
import argparse
import os
from pathlib import Path

import dotenv
import geopandas as gpd

dotenv.load_dotenv(dotenv.find_dotenv())

SOURCE = 'HydroRIVERS_v10_na/HydroRIVERS_v10_na_shp/HydroRIVERS_v10_na.shp'
WINDOW = (-135, 18, -58, 56)  # the lower 48 and the land a national sheet shows around it

# A reach is kept for its flow or for its basin. Flow alone drops the Rio Grande and the
# Gila (40 to 70 m3/s), which carry less than hundreds of short eastern streams.
MIN_FLOW = 300      # m3/s
MIN_BASIN = 40000   # km2

# MAIN_RIV is the id of the reach at the mouth, so it names a whole river system.
ST_LAWRENCE, MISSISSIPPI = 70367865, 70814357
# Basin of the St. Lawrence system where Lake Ontario ends. Bigger than 150,000 km2 and
# smaller than this is a line through a Great Lake or a channel between two of them.
LAKES_FROM, LAKES_TO = 150000, 742950
# Basin of the Mississippi a little above New Orleans. Below it the delta is narrower
# than the river is drawn.
DELTA = 3178200

M3S_TO_MAF = 0.025585  # 1 m3/s for a year, in million acre-feet


def rivers(folder):
    path = Path(folder) / SOURCE
    if not path.exists():
        raise SystemExit(f'No {path}. Set HYDROSHEDS_DIR; get the file at hydrosheds.org.')
    g = gpd.read_file(path, bbox=WINDOW, columns=[
        'HYRIV_ID', 'MAIN_RIV', 'UPLAND_SKM', 'DIS_AV_CMS'],
        where=f'DIS_AV_CMS >= {MIN_FLOW} OR UPLAND_SKM >= {MIN_BASIN}')
    st_lawrence = g.MAIN_RIV == ST_LAWRENCE
    in_lakes = st_lawrence & g.UPLAND_SKM.between(LAKES_FROM, LAKES_TO, inclusive='left')
    delta = (g.MAIN_RIV == MISSISSIPPI) & (g.UPLAND_SKM > DELTA)
    g = g[~in_lakes & ~delta].copy()
    # Natural Earth draws the St. Lawrence below Cornwall as sea, so a finish that cuts
    # rivers at the coast must leave this one whole.
    g['estuary'] = (g.MAIN_RIV == ST_LAWRENCE) & (g.UPLAND_SKM >= LAKES_TO)
    g['maf_yr'] = (g.DIS_AV_CMS * M3S_TO_MAF).round(2)
    g = g.rename(columns={'HYRIV_ID': 'hyriv_id', 'MAIN_RIV': 'main_riv',
                          'UPLAND_SKM': 'basin_km2', 'DIS_AV_CMS': 'flow_cms'})
    return g[['hyriv_id', 'main_riv', 'basin_km2', 'flow_cms', 'maf_yr', 'estuary',
              'geometry']]


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', type=Path,
                    default=Path(__file__).resolve().parent / 'output' / 'rivers.gpkg')
    args = ap.parse_args()
    folder = os.environ.get('HYDROSHEDS_DIR')
    if not folder:
        raise SystemExit('Set HYDROSHEDS_DIR.')
    args.out.parent.mkdir(parents=True, exist_ok=True)
    layer = rivers(folder)
    layer.to_file(args.out, layer='rivers_by_discharge', driver='GPKG')
    print(f'{len(layer)} reaches, {layer.flow_cms.min():.0f} to {layer.flow_cms.max():.0f} m3/s')
