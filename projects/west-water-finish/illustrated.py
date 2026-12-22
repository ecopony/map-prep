"""Illustrated: the cut-paper sheets with an inked coast, lettering, plants and paper.

Recipe and rationale: shared/styles/illustrated.md. Phosphate and Baskerville come with
macOS; on another system pick other faces.
"""
import tempfile
import textwrap
from pathlib import Path

import shapely
from shapely.affinity import rotate, translate

from mapprep.vectorcraft import Drawing, coast_dots_d, line_d, paper_texture, path_d
from plants import PLANTS
from sheets import (H, KEY_X, MAPS, RELIEF_CREDIT, W, draw_cities, draw_key, draw_meridian,
                    geometry, state_lines)

COLORS = {"Sea": "#CBDAD6", "Sea dots": "#B3C9C6", "Neighbors": "#F2E8D6",
          "Lake": "#A9C4CB", "Shadow": "#2B1606", "Light": "#FFF6DF",
          "Line": "#FFFAEE", "Ink": "#33241A", "Teal": "#0B6F63", "Rust": "#A6401B",
          "Blue": "#14547B", "Oxblood": "#8A2416",
          "Desert": "#E2D0B2", "Desert dark": "#CDB58F", "Blush": "#DDA58A",
          "Soft shadow": "#CFBFA4",
          "Marsh": "#A9C2BE", "Marsh dark": "#8FADA9"}

# Title parts: big lettering as (x, justify, text, ink), small italics as (x, text).
# The notes, bands and key come from sheets.MAPS.
LOOKS = {
    "water-balance": {
        "big": ((873, "right", "WATER SURPLUS", "Teal"), (933, "left", "DEFICIT", "Rust")),
        "small": ((903, "and"),),
        "subtitle": ("WHAT THE SKY GIVES MINUS WHAT IT TAKES", 15, 190),
        "meridian": (2, 100),
    },
    "rainfall": {
        "big": ((700, "left", "RAIN FALLS", "Blue"),),
        "small": ((633, "Where the"),),
        "subtitle": ("AVERAGE ANNUAL PRECIPITATION, 1991–2020", 15, 190),
        # Quieter than the finished map: its lime and yellow glow on warm paper.
        "bands": ["#AE4A35", "#C66D2E", "#DBA02C", "#E6CC48", "#BDD04E",
                  "#83B645", "#449148", "#1F7568", "#1B557A", "#12305F"],
        "meridian": (1.8, 70),
    },
    "cadillac": {
        "big": ((774, "right", "NO PLACE", "Oxblood"), (903, "left", "AT ALL", "Oxblood")),
        "small": ((839, "to inhabit"),),
        "subtitle": ("WHERE RAIN FALLS SHORT OF A FARM — AND SHORT OF A TOWN — "
                     "BY MARC REISNER’S LINES", 12.5, 110),
        "meridian": (1.8, 70),
    },
}


def lettering(d, x, y, s, size, color, justify, font, style, tracking=20):
    """Show lettering: a soft offset shadow, a cream outline, then the face."""
    for dx, dy, ink, weight in ((2.6, 3.4, 'Soft shadow', 5), (0, 0, 'Line', 5),
                                (0, 0, color, 0)):
        ref = d.label(x + dx, y + dy, s, size, ink, font, style, justify, tracking)
        if weight:
            d.outline(ref, ink, weight, join='round')


def draw_type(d, sheet, look):
    """Title, notes, key and credit. Call it on the type layer."""
    for x, justify, words, color in look['big']:
        lettering(d, x, 88, words, 62, color, justify, 'Phosphate', 'Inline')
    for x, words in look['small']:
        d.label(x, 80, words, 30, 'Ink', 'Baskerville', 'Italic', 'center')
    words, size, tracking = look['subtitle']
    d.label(W / 2, 122, words, size, 'Ink', None, 'SemiBold', 'center', tracking)
    for y, s in sheet['notes']:
        d.label(58, y, s, 17)

    def chip(i, box):
        g = rotate(box.buffer(-3, join_style='mitre').buffer(3), (-1.4, 0.9, -0.5, 1.3)[i % 4])
        d.shadow(translate(g, 1.8, 2.4), 'Key shadow', 26)
        d.shape(path_d(g), f'Key {i}', f'Band {i}')

    draw_key(d, sheet, 24, 'SemiBold', chip, look['meridian'])
    source, base = sheet['credit'].split(' Base map: ')
    d.label(KEY_X, 1174, source, 11.5)
    d.label(KEY_X, 1190, f'Base map: {base}', 11.5)


def draw_relief_credit(d, sheet):
    """The credit of a sheet with hillshade: small, in lines that end above the bottom edge."""
    lines = textwrap.wrap(sheet['credit'], 125) + textwrap.wrap(RELIEF_CREDIT, 125)
    for i, s in enumerate(reversed(lines)):
        d.label(KEY_X, 1202 - 13 * i, s, 10.5)


def draw_paper(d, stem):
    """Paper on top of everything, so the key and the type share the surface of the map."""
    d.layer('Paper')
    with tempfile.TemporaryDirectory() as folder:
        paper = Path(folder) / 'paper.jpg'
        paper_texture(paper, W, H)
        d.texture(paper)
        d.save(stem)


def draw(slug, stem):
    sheet, look = MAPS[slug], LOOKS[slug]
    breaks, bands = sheet['breaks'], look.get('bands', sheet['bands'])
    geo = geometry(sheet['layer'], len(bands))
    land, near, lakes = geo['land'], geo['near'], geo['lakes']
    d = Drawing(f"{sheet['title'][0].title()}, illustrated", W, H,
                {**COLORS, **{f'Band {i}': color for i, color in enumerate(bands)}})

    d.layer('Sea')
    d.background('Sea')
    d.shape(coast_dots_d(shapely.union_all([near, land, lakes]), W, H, reach=34),
            'Sea dots', 'Sea dots')

    d.layer('Neighbors')
    d.shape(path_d(near), 'Canada and Mexico', 'Neighbors')

    d.layer('Illustrations')
    PLANTS[slug](d)

    d.layer('Bands')
    for drop, opacity in ((7, 9), (4.5, 12), (2.2, 16)):
        d.shadow(translate(land, drop * 0.8, drop), 'Country shadow', opacity)
    d.shape(path_d(land), f'Under {breaks[0]}', 'Band 0')
    below = land
    for c, g in enumerate(geo['sheets'], 1):
        own = below.difference(g)  # only the band directly under this sheet
        for drop, opacity in ((3.6, 12), (1.8, 20)):
            d.shadow(translate(g, drop * 0.75, drop).intersection(own), f'Shadow {c}', opacity)
        d.shape(path_d(g), f'Over {breaks[c - 1]}', f'Band {c}')
        below = g

    d.layer('Lines')
    d.props(d.stroke(line_d(state_lines(geo['states'], land)), 'State lines', 'Line', 1.25),
            opacity=85)
    d.shape(path_d(lakes), 'Lakes', 'Lake')
    # A filled shape, not a stroke: thicker at the lower right, like a pen line.
    ink = translate(land.buffer(1.25), 0.7, 0.9).union(land.buffer(0.5)).difference(
        land.buffer(-0.45))
    d.shape(path_d(ink, 0), 'Inked coast', 'Ink')
    draw_meridian(d, geo, look['meridian'], top=150)

    d.layer('Cities')
    draw_cities(d, geo, sheet, r=4.2, edge=2.2, gap=10, halo=4, styles=('SemiBold', 'Medium'))

    d.layer('Type')
    draw_type(d, sheet, look)
    draw_paper(d, stem)
