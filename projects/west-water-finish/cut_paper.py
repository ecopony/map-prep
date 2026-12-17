"""Cut paper: each class is a flat sheet with a small shadow, stacked driest to wettest.

Recipe and rationale: shared/styles/cut-paper.md.
"""
import shapely

from mapprep.vectorcraft import Drawing, coast_dots_d, line_d, path_d
from sheets import H, MAPS, W, draw_cities, draw_key, draw_meridian, geometry, state_lines

COLORS = {'Sea': '#D5E2E9', 'Sea dots': '#C2D5DF', 'Neighbors': '#EEEBE2',
          'Lake': '#B5C9DC', 'Shadow': '#2A1A08', 'Line': '#FFFDF6', 'Ink': '#2E2C29'}
SERIF = 'Merriweather'


def moved(geom, x, y):
    return shapely.transform(geom, lambda a: a + (x, y))


def draw(slug, stem):
    sheet = MAPS[slug]
    breaks, bands = sheet['breaks'], sheet['bands']
    title, title_color = sheet['title']
    geo = geometry(sheet['layer'], len(bands))
    land, near, lakes = geo['land'], geo['near'], geo['lakes']
    d = Drawing(f'{title.title()}, cut paper', W, H,
                {**COLORS, 'Title': title_color,
                 **{f'Band {i}': color for i, color in enumerate(bands)}})

    d.layer('Sea')
    d.background('Sea')
    d.shape(coast_dots_d(shapely.union_all([near, land, lakes]), W, H), 'Sea dots', 'Sea dots')

    d.layer('Neighbors')
    d.shape(path_d(near), 'Canada and Mexico', 'Neighbors')

    d.layer('Bands')
    bays = land.buffer(5).buffer(-5).difference(land)
    d.shadow(moved(land, 4, 5).difference(bays), 'Country shadow', 28)
    d.shape(path_d(land), f'Under {breaks[0]}', 'Band 0')
    for c, g in enumerate(geo['sheets'], 1):
        d.shadow(moved(g, 1.6, 2.2).intersection(land), f'Shadow {c}', 24)
        d.shape(path_d(g), f'Over {breaks[c - 1]}', f'Band {c}')

    d.layer('Lines')
    d.stroke(line_d(state_lines(geo['states'], land)), 'State lines', 'Line', 1.3)
    d.shape(path_d(lakes), 'Lakes', 'Lake')
    d.stroke(path_d(land), 'Coast and border', 'Ink', 1.5)
    draw_meridian(d, geo, sheet['meridian'], top=128)

    d.layer('Cities')
    draw_cities(d, geo, sheet, r=4, edge=1.8, gap=9, halo=3.6, styles=('Medium', 'Regular'))

    d.layer('Type')
    d.label(W / 2, 80, title, 50, 'Title', SERIF, 'Bold', 'center', 90)
    d.label(W / 2, 112, sheet['subtitle'], 22, 'Ink', SERIF, 'Regular', 'center')
    for y, s in sheet['notes']:
        d.label(58, y, s, 17)

    def block(i, box):
        d.shadow(moved(box, 1.6, 2.2), 'Key shadow', 28)
        d.shape(path_d(box), f'Key {i}', f'Band {i}')

    draw_key(d, sheet, 22, 'Medium', block, sheet['meridian'])
    d.label(W / 2, 1200, sheet['credit'], 11.5, justify='center')
    d.save(stem)
