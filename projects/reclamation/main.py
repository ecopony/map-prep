"""Bureau of Reclamation reservoirs and canals, for Reservoirs (Water in the West, map 5) and the
regional maps after it.

    uv run main.py [--fetch] [--out reclamation.gpkg]

Reads the two Reclamation layers (USBR_DIR) and the National Inventory of Dams (NID_DIR)
and writes `reservoirs`, `other_reservoirs`, `canals_main` and `canals_minor`. --fetch downloads the sources
first. Needs no GDAL library: geopandas reads and writes with pyogrio.
"""
import argparse
import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

import dotenv
import geopandas as gpd
import numpy as np
import pandas as pd

dotenv.load_dotenv(dotenv.find_dotenv())

# Public feature services of Reclamation's asset registry (catalog items 72727 and 72731
# at data.usbr.gov). A request returns 2000 features at most, so they come in pages.
SERVICES = 'https://services1.arcgis.com/ixD30sld6F8MQ7V5/arcgis/rest/services'
LAYERS = ('ReclamationDams', 'ReclamationConveyanceLines')
NID_CSV = 'https://nid.sec.usace.army.mil/api/nation/csv'

CRS = 5070
NEAR = 8000         # metres: how far a dam of the same name can be in the inventory
MIN_STORAGE = 1e4   # acre-feet: smaller reservoirs are left out
MAIN_MILES = 25     # a named canal this long in total is a main canal
OTHER_STORAGE = 1e5  # acre-feet: the floor for the reservoirs of other owners
SAME_LAKE = 60000    # metres: records this near with the same storage are one reservoir
LOW_FT, LOW_AF = 45, 2.5e5   # lower and larger than this: a natural lake
TWIN = 5000          # metres: records this near with storage within TWIN_SHARE are one lake
TWIN_SHARE = 0.01

# Reservoirs that store water for irrigation, where the inventory does not list it.
IRRIGATION = {
    'ID00274': 'American Falls: usbr.gov/pn/programs/ea/idaho/americanfalls/finalea.pdf',
    'OR00276': 'Wickiup: usbr.gov/projects/index.php?id=91',
    'MT00576': 'Yellowtail: authorized purposes, usbr.gov/gp/mtao/yellowtail',
    'AZ10308': 'Bartlett: usbr.gov/lc/phoenix/AZ100/1930/topstory.html',
    'AZ82929': 'New Waddell: usbr.gov/lc/phoenix/projects/waddelldamproj.html',
    'ID00044': 'Salmon Falls: history.idaho.gov, National Register form 09000328',
    'TX03823': 'Livingston: twdb.texas.gov/surfacewater/rivers/reservoirs/livingston',
}
# Second dams that no rule finds: the id, and the lake that already has a ring.
SECOND_DAM = {'SC82201': 'St. Stephen, on Lake Moultrie (Pinopolis Dam, SC01076)'}


def fetch(usbr, nid):
    for name in LAYERS:
        folder = usbr / name
        folder.mkdir(parents=True, exist_ok=True)
        offset = page = 0
        while True:
            query = urllib.parse.urlencode({
                'where': '1=1', 'outFields': '*', 'outSR': 4326, 'f': 'geojson',
                'orderByFields': 'OBJECTID', 'resultOffset': offset,
                'resultRecordCount': 2000})
            with urllib.request.urlopen(f'{SERVICES}/{name}/FeatureServer/0/query?{query}',
                                        timeout=120) as reply:
                data = reply.read()
            count = len(json.loads(data)['features'])
            if not count:
                break
            (folder / f'page_{page:03d}.geojson').write_bytes(data)
            offset, page = offset + count, page + 1
        print(f'{name}: {offset} features')
    (nid / 'nation').mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(NID_CSV, nid / 'nation' / 'nation.csv')


def pages(folder):
    files = sorted(Path(folder).glob('page_*.geojson'))
    if not files:
        raise SystemExit(f'No pages in {folder}. Run with --fetch.')
    return pd.concat([gpd.read_file(f) for f in files], ignore_index=True)


def key(name):
    """A dam name without the words the two sources write in different ways."""
    name = re.sub(r'\b(dam|reservoir|no|number)\b', ' ', str(name).lower())
    return re.sub(r'[^a-z0-9]+', ' ', name).strip()


def inventory(nid):
    """The National Inventory of Dams, each record with the purposes of its whole NID ID.

    The records of one id do not always agree: Minidoka Dam has no irrigation, its dike has.
    """
    t = pd.read_csv(nid / 'nation' / 'nation.csv', skiprows=1, low_memory=False)
    every = t.dropna(subset=['Purposes']).groupby('NID ID').Purposes.agg(
        lambda s: ';'.join(dict.fromkeys(';'.join(s).split(';'))))
    t['Purposes'] = t['NID ID'].map(every)
    return t


def irrigates(g):
    return g.purposes.fillna('').str.contains('Irrigation') | g.nid_id.isin(IRRIGATION)


def one_per_lake(g, near, share):
    """Keep the first of the records nearer than `near` with storage within `share`."""
    keep = []
    for i, r in g.iterrows():
        if not any(abs(r.storage_af - g.storage_af[j]) <= share * g.storage_af[j]
                   and r.geometry.distance(g.geometry[j]) <= near for j in keep):
            keep.append(i)
    return g.loc[keep]


def reservoirs(usbr, nid):
    """Reclamation dams that hold a reservoir, with its storage from the inventory."""
    dams = pages(usbr / 'ReclamationDams').to_crs(CRS)
    table = inventory(nid)
    table = table[table.Longitude.between(-126, -95) & (table.Latitude > 25)]
    inv = gpd.GeoDataFrame(table, geometry=gpd.points_from_xy(table.Longitude, table.Latitude),
                           crs=4326).to_crs(CRS)
    inv['key'] = inv['Dam Name'].map(key)
    dams['key'] = dams.assetname.map(key)
    # The nearest inventory dam of the same name. Diversion dams mostly have none.
    same = dams[['key', 'geometry']].merge(inv, on='key', suffixes=('', '_nid'))
    same['dist_m'] = gpd.GeoSeries(same.geometry, crs=CRS).distance(
        gpd.GeoSeries(same.geometry_nid, crs=CRS))
    same['x'], same['y'] = same.geometry.x, same.geometry.y
    best = same[same.dist_m < NEAR].sort_values('dist_m').groupby(['x', 'y', 'key']).first()
    found = best.reindex(pd.MultiIndex.from_arrays([dams.geometry.x, dams.geometry.y, dams.key]))
    normal = found['Normal Storage (Acre-Ft)'].to_numpy(float)
    dams['storage_af'] = np.where(normal > 0, normal,
                                  found['NID Storage (Acre-Ft)'].to_numpy(float))
    dams['height_ft'] = found['NID Height (Ft)'].to_numpy(float)
    dams['nid_id'] = found['NID ID'].to_numpy()
    dams['purpose'] = found['Primary Purpose'].to_numpy()
    dams['purposes'] = found['Purposes'].to_numpy()
    # A dike has the storage of its main dam in the inventory, so only the highest
    # structure of an inventory record keeps it.
    dike = dams.assetname.str.contains(r'\bDikes?\b|Saddle|Auxiliary', case=False)
    dams.loc[dike, 'storage_af'] = np.nan
    dams = dams.sort_values('height_ft', ascending=False)
    dams.loc[dams.storage_af.notna() & dams.duplicated('nid_id'), 'storage_af'] = np.nan
    out = dams[dams.storage_af >= MIN_STORAGE].reset_index(drop=True)
    # Two dams on one lake with an id each (Deer Flat): the highest stays.
    out = one_per_lake(out, SAME_LAKE, 0).sort_values('storage_af', ascending=False)
    out = out.rename(columns={'assetname': 'dam', 'assettype': 'dam_type',
                              'usbrproject': 'project'})
    out['storage_maf'] = (out.storage_af / 1e6).round(3)
    out['irrigation'] = irrigates(out)
    out['year'] = pd.to_datetime(out.constructionyear, unit='ms', errors='coerce').dt.year
    return out[['dam', 'dam_type', 'project', 'year', 'nid_id', 'height_ft', 'purpose',
                'purposes', 'irrigation', 'storage_af',
                'storage_maf', 'geometry']].to_crs(4326)


def other_reservoirs(nid, taken):
    """Large reservoirs of all other owners, one point for each reservoir."""
    t = inventory(nid)
    t = t[t.Latitude.between(24, 50) & t.Longitude.between(-125, -66)]
    # Mine tailings are in the inventory as dams, but they hold no water to use.
    t = t[t.Purposes.fillna('') != 'Tailings']
    # Where normal storage is blank (Hetch Hetchy, Diamond Valley, Castaic) the maximum takes
    # its place, but not for a dry flood dam or a low dam on a natural lake.
    normal = t['Normal Storage (Acre-Ft)']
    usable = (t.Purposes.fillna('') != 'Flood Risk Reduction') & (t['NID Height (Ft)'] >= LOW_FT)
    t['Normal Storage (Acre-Ft)'] = normal.fillna(t['NID Storage (Acre-Ft)'].where(usable))
    t = t[t['Normal Storage (Acre-Ft)'] >= OTHER_STORAGE]
    ours = t['Owner Names'].fillna('').str.contains('RECLAMATION|USBR', case=False)
    t = t[~ours & ~t['NID ID'].isin(taken) & ~t['NID ID'].isin(SECOND_DAM)]
    # The inventory repeats the storage of a reservoir on each of its dikes and saddle
    # dams, with the same id or with a new one. The highest structure is the dam.
    t = t.assign(length=t['Dam Name'].str.len()).sort_values(
        ['NID Height (Ft)', 'length'], ascending=[False, True]).drop_duplicates('NID ID')
    g = gpd.GeoDataFrame(t, geometry=gpd.points_from_xy(t.Longitude, t.Latitude),
                         crs=4326).to_crs(CRS)
    keep = []
    for _, group in g.groupby('Normal Storage (Acre-Ft)'):
        dams = []
        for i, point in zip(group.index, group.geometry):
            if all(point.distance(q) > SAME_LAKE for q in dams):
                dams.append(point)
                keep.append(i)
    g = g.loc[keep]
    # A low structure with much water behind it is the outlet of a natural lake
    # (Lake Superior at the Soo Locks, Okeechobee, Devils Lake), not a reservoir.
    g = g[~((g['NID Height (Ft)'] < LOW_FT) & (g['Normal Storage (Acre-Ft)'] >= LOW_AF))]
    g = g.rename(columns={'Dam Name': 'dam', 'Other Names': 'lake', 'State': 'state',
                          'Primary Owner Type': 'owner_type', 'Primary Purpose': 'purpose',
                          'Purposes': 'purposes',
                          'NID ID': 'nid_id', 'NID Height (Ft)': 'height_ft',
                          'Normal Storage (Acre-Ft)': 'storage_af'})
    g['storage_maf'] = (g.storage_af / 1e6).round(3)
    g['irrigation'] = irrigates(g)
    g = one_per_lake(g, TWIN, TWIN_SHARE)
    return g.sort_values('storage_af', ascending=False)[
        ['dam', 'lake', 'state', 'owner_type', 'purpose', 'purposes', 'irrigation', 'nid_id',
         'height_ft',
         'storage_af', 'storage_maf', 'geometry']].to_crs(4326)


def canals(usbr):
    """Conveyance lines as (main, minor). A canal is in many pieces, so length is by name."""
    lines = pages(usbr / 'ReclamationConveyanceLines')
    lines['canal'] = lines.assetname.fillna('').str.replace(
        r'\s+(Reach|Section|Segment|Pool)\s*\w+.*$', '', regex=True).str.strip()
    lateral = lines.canal.str.contains('Lateral|Drain|Wasteway|Sublateral', case=False)
    generic = lines.canal.str.fullmatch(
        r'(?i)(|unnamed|turnout|pipeline|canal|[A-Z]{1,3}\s?[\d.\- ]+\w?)')
    lines['total_miles'] = lines.groupby(['canal', 'usbrproject'],
                                         dropna=False).lengthmiles.transform('sum').round(1)
    main = ~lateral & ~generic & (lines.total_miles >= MAIN_MILES)
    lines = lines.rename(columns={'assettype': 'kind', 'usbrproject': 'project',
                                  'lengthmiles': 'miles'})
    keep = ['canal', 'kind', 'project', 'miles', 'total_miles', 'geometry']
    return lines[main][keep], lines[~main][keep]


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--fetch', action='store_true', help='download the sources first')
    ap.add_argument('--out', type=Path,
                    default=Path(__file__).resolve().parent / 'output' / 'reclamation.gpkg')
    args = ap.parse_args()
    usbr, nid = os.environ.get('USBR_DIR'), os.environ.get('NID_DIR')
    if not usbr or not nid:
        raise SystemExit('Set USBR_DIR and NID_DIR.')
    usbr, nid = Path(usbr), Path(nid)
    if args.fetch:
        fetch(usbr, nid)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    lakes = reservoirs(usbr, nid)
    main, minor = canals(usbr)
    lakes.to_file(args.out, layer='reservoirs', driver='GPKG')
    others = other_reservoirs(nid, set(lakes.nid_id.dropna()))
    others.to_file(args.out, layer='other_reservoirs', driver='GPKG')
    main.to_file(args.out, layer='canals_main', driver='GPKG')
    minor.to_file(args.out, layer='canals_minor', driver='GPKG')
    print(f'{len(others)} reservoirs of other owners, '
          f'{others.storage_af.sum() / 1e6:.1f} million acre-feet')
    print(f'{len(lakes)} reservoirs, {lakes.storage_af.sum() / 1e6:.1f} million acre-feet; '
          f'{main.canal.nunique()} main canals, {main.miles.sum():.0f} miles; '
          f'{minor.miles.sum():.0f} miles of minor lines')
