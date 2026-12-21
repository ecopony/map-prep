"""Rivers by Discharge: one sheet of land, each river cut into it as wide as its flow.

The sheet has no classes, so it does not use the band code of cut_paper.py and
illustrated.py. It keeps their sea, neighbors, coast, cities, type and paper, but has no plants. The
illustrated style adds hillshade on the land. Reads rivers.gpkg, made by projects/rivers.
"""
import os
import tempfile
from pathlib import Path

import geopandas as gpd
import numpy as np
import shapely
from PIL import Image, ImageDraw
from shapely.affinity import translate

import cut_paper
import illustrated
import ornaments
from mapprep.vectorcraft import Drawing, coast_dots_d, line_d, paper_texture, path_d, polygons
from sheets import (CRS, H, KEY_X, KEY_Y, MAPS, W, draw_cities, draw_meridian, geometry,
                    state_lines)

ROOT = Path(__file__).resolve().parent.parent
RIVERS = Path(os.environ.get('RIVERS_GPKG') or ROOT / 'rivers/output/rivers.gpkg')
RELIEF = Path(os.environ.get('RELIEF_TIF') or ROOT / 'rainfall/output/relief_national_3km.tif')

# Width is in proportion to flow: FULL m3/s is WIDE points. Thinner than THIN does not print.
FULL, WIDE, THIN = 21900, 30, 0.5
RIBBON = 2      # from this width a river is a filled shape, below it a stroke
STEP = 0.25     # strokes are drawn in width steps of this size
MAF = 0.025585  # 1 m3/s for a year, in million acre-feet

# Name: (longitude, latitude) of the middle of the label.
NAMES = {'Columbia': (-120.4, 44.95), 'Snake': (-115.3, 43.5), 'Sacramento': (-120.3, 40.0),
         'Colorado': (-112.9, 37.0), 'Rio Grande': (-104.9, 34.3), 'Missouri': (-97.6, 45.3),
         'Ohio': (-85.6, 39.25), 'Mississippi': (-88.5, 33.3), 'St. Lawrence': (-76.3, 47.1)}
# Key: (flow in million acre-feet a year, river that carries about that much).
KEY = ((500, 'the lower Mississippi'), (150, 'the Columbia at The Dalles'),
       (15, 'the Colorado at Lees Ferry'))


def width(flow):
    return np.maximum(THIN, WIDE * np.asarray(flow) / FULL)


def river_geometry(geo):
    """Rivers on the page: {'us': (ribbon, strokes), 'far': (ribbon, strokes)}.

    ribbon: the wide rivers as one shape. strokes: {width: lines} for the thin ones.
    Rivers stop at the coast. 'far' is the part in Canada and Mexico.
    """
    if not RIVERS.exists():
        raise SystemExit(f'No {RIVERS}. Run projects/rivers or set RIVERS_GPKG.')
    g = gpd.read_file(RIVERS, layer='rivers_by_discharge').to_crs(CRS)
    lines = shapely.transform(g.geometry.values, geo['to_page'])
    wide = width(g.flow_cms.values)
    # The rounded land and the neighbors do not meet exactly, so close the gap.
    ground = shapely.union_all([geo['land'], geo['near']]).buffer(1.2)
    shapely.prepare(ground)
    cut = ~g.estuary.values & ~shapely.contains_properly(ground, lines)
    lines[cut] = shapely.intersection(lines[cut], ground)
    home = geo['land'].buffer(0.6)

    def split(geom):
        return geom.intersection(home), geom.difference(home)

    big = wide >= RIBBON
    ribbon = shapely.union_all(shapely.buffer(lines[big], wide[big] / 2, quad_segs=6))
    ribbon = ribbon.buffer(1.2).buffer(-1.2).simplify(0.2)
    out = {'us': [split(ribbon)[0], {}], 'far': [split(ribbon)[1], {}]}
    steps = np.round(wide / STEP) * STEP
    for w in np.unique(steps[~big]):
        merged = shapely.line_merge(shapely.union_all(lines[~big & (steps == w)]))
        for part, geom in zip(('us', 'far'), split(merged.simplify(0.3))):
            out[part][1][float(w)] = geom
    return out


def draw_rivers(d, part, name, color, opacity=100):
    ribbon, strokes = part
    for w, geom in strokes.items():
        lines = shapely.MultiLineString([g for g in shapely.get_parts(geom)
                                         if g.geom_type == 'LineString'])
        if not lines.is_empty:
            d.props(d.stroke(line_d(lines), f'{name}, {w:g} pt', color, w), opacity=opacity)
    if not ribbon.is_empty:
        d.props(d.shape(path_d(ribbon, 0), f'{name}, wide', color), opacity=opacity)


def cut_shadow(d, ribbon, drops):
    """Shade the upper left edge of the wide rivers, so they look cut into the sheet.

    drops: (distance, opacity) pairs.
    """
    for drop, opacity in drops:
        edge = ribbon.difference(translate(ribbon, drop * 0.75, drop))
        d.shadow(edge, 'River cut shadow', opacity)


def draw_names(d, geo, size, font, halo):
    for name, lonlat in NAMES.items():
        at = gpd.GeoSeries([shapely.Point(lonlat)], crs=4326).to_crs(CRS)
        x, y = geo['to_page'](shapely.get_coordinates(at.values))[0]
        ref = d.label(x, y, name, size, 'River name', font, 'Italic', 'center')
        d.props(d.outline(ref, 'Land', halo, join='round'), name=f'{name} halo')
        d.label(x, y, name, size, 'River name', font, 'Italic', 'center')


def draw_key(d, sheet, title_style, bold, meridian, bar):
    """bar(i, box) draws the sample of river i."""
    x0, y0 = KEY_X, KEY_Y
    d.label(x0, y0 - 18, 'Average flow (million acre-feet a year)', 17, style=title_style)
    for i, (maf, river) in enumerate(KEY):
        w = float(width(maf / MAF))
        y = y0 + 14 + (0, 30, 52)[i]
        bar(i, shapely.box(x0, y - w / 2, x0 + 96, y + w / 2))
        d.label(x0 + 150, y + 5.5, str(maf), 15, style=bold, justify='right')
        d.label(x0 + 162, y + 5.5, river, 15)
    weight, opacity = meridian
    d.props(d.stroke(''.join(f'M{x0 + i * 13} {y0 + 94}h8' for i in range(5)), 'Key meridian',
                     'Ink', weight), opacity=opacity)
    d.label(x0 + 74, y0 + 99, '100th meridian', 15)


def hillshade(path, geo, land, ppi=150, gain=1.5, tint=(70, 50, 30)):
    """Write the relief as a picture of the sheet: shadows in a warm ink, the rest white.

    Made for a Multiply blend, so white changes nothing. Only the land is shaded.
    """
    if not RELIEF.exists():
        raise SystemExit(f'No {RELIEF}. Run projects/rainfall/national.py or set RELIEF_TIF.')
    src = Image.open(RELIEF)
    res = src.tag_v2[33550][0]                 # ModelPixelScale
    west, north = src.tag_v2[33922][3:5]       # ModelTiepoint
    (tx, ty), (ux, _) = geo['to_page'](np.array([[0.0, 0.0], [1e6, 0.0]]))
    scale = (ux - tx) / 1e6                    # page points for one metre
    k = 72 / ppi / (scale * res)               # relief pixels for one picture pixel
    size = (W * ppi // 72, H * ppi // 72)
    gray = np.asarray(src.transform(
        size, Image.Transform.AFFINE,
        (k, 0, -tx / (scale * res) - west / res, 0, k, (north - ty / scale) / res),
        Image.Resampling.BICUBIC), np.float32)
    flat = np.median(gray[gray > 0])
    dark = np.clip((flat - gray) / flat * gain, 0, 1) * (gray > 0)
    mask = Image.new('L', size, 0)
    pen = ImageDraw.Draw(mask)
    for p in polygons(land):
        pen.polygon([tuple(v) for v in shapely.get_coordinates(p.exterior) * ppi / 72], fill=255)
        for hole in p.interiors:
            pen.polygon([tuple(v) for v in shapely.get_coordinates(hole) * ppi / 72], fill=0)
    dark *= np.asarray(mask, np.float32) / 255
    rgb = 255 - dark[..., None] * (255 - np.array(tint, np.float32))
    Image.fromarray(np.uint8(rgb)).save(path, quality=90)


def base(d, geo, reach):
    """Sea, dots and neighbors."""
    land, near, lakes = geo['land'], geo['near'], geo['lakes']
    d.layer('Sea')
    d.background('Sea')
    d.shape(coast_dots_d(shapely.union_all([near, land, lakes]), W, H, reach=reach),
            'Sea dots', 'Sea dots')
    d.layer('Neighbors')
    d.shape(path_d(near), 'Canada and Mexico', 'Neighbors')


def cut_paper_sheet(slug, stem):
    sheet = MAPS[slug]
    title, title_color = sheet['title']
    geo = geometry(sheet['layer'], 1)
    land, lakes = geo['land'], geo['lakes']
    water = river_geometry(geo)
    d = Drawing(f'{title.title()}, cut paper', W, H,
                {**cut_paper.COLORS, 'Title': title_color, 'Land': '#F8F3E6',
                 'State': '#D8D0BE', 'River': '#1F5F8B', 'River name': '#174A6E'})
    base(d, geo, reach=30)
    draw_rivers(d, water['far'], 'Rivers in Canada and Mexico', 'River', 55)

    d.layer('Land')
    bays = land.buffer(5).buffer(-5).difference(land)
    d.shadow(translate(land, 4, 5).difference(bays), 'Country shadow', 28)
    d.shape(path_d(land), 'Land', 'Land')
    d.stroke(line_d(state_lines(geo['states'], land)), 'State lines', 'State', 1.3)

    d.layer('Rivers')
    draw_rivers(d, water['us'], 'Rivers', 'River')
    cut_shadow(d, water['us'][0], ((2.2, 30),))

    d.layer('Lines')
    d.shape(path_d(lakes), 'Lakes', 'Lake')
    d.stroke(path_d(land), 'Coast and border', 'Ink', 1.5)
    draw_meridian(d, geo, sheet['meridian'], top=128)

    d.layer('Cities')
    draw_cities(d, geo, sheet, r=4, edge=1.8, gap=9, halo=3.6, styles=('Medium', 'Regular'))
    draw_names(d, geo, 15, cut_paper.SERIF, 3.6)

    d.layer('Type')
    d.label(W / 2, 80, title, 50, 'Title', cut_paper.SERIF, 'Bold', 'center', 90)
    d.label(W / 2, 112, sheet['subtitle'], 22, 'Ink', cut_paper.SERIF, 'Regular', 'center')
    for y, s in sheet['notes']:
        d.label(58, y, s, 17)
    draw_key(d, sheet, 'Medium', 'SemiBold', sheet['meridian'],
             lambda i, box: d.shape(path_d(box, 0), f'Key {i}', 'River'))
    d.label(W / 2, 1200, sheet['credit'], 11.5, justify='center')
    d.save(stem)


LOOK = {
    'big': ((714, 'right', 'RIVERS', 'Blue'), (774, 'left', 'DISCHARGE', 'Blue')),
    'small': ((744, 'by'),),
    'subtitle': ('EACH RIVER DRAWN AS WIDE AS THE WATER IT CARRIES', 15, 190),
    'meridian': (1.8, 70),
}


def illustrated_sheet(slug, stem):
    sheet = MAPS[slug]
    geo = geometry(sheet['layer'], 1)
    land, lakes = geo['land'], geo['lakes']
    water = river_geometry(geo)
    d = Drawing(f"{sheet['title'][0].title()}, illustrated", W, H,
                {**illustrated.COLORS, 'Land': '#EFE2C6', 'State': '#FFFAEE',
                 'River': '#1B5A80', 'River name': '#123F5C'})
    base(d, geo, reach=34)
    far = water['far']
    if sheet.get('ornament'):
        # A map river that goes through the drawing makes the drawing look like data.
        clear = ornaments.footprint(sheet['ornament'])
        far = (far[0].difference(clear), {w: g.difference(clear) for w, g in far[1].items()})
    draw_rivers(d, far, 'Rivers in Canada and Mexico', 'River', 50)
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
        d.cmd('object.setProps', name='Hillshade', blend='Multiply', opacity=55)
        d.props(d.stroke(line_d(state_lines(geo['states'], land)), 'State lines', 'State',
                         1.25), opacity=85)

        d.layer('Rivers')
        draw_rivers(d, water['us'], 'Rivers', 'River')
        cut_shadow(d, water['us'][0], ((3.6, 16), (1.8, 24)))

        d.layer('Lines')
        d.shape(path_d(lakes), 'Lakes', 'Lake')
        ink = translate(land.buffer(1.25), 0.7, 0.9).union(land.buffer(0.5)).difference(
            land.buffer(-0.45))
        d.shape(path_d(ink, 0), 'Inked coast', 'Ink')
        draw_meridian(d, geo, LOOK['meridian'], top=150)

        d.layer('Cities')
        draw_cities(d, geo, sheet, r=4.2, edge=2.2, gap=10, halo=4,
                    styles=('SemiBold', 'Medium'))
        draw_names(d, geo, 19, 'Baskerville', 4)

        d.layer('Type')
        for x, justify, words, color in LOOK['big']:
            illustrated.lettering(d, x, 88, words, 62, color, justify, 'Phosphate', 'Inline')
        for x, words in LOOK['small']:
            d.label(x, 80, words, 30, 'Ink', 'Baskerville', 'Italic', 'center')
        words, size, tracking = LOOK['subtitle']
        d.label(W / 2, 122, words, size, 'Ink', None, 'SemiBold', 'center', tracking)
        for y, s in sheet['notes']:
            d.label(58, y, s, 17)
        draw_key(d, sheet, 'SemiBold', 'SemiBold', LOOK['meridian'],
                 lambda i, box: d.shape(path_d(box, 0), f'Key {i}', 'River'))
        source, rest = sheet['credit'].split(' Base map: ')
        d.label(KEY_X, 1174, source, 11.5)
        d.label(KEY_X, 1190, f'Base map: {rest}', 11.5)

        d.layer('Paper')
        paper = Path(folder) / 'paper.jpg'
        paper_texture(paper, W, H)
        d.texture(paper)
        d.save(stem)


DRAW = {'cut-paper': cut_paper_sheet, 'illustrated': illustrated_sheet}
