"""The Fruit of Pac-Man, drawn again in VectorCraft as an arcade maze.

    uv run main.py

One fruit is on the state with the most land in that crop, as on the 2024 map.
Overwrites the files in output/, so save hand edits under another name.
"""
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import MultiPolygon

from mapprep import natural_earth as ne
from mapprep.vectorcraft import Drawing, dot_d, page_transform, path_d, polygons
from pixels import sprite, text

CRS = 5070
W, H = 1584, 1224  # 22 x 17 in
MARGIN, TOP = 128, 178
TOLERANCE = 45_000   # metres; high, to make the states angular
MIN_PART = 6e9       # square metres; drops islands
GAP = 7              # points from a border to the wall on each side of it
PITCH = 11.5         # points between track pellets

# Border points moved by hand, in page points: (from, to). A shared point moves in every
# state that has it. `to` None deletes the point. They depend on TOLERANCE, MARGIN and TOP.
NUDGES = (
    # Oklahoma panhandle: taller, or its walls close and Texas gets a double track.
    ((628, 654), (627, 668)), ((704, 659), (703, 673)),
    # Upper Peninsula: a wider east end, and a lane between it and Minnesota.
    ((946, 286), (936, 286)), ((919, 320), None), ((1042, 337), (1040, 345)),
    ((1010, 353), (1012, 358)), ((1076, 338), (1072, 342)), ((1051, 315), (1052, 312)),
    ((1059, 346), (1062, 356)), ((1090, 356), (1092, 364)),
    # Maryland and Delaware: one block each, without the panhandle and the bay.
    ((1213, 538), None), ((1242, 517), None), ((1240, 525), None), ((1211, 521), (1246, 514.5)),
    ((1255, 526), (1246, 514.5)), ((1292, 523), None), ((1294, 556), None),
    ((1275, 537), (1262, 545)), ((1271, 554), None), ((1310, 560), (1300, 563)), ((1300, 564), (1300, 563)),
    ((1300, 504), (1296, 505)), ((1310, 544), (1300, 546)), ((1327, 540), (1334, 548)),
    ((1314, 522), (1328, 526)), ((1329, 522), (1328, 526)),
    ((1308, 510), (1308, 499)), ((1305, 506), None),
    ((1214, 558), None),
)

COLORS = {'Black': '#02030A', 'Wall': '#4C7DFF', 'Glow': '#1238FF', 'Pellet': '#FFD9A0',
          'Yellow': '#FFE600', 'Text': '#8FB0FF', 'Red': '#FF2B2B', 'Dark red': '#B80F1E',
          'White': '#FFFFFF', 'Green': '#2FE04A', 'Dark green': '#109A38',
          'Orange': '#FFA62B', 'Dark orange': '#D9731A', 'Stem': '#B8743A'}

# Hectares in 2023, copied from the 2024 map: the raster is not on this machine.
# output/LAYERS.md compares them with the USDA surveys.
CROPS = {
    'Apples': ('Red', (('Washington', 120_726), ('Michigan', 26_013), ('New York', 15_769))),
    'Oranges': ('Orange', (('Florida', 258_426), ('California', 5_194), ('Texas', 295))),
    'Cherries': ('Red', (('Michigan', 34_831), ('California', 29_779), ('Washington', 23_755))),
    'Strawberries': ('Red', (('California', 4_782), ('Florida', 2_920), ('Oregon', 191))),
    'Melons': ('Green', (('California', 1_294), ('Arizona', 21), ('Texas', 18))),
}
HEADINGS = {'Melons': 'Honeydew'}  # class 213 is honeydew only
# Where each fruit sits: longitude, latitude.
PLACES = {'Apples': (-120.3, 47.4), 'Oranges': (-81.35, 27.75), 'Cherries': (-84.9, 43.6),
          'Strawberries': (-119.2, 35.9), 'Melons': (-121.0, 38.3)}


def nudge(geom):
    """Apply NUDGES to one state."""
    def ring(line):
        out = []
        for p in shapely.get_coordinates(line)[:-1]:
            for old, new in NUDGES:
                if np.hypot(*(p - old)) < 1:
                    p = new
                    break
            if p is not None:
                out.append(p)
        return out
    return MultiPolygon([shapely.Polygon(ring(p.exterior)) for p in polygons(geom)])


def geometry():
    states = ne.us_states(contiguous=True).to_crs(CRS)
    # At this size the District of Columbia is only a knot in the track.
    states['name'] = states['name'].replace('District of Columbia', 'Maryland')
    states = states.dissolve('name')
    whole = [MultiPolygon(polygons(g, MIN_PART)) if g.area > 2 * MIN_PART else
             max(polygons(g), key=lambda p: p.area) for g in states.geometry]
    simple = shapely.make_valid(shapely.coverage_simplify(np.array(whole), TOLERANCE))
    to_page = page_transform(shapely.total_bounds(simple), W, MARGIN, TOP)
    page = {n: MultiPolygon(polygons(shapely.make_valid(nudge(shapely.transform(g, to_page))), 20))
            for n, g in zip(states.index, simple)}
    cells = {}
    for name, g in page.items():
        # Small states get a thinner margin, or their walls would close up.
        radius = shapely.length(shapely.maximum_inscribed_circle(g))
        gap = min(GAP, 0.42 * radius)
        cell = g.buffer(-gap, join_style='mitre', mitre_limit=2)
        # Remove spikes and slivers, as in Maryland, but keep the corners square.
        cell = cell.buffer(-2.5, join_style='mitre').buffer(2.5, join_style='mitre')
        cells[name] = MultiPolygon(polygons(cell, 90)) if cell.area > 90 else cell
    land = shapely.union_all(list(page.values()), grid_size=0.01)
    fruit = {}
    points = ne.gpd.GeoSeries.from_xy(*zip(*PLACES.values()), crs=4326).to_crs(CRS)
    for name, xy in zip(PLACES, to_page(shapely.get_coordinates(points.values))):
        fruit[name] = xy
    return page, cells, land, fruit


def track(page, cells, outer):
    """Evenly spaced pellets on the borders, one at every junction."""
    lines = shapely.line_merge(shapely.union_all(
        [g.boundary for g in page.values()], grid_size=0.01))
    ends, between = [], []
    for ln in shapely.get_parts(lines):
        n = max(1, round(ln.length / PITCH))
        dots = shapely.get_coordinates(
            shapely.line_interpolate_point(ln, np.linspace(0, 1, n + 1), normalized=True))
        ends += [dots[0], dots[-1]]
        between += list(dots[1:-1])
    walls = shapely.union_all([g.boundary for g in cells.values()] + [outer.boundary])
    kept = np.empty((0, 2))
    for p in [*ends, *between]:
        if walls.distance(shapely.Point(p)) < 3.4:
            continue  # the lane is too thin here
        if len(kept) and np.hypot(*(kept - p).T).min() < 0.72 * PITCH:
            continue  # crowded, as around Chesapeake Bay
        kept = np.vstack([kept, p])
    return kept


def dots(xy, r):
    return ''.join(dot_d(x, y, r) for x, y in xy)


def glow(d, ref, *layers):
    """layers: (blur in points, opacity), tightest first."""
    for blur, opacity in layers:
        d.cmd('effect.apply', ids=[ref], effect='stylize.outerGlow',
              params={'mode': 'screen', 'opacity': opacity, 'blur': blur,
                      'color': COLORS['Glow']})


def draw(stem):
    page, cells, land, fruit = geometry()
    # Out and back again closes notches where the wall would cross itself, as at Lake Superior.
    outer = land.buffer(GAP + 3 + 14, join_style='mitre', mitre_limit=2).buffer(
        -14, join_style='mitre', mitre_limit=2)
    # In and out again blunts spikes, as at Cape Cod.
    outer = outer.buffer(-10, join_style='mitre').buffer(10, join_style='mitre', mitre_limit=1.6)
    outer = MultiPolygon([shapely.Polygon(p.exterior) for p in polygons(outer)])
    rim = outer.buffer(6, join_style='mitre', mitre_limit=2)

    d = Drawing('The Fruit of Pac-Man', W, H, COLORS)
    d.layer('Screen')
    d.background('Black')

    d.layer('Maze')
    ref = d.stroke(path_d(rim), 'Outer wall', 'Wall', 2.2)
    glow(d, ref, (7, 95), (26, 85))
    d.stroke(path_d(outer), 'Inner edge of the outer wall', 'Wall', 1.4)
    ref = d.stroke(path_d(MultiPolygon([p for g in cells.values() for p in polygons(g)]), 1),
                   'State walls', 'Wall', 1.8)
    glow(d, ref, (6, 80))

    d.layer('Pellets')
    d.shape(dots(track(page, cells, outer), 1.75), 'Track pellets', 'Pellet')

    d.layer('Fruit')
    for crop, (x, y) in fruit.items():
        for color, g in sprite(crop, x, y, 3.8):
            d.shape(path_d(g, 0), f'{crop} {color.lower()}', color)

    d.layer('Type')
    d.shape(path_d(text('THE FRUIT OF PAC-MAN', W / 2, 44, 8.4, 'center'), 0),
            'Title', 'Yellow')
    d.label(W / 2 + 506, 58, '™', 22, 'Yellow')
    d.shape(path_d(text('STATE WITH THE MOST LAND IN EACH CROP', W / 2, 122, 3, 'center'), 0),
            'Subtitle', 'Text')
    left, step = 70, 296
    for i, (crop, (color, rows)) in enumerate(CROPS.items()):
        x = left + i * step
        for c, g in sprite(crop, x + 14, 1072, 2.3):
            d.shape(path_d(g, 0), f'{crop} key {c.lower()}', c)
        d.shape(path_d(text(HEADINGS.get(crop, crop).upper(), x + 36, 1064, 2.5), 0), f'{crop} heading', color)
        for j, (state, hectares) in enumerate(rows):
            y = 1098 + 22 * j
            d.shape(path_d(text(state.upper(), x, y, 2), 0), f'{crop} {state}', 'Text')
            d.shape(path_d(text(f'{hectares:,}', x + 250, y, 2, 'right'), 0),
                    f'{crop} {state} hectares', 'White')
    note = 'HECTARES IN 2023, FROM SATELLITE CROP MAPS.  FARM SURVEY TOTALS DIFFER.'
    d.shape(path_d(text(note, W / 2, 1170, 1.6, 'center'), 0), 'Note', 'Yellow')
    d.label(W / 2, 1200, 'Crops: USDA Cropland Data Layer 2023. Boundaries: Natural Earth. '
            'Map by Edward Copony. An homage to the classic game, not affiliated with or '
            'endorsed by Bandai Namco Entertainment.', 11, 'Text', justify='center')

    d.layer('Scan lines')  # upright, as on the arcade cabinet's turned screen
    step = 2.88  # six pixels at 150 ppi, so the lines stay even
    d.multiply(d.stroke(''.join(f'M{x:.2f} 0V{H}' for x in np.arange(step / 2, W, step)),
                        'Scan lines', 'Black', 0.96), 26)
    d.save(stem)


if __name__ == '__main__':
    draw(Path(__file__).resolve().parent / 'output/arcade-fruit')
