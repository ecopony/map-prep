"""Reservoirs: each large reservoir of the lower 48 as a ring, by how much water it holds.

Like rivers.py the sheet has no classes: one sheet of land with hillshade and faint rivers,
and on it a ring for each reservoir. Two versions, by the "by" of the sheet: by purpose
(blue if irrigation is one of the purposes of the reservoir, grey if not), which is map 5,
and by owner (blue for the Bureau of Reclamation, grey for all other owners). Reads reclamation.gpkg, made by projects/reclamation, and rivers.gpkg.
The canals in reclamation.gpkg are not drawn: at this scale they were lost below the rings.
"""
import os
import tempfile
from pathlib import Path

import geopandas as gpd
import numpy as np
import shapely
from shapely.affinity import translate

import illustrated
import ornaments
from mapprep.vectorcraft import Drawing, line_d, paper_texture, path_d
from rivers import RIVERS, base, hillshade
from sheets import CRS, H, KEY_X, MAPS, W, draw_meridian, geometry, state_lines

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get('RECLAMATION_GPKG') or ROOT / 'reclamation/output/reclamation.gpkg')

FULL, RADIUS = 28.25, 67.5   # a reservoir of FULL million acre-feet has this radius; area
                             # is in proportion to storage
SHOWN = 100_000              # acre-feet: smaller reservoirs get no ring
# Rivers are background here: (least flow in m3/s, weight).
RIVER_CLASSES = ((300, 0.6), (2000, 1.1), (8000, 1.8))

# Name: (layer, dam in the data, side of its ring, gap to the ring in points). The gap is
# set by eye: Shasta needs more, so that the name is in the sea and not on the coast line.
NAMES = {'Lake Mead': ('reservoirs', 'Hoover Dam', 'above', 10),
         'Lake Powell': ('reservoirs', 'Glen Canyon Dam', 'above', 10),
         'Grand Coulee': ('reservoirs', 'Grand Coulee Dam', 'above', 9),
         'Shasta': ('reservoirs', 'Shasta Dam', 'left', 19),
         'Fort Peck': ('other_reservoirs', 'Fort Peck Dam', 'above', 9),
         'Lake Sakakawea': ('other_reservoirs', 'Garrison Dam', 'above', 9),
         'Lake Oahe': ('other_reservoirs', 'Oahe Dam', 'right', 10)}
KEY = ((28, 'Lake Mead'), (10, 'Lake Roosevelt, at Grand Coulee'), (1, ''))


def radius(maf):
    return RADIUS * np.sqrt(np.asarray(maf) / FULL)


def read(layer, geo):
    if not DATA.exists():
        raise SystemExit(f'No {DATA}. Run projects/reclamation or set RECLAMATION_GPKG.')
    g = gpd.read_file(DATA, layer=layer).to_crs(CRS)
    g['geometry'] = shapely.transform(g.geometry.values, geo['to_page'])
    return g


def rivers(geo):
    """{weight: lines}, cut at the coast."""
    if not RIVERS.exists():
        raise SystemExit(f'No {RIVERS}. Run projects/rivers or set RIVERS_GPKG.')
    g = gpd.read_file(RIVERS, layer='rivers_by_discharge').to_crs(CRS)
    lines = shapely.transform(g.geometry.values, geo['to_page'])
    flow = g.flow_cms.values
    out = {}
    for i, (least, weight) in enumerate(RIVER_CLASSES):
        most = RIVER_CLASSES[i + 1][0] if i + 1 < len(RIVER_CLASSES) else np.inf
        merged = shapely.line_merge(shapely.union_all(lines[(flow >= least) & (flow < most)]))
        out[weight] = merged.simplify(0.3).intersection(geo['land'])
    return out


def ring(d, x, y, r, name, ours=True):
    """A reservoir: blue for Reclamation, grey for all other owners."""
    disc = shapely.Point(x, y).buffer(r, quad_segs=24)
    fill, line, tint, weight = (('Water', 'Blue', 26, 1.7) if ours
                                else ('Grey', 'Grey', 16, 1.1))
    d.multiply(d.shape(path_d(disc, 0), f'{name} water', fill), tint)
    d.stroke(path_d(disc, 0), f'{name} ring', line, weight)


def lakes_of(geo, by):
    """The two layers by name, each with `blue`: what the sheet shows in blue."""
    out = {layer: read(layer, geo) for layer in ('reservoirs', 'other_reservoirs')}
    for layer, g in out.items():
        g['blue'] = g.irrigation.astype(bool) if by == 'purpose' else layer == 'reservoirs'
    return out


def draw_rings(d, lakes):
    """Grey rings below, blue rings above, each from large to small."""
    every = gpd.pd.concat(lakes.values())
    every = every[every.storage_af >= SHOWN].sort_values('storage_maf', ascending=False)
    for blue in (False, True):
        d.layer('Blue rings' if blue else 'Grey rings')
        for _, r in every[every.blue == blue].iterrows():
            ring(d, r.geometry.x, r.geometry.y, float(radius(r.storage_maf)), r.dam, blue)


def draw_names(d, lakes):
    lakes = {layer: g.set_index('dam') for layer, g in lakes.items()}
    for name, (layer, dam, side, gap) in NAMES.items():
        at, r = lakes[layer].geometry[dam], float(radius(lakes[layer].storage_maf[dam]))
        x, y, justify = {'above': (at.x, at.y - r - gap, 'center'),
                         'left': (at.x - r - gap, at.y + 6, 'right'),
                         'right': (at.x + r + gap, at.y + 6, 'left')}[side]
        color = 'Blue' if lakes[layer].blue[dam] else 'Grey'
        ref = d.label(x, y, name, 19, color, 'Baskerville', 'Italic', justify)
        d.props(d.outline(ref, 'Land', 4, join='round'), name=f'{name} halo')
        d.label(x, y, name, 19, color, 'Baskerville', 'Italic', justify)


def draw_key(d, look, words):
    x0, base_y = KEY_X, 1150
    d.label(x0, 1000, 'Reservoir storage (million acre-feet)', 17, style='SemiBold')
    for maf, name in KEY:
        r = float(radius(maf))
        ring(d, x0 + RADIUS, base_y - r, r, f'Key {maf}')
        top = base_y - 2 * r
        d.stroke(f'M{x0 + RADIUS} {top}H{x0 + 2 * RADIUS + 14}', f'Key {maf} leader', 'Ink', 0.6)
        d.label(x0 + 2 * RADIUS + 20, top + 5, f'{maf}  {name}'.strip(), 15)
    x1 = x0 + 430
    ring(d, x1 + 23, 1043, 10, 'Key Reclamation')
    d.label(x1 + 58, 1048, words[0], 15)
    ring(d, x1 + 23, 1077, 10, 'Key other', False)
    d.label(x1 + 58, 1082, words[1], 15)
    weight, opacity = look
    d.props(d.stroke(''.join(f'M{x1 + i * 10} 1111h6' for i in range(5)), 'Key meridian',
                     'Ink', weight), opacity=opacity)
    d.label(x1 + 58, 1116, '100th meridian', 15)


LOOK = {
    'title': ('RESERVOIRS', 'Blue'),
    'tracking': (15, 190),
    'key': {'owner': ('Bureau of Reclamation', 'All other owners'),
            'purpose': ('Stores water for irrigation', 'Other purposes only')},
    'meridian': (1.8, 70),
}


def illustrated_sheet(slug, stem):
    sheet = MAPS[slug]
    geo = geometry(sheet['layer'], 1)
    land, lakes = geo['land'], geo['lakes']
    d = Drawing(f"{sheet['title'][0].title()} by {sheet['by']}, illustrated", W, H,
                {**illustrated.COLORS, 'Land': '#EFE2C6', 'State': '#FFFAEE',
                 'River': '#7FA3B5', 'Water': '#1B5A80', 'Grey': '#6A655C'})
    base(d, geo, reach=34)
    if sheet.get('ornament'):
        ornaments.draw(d, sheet['ornament'])

    with tempfile.TemporaryDirectory() as folder:
        d.layer('Land')
        for drop, opacity in ((7, 9), (4.5, 12), (2.2, 16)):
            d.shadow(translate(land, drop * 0.8, drop), 'Country shadow', opacity)
        d.shape(path_d(land), 'Land', 'Land')
        relief = Path(folder) / 'relief.jpg'
        hillshade(relief, geo, land)
        d.cmd('file.place', path=str(relief), link=False, rect=[0, 0, W, H])
        d.cmd('object.setProps', name='Hillshade', blend='Multiply', opacity=45)
        d.props(d.stroke(line_d(state_lines(geo['states'], land)), 'State lines', 'State',
                         1.25), opacity=85)

        d.layer('Rivers')
        for weight, lines in rivers(geo).items():
            parts = shapely.MultiLineString([g for g in shapely.get_parts(lines)
                                             if g.geom_type == 'LineString'])
            d.props(d.stroke(line_d(parts), f'Rivers, {weight:g} pt', 'River', weight),
                    opacity=75)
        d.shape(path_d(lakes), 'Lakes', 'Lake')

        by = sheet['by']
        waters = lakes_of(geo, by)
        draw_rings(d, waters)

        d.layer('Lines')
        ink = translate(land.buffer(1.25), 0.7, 0.9).union(land.buffer(0.5)).difference(
            land.buffer(-0.45))
        d.shape(path_d(ink, 0), 'Inked coast', 'Ink')
        draw_meridian(d, geo, LOOK['meridian'], top=150)

        d.layer('Names')
        draw_names(d, waters)

        d.layer('Type')
        words, color = LOOK['title']
        illustrated.lettering(d, W / 2, 84, words, 62, color, 'center', 'Phosphate', 'Inline')
        size, tracking = LOOK['tracking']
        d.label(W / 2, 116, sheet['subtitle'].upper(), size, 'Ink', None, 'SemiBold', 'center', tracking)
        for y, s in sheet['notes']:
            d.label(58, y, s, 17)
        draw_key(d, LOOK['meridian'], LOOK['key'][by])
        source, rest = sheet['credit'].split(' Base map: ')
        d.label(KEY_X, 1178, source, 11.5)
        d.label(KEY_X, 1194, f'Base map: {rest}', 11.5)

        d.layer('Paper')
        paper = Path(folder) / 'paper.jpg'
        paper_texture(paper, W, H)
        d.texture(paper)
        d.save(stem)


DRAW = {'illustrated': illustrated_sheet}
