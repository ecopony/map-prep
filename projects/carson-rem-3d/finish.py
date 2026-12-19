"""The finished sheet: a map view from main.py with the surrounds of the 2024 map.

    uv run finish.py            # the dry view
    uv run finish.py dry

Title, legend, text, Nevada locator, scale bar, town label and credit are drawn in
VectorCraft on top of the Blender render. Writes output/carson-<look>-sheet.vectorcraft,
the editable drawing, and a PNG. Needs NATURAL_EARTH_DIR for the locator.
"""
import json
import re
import sys
from pathlib import Path

import dotenv
import numpy as np
import shapely
from PIL import Image
from rasterio.warp import transform

from main import (CACHE, CELL, CRS, EXAGGERATION, INPUT, MAIN_ROADS, OUTPUT, PLAIN, RAMP,
                  grid, linear)
from mapprep import natural_earth as ne
from mapprep.vectorcraft import Drawing, line_d, path_d

dotenv.load_dotenv(dotenv.find_dotenv())

W = 1000                                           # page points; the render fills the page
# The river is a diagonal. The type is 2 blocks on the other diagonal: the title upper
# left at MARGIN, and one column lower right between COLUMN and W - MARGIN.
MARGIN, COLUMN, COLUMN_TOP = 72, 640, 470
SANS, SERIF = 'Futura', 'Charter'
COLORS = {'White': '#ffffff', 'Type': '#e9f0f9', 'Faint': '#a9c4e6', 'Shadow': '#04142e',
          'Locator': '#3f7fd0'}
DAYTON = (-119.5929, 39.2371)

TEXT = """Relative elevation model (REM) visualizations offer
a unique way to view landscapes surrounding rivers.
Also known as height-above-river (HAR) rasters, these
visualizations simulate the flattening of a river’s
gradient, making features like oxbows and historical
meanders more visible."""
NOTE = f"""Here that height is also the shape of a model, {EXAGGERATION} times
enlarged and lit by a lamp. The river and its old channels
are the lowest and lightest parts."""
CREDIT = ('Source DEM: USGS 3DEP lidar, https://apps.nationalmap.gov/lidar-explorer/   '
          'River line and roads © OpenStreetMap contributors.   Inspired by Dan Coe Carto, '
          'https://dancoecarto.com/   Locator made with Natural Earth.   '
          'Rendered in Blender.   Created by Edward Copony.')


def legend_bar(path, width, height, scale=6):
    """The ramp as an image: the plateau at the top, the river at the bottom."""
    stops = np.array([v for v, _ in RAMP])
    colors = np.array([linear(c) for _, c in RAMP])
    value = np.linspace(PLAIN, 0, height * scale)
    rgb = np.stack([np.interp(value, stops, colors[:, i]) for i in range(3)], -1)
    srgb = np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * rgb ** (1 / 2.4) - 0.055)
    bar = np.repeat((srgb * 255).round().astype('uint8')[:, None, :], width * scale, axis=1)
    Image.fromarray(bar).save(path)


SHIELD = (272, 308)   # page point of the US 50 shield on the 2024 map; it goes beside the road
# Outline of a US route shield about 15 points wide, around its center.
SHIELD_SHAPE = [(-7, -6), (-5.2, -5.6), (-3.8, -6.3), (-3.4, -7.6), (-1.7, -6.9), (0, -6.7),
                (1.7, -6.9), (3.4, -7.6), (3.8, -6.3), (5.2, -5.6), (7, -6), (6.2, -3.5),
                (6.1, -1), (6.8, 1.5), (6.9, 3.6), (5.6, 5.8), (3, 7.2), (0, 8.4), (-3, 7.2),
                (-5.6, 5.8), (-6.9, 3.6), (-6.8, 1.5), (-6.1, -1), (-6.2, -3.5)]


def roads(to_page, width, height):
    """The roads from OpenStreetMap on the page, as (highways, local streets, US 50)."""
    groups = ([], [], [])
    for way in json.loads((INPUT / 'roads.json').read_text())['elements']:
        xs, ys = transform('EPSG:4326', CRS, [p['lon'] for p in way['geometry']],
                           [p['lat'] for p in way['geometry']])
        main = re.match(f'({MAIN_ROADS})', way['tags']['highway'])
        line = shapely.LineString(to_page(np.column_stack([xs, ys])))
        groups[0 if main else 1].append(line)
        if way['tags'].get('ref') == 'US 50':
            groups[2].append(line)
    frame = shapely.box(0, 0, width, height)
    return [shapely.intersection(shapely.simplify(shapely.MultiLineString(g), 0.15), frame)
            for g in groups]


def lines(d, x, y, text, size, leading, **style):
    """One label for each line: VectorCraft does not wrap text."""
    for i, line in enumerate(text.split('\n')):
        d.label(x, y + i * leading, line, size, **style)


def draw(look):
    affine, shape = grid()
    H = round(W * shape[0] / shape[1])
    per_metre = W / (shape[1] * CELL)              # page points for each metre

    def page(lon, lat):
        xs, ys = transform('EPSG:4326', CRS, [lon], [lat])
        col, row = ~affine * (xs[0], ys[0])
        return col * CELL * per_metre, row * CELL * per_metre

    d = Drawing(f'Carson River, {look}', W, H, COLORS, font=SERIF)
    roman = {'style': 'Roman'}                     # Charter has no style named Regular

    d.layer('Model')
    d.cmd('file.place', path=str((OUTPUT / f'carson-{look}.tif').resolve()), link=False,
          rect=[0, 0, W, H])
    d.cmd('object.setProps', name='Blender render')

    # Faint, as in 2024: the roads give the towns a place and must not compete with
    # the river. Highways and local streets are 2 objects, to change or hide.
    d.layer('Roads')
    highways, streets, us50 = roads(
        lambda xy: np.column_stack(~affine * xy.T) * CELL * per_metre, W, H)
    d.props(d.stroke(line_d(streets), 'Local streets', 'Faint', 0.45), opacity=42)
    d.props(d.stroke(line_d(highways), 'Highways', 'Type', 1.0), opacity=62)
    # The shield of US 50, as on the 2024 map: 13 points from the road, on its
    # northwest side, at the place nearest to where 2024 had it.
    target = shapely.Point(SHIELD)
    on_road = shapely.get_coordinates(shapely.shortest_line(us50, target))[0]
    away = np.array(SHIELD) - on_road
    cx, cy = on_road + away / np.hypot(*away) * 13
    outline = 'M' + 'L'.join(f'{cx + x:.1f} {cy + y:.1f}' for x, y in SHIELD_SHAPE) + 'Z'
    d.props(d.outline(d.shape(outline, 'US 50 shield', 'Locator'), 'Faint', 0.5), opacity=60)
    d.props(d.label(cx, cy + 3, '50', 7.5, color='Type', justify='center', **roman),
            opacity=85)

    d.layer('Type')
    for dx, color, opacity in ((1.6, 'Shadow', 45), (0, 'White', 100)):   # a soft drop
        d.props(d.label(MARGIN + dx, 132 + dx, 'CARSON RIVER', 42, color=color, font=SANS,
                        style='Medium', tracking=230), opacity=opacity)
    d.label(MARGIN + 2, 166, 'Relative Elevation Model', 17, color='Type', **roman)
    lines(d, COLUMN, COLUMN_TOP, TEXT, 11.5, 15.5, color='Type', **roman)
    lines(d, COLUMN, COLUMN_TOP + 6 * 15.5 + 8, NOTE, 11.5, 15.5, color='Type', **roman)
    row = COLUMN_TOP + 9 * 15.5 + 8 + 20           # legend and locator: one row below the text
    x, y = page(*DAYTON)
    d.props(d.label(x - 52, y + 2, 'Dayton', 9.5, color='Type', style='Bold'), opacity=70)

    d.layer('Legend')
    bar = CACHE / 'legend.png'
    legend_bar(bar, 22, 112)
    lx, ly = COLUMN, row
    d.cmd('file.place', path=str(bar), link=False, rect=[lx, ly, 22, 112])
    d.cmd('object.setProps', name='Ramp')
    edge = d.cmd('shape.rectangle', x=lx, y=ly, width=22, height=112)
    d.cmd('paint.setFill', ids=[edge], none=True)
    d.props(d.outline(edge, 'Faint', 0.6), name='Ramp edge')
    lines(d, lx + 31, ly + 10, f'{PLAIN:g} meters or more\nabove river surface', 10.5, 13.5,
          color='Type', **roman)
    lines(d, lx + 31, ly + 96, 'Carson River surface\nelevation and lower', 10.5, 13.5,
          color='Type', **roman)

    d.layer('Locator')
    states = ne.us_states(contiguous=True)
    nevada = states[states['name'] == 'Nevada'].to_crs(CRS).geometry.iloc[0]
    x0, y0, x1, y1 = nevada.bounds
    k = 112 / (y1 - y0)                            # 112 points tall
    ox, oy = W - MARGIN - (x1 - x0) * k, row      # right edge on the column's right edge

    def place(xy):
        return np.column_stack((ox + (xy[:, 0] - x0) * k, oy + (y1 - xy[:, 1]) * k))

    shape_ref = d.shape(path_d(shapely.transform(nevada, place)), 'Nevada', 'Locator')
    d.props(d.outline(shape_ref, 'Faint', 0.7), opacity=55)
    xs, ys = transform('EPSG:4326', CRS, [DAYTON[0]], [DAYTON[1]])
    px, py = place(np.array([[xs[0], ys[0]]]))[0]
    d.dot(px, py, 2.6, 'Here', 'White', 'Shadow', 0.5)
    d.label(ox + (x1 - x0) * k / 2, oy + 30, 'NEVADA', 9.5, color='Type', font=SANS,
            style='Medium', justify='center', tracking=180)

    d.layer('Scale and credit')
    mile = 1609.344 * per_metre
    sx, sy = COLUMN, H - 30
    d.props(d.stroke(f'M {sx} {sy} L {sx + mile} {sy}', 'Scale bar', 'Faint', 1.0),
            opacity=80)
    d.props(d.label(sx, sy - 6, '1 mile', 8.5, color='Faint', **roman), opacity=90)
    d.props(d.label(W / 2, H - 12, CREDIT, 5.6, color='Faint', justify='center', **roman),
            opacity=80)

    d.save(OUTPUT / f'carson-{look}-sheet', ppi=round(72 * shape[1] / 2 / W))


if __name__ == '__main__':
    for look in sys.argv[1:] or ['dry']:
        draw(look)
