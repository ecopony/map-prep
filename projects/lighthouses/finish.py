"""Finish the lighthouse sheet in VectorCraft: title, names, leaders and key.

    uv run finish.py               # 150 ppi, to output/
    uv run finish.py --ppi 300     # full size, to ~/geospatial-resources/lighthouses/output/
    uv run finish.py --look beams  # the sheet with turning beams
    uv run finish.py --sheet coast --look beams    # Washington to California

Draws on the night picture that main.py makes. Writes a .png and an editable .vectorcraft
file. The full size is too large for git.
"""
import os
import sys
import tempfile
from pathlib import Path

import lights
import numpy as np
from PIL import Image
from scipy import ndimage
from main import CACHE, HEIGHT, OUTPUT, PAGE, SUFFIX, WIDTH, to_linear, to_sheet, to_srgb
from sheet import NAME, S
from mapprep.vectorcraft import Drawing, line_d
from shapely.geometry import LineString

COLORS = {'Night': '#0a1019', 'Title': '#d9b95c', 'Name': '#efe3c4', 'Quiet': '#a3a493',
          'Leader': '#efe3c4', 'Red': '#e8785a', 'Green': '#8fcf8a'}
FONT = 'Gill Sans'
SIZE, SMALL = 10.5, 8.5

# The title: text, size, tracking and baseline; the lights that throw its shadow; how far
# down the page their light starts and is full, and how fast it fades to the sides. A
# shadow is as long as REACH times the distance to the lamp.
TITLE = {
    'washington': ('LIGHTHOUSES OF WASHINGTON', 42, 170, 1092,
                   ('North Head', 'Cape Disappointment'), (905, 1075), 230),
    'coast': ('WEST COAST LIGHTHOUSES', 47, 170, 1660,
              ('Point Vicente', 'Point Fermin', 'Los Angeles', 'Long Beach'), (1465, 1640), 230),
}[NAME]
LIT, REACH = TITLE[5], 0.20
CREDITS = {'washington': (1120, 9, 6.2), 'coast': (1696, 9, 6.2)}[NAME]   # y, pitch, size

# Where each name goes: x, y in points and the side of the text that is at x. The leader
# goes from the lamp to the name. East names stand on the dark foothills in one column,
# west names on the sea or on Vancouver Island.
EAST, NORTH, STRAIT = 752, 648, 384
PLACES = {
    'Patos Island': (NORTH, 60, 'left'),
    'Burrows Island': (NORTH, 162, 'left'),
    'Cattle Point': (NORTH, 190, 'left'),
    'Turn Point': (STRAIT, 98, 'right'),
    'Lime Kiln': (STRAIT, 168, 'right'),
    'New Dungeness': (STRAIT, 262, 'right'),
    'Admiralty Head': (EAST, 250, 'left'),
    'Point Wilson': (EAST, 286, 'left'),
    'Marrowstone Point': (EAST, 314, 'left'),
    'Bush Point': (EAST, 342, 'left'),
    'Mukilteo': (EAST, 370, 'left'),
    'Point No Point': (EAST, 400, 'left'),
    'West Point': (EAST, 440, 'left'),
    'Alki Point': (EAST, 478, 'left'),
    'Point Robinson': (EAST, 530, 'left'),
    'Browns Point': (EAST, 566, 'left'),
    'Gig Harbor': (EAST, 608, 'left'),
    'Dofflemyer Point': (569, 680, 'left'),
    'Cape Flattery': (110, 292, 'right'),
    'Destruction Island': (150, 432, 'right'),
    'Grays Harbor': (150, 703, 'right'),
    'North Head': (124, 886, 'right'),
    'Cape Disappointment': (124, 928, 'right'),
}

# The coast has one line for each light: the range, then the name. (x, side, {name: y}).
COLUMNS = [
    (304, 'right', {'Turn Point': 26}),
    (318, 'right', {'Lime Kiln': 53}),
    (450, 'left', {name: 26 + 13.5 * i for i, name in enumerate([
        'Patos Island', 'Cattle Point', 'Burrows Island', 'Point Wilson', 'Admiralty Head',
        'Marrowstone Point', 'Bush Point', 'Mukilteo', 'Point No Point', 'West Point',
        'Alki Point', 'Point Robinson', 'Browns Point', 'Gig Harbor', 'Dofflemyer Point'])}),
    (331, 'right', {'New Dungeness': 117}),
    (202, 'right', {'Cape Flattery': 74, 'Destruction Island': 142, 'Grays Harbor': 214,
                    'North Head': 264, 'Cape Disappointment': 279, 'Tillamook Rock': 304,
                    'Cape Meares': 346, 'Yaquina Head': 414, 'Yaquina Bay': 429,
                    'Cleft of the Rock': 454, 'Heceta Head': 471, 'Umpqua River': 515}),
    (178, 'right', {'Cape Arago': 544, 'Coquille River': 564, 'Cape Blanco': 590,
                    'Pelican Bay': 662, 'St. George Reef': 682, 'Battery Point': 699,
                    'Trinidad Head': 757, 'Punta Gorda': 831}),
    (208, 'right', {'Point Cabrillo': 916, 'Point Arena': 952}),
    (270, 'right', {'Point Reyes': 1034, 'Point Bonita': 1051, 'Farallon Island': 1074,
                    'Point Montara': 1092, 'Pigeon Point': 1121}),
    (442, 'left', {'East Brother': 1032, 'Alcatraz': 1046, 'Yerba Buena': 1060,
                   'Fort Point': 1074, 'Mile Rocks': 1088}),
    (460, 'left', {'Santa Cruz Harbor': 1132, 'Santa Cruz': 1147}),
    (336, 'right', {'Point Pinos': 1170, 'Point Sur': 1202}),
    (402, 'right', {'Piedras Blancas': 1260, 'Point San Luis': 1307}),
    (450, 'right', {'Point Conception': 1375}),
    (634, 'left', {'Santa Barbara': 1362}),
    (672, 'left', {'Point Hueneme': 1387}),
    (546, 'right', {'Anacapa Island': 1428}),
    (624, 'right', {'Point Vicente': 1450}),
    (612, 'right', {'Point Fermin': 1469}),
    (754, 'left', {'Long Beach': 1424, 'Los Angeles': 1452}),
    (706, 'right', {'Point Loma': 1535}),
]
if NAME == 'coast':
    PLACES = {name: (x, y, side) for x, side, names in COLUMNS for name, y in names.items()}


def page(lon, lat):
    x, y = to_sheet(lon, lat)
    return float(x) * PAGE[0] / WIDTH, (HEIGHT - float(y)) * PAGE[1] / HEIGHT


def title(d, color='Title'):
    text, size, tracking, y = TITLE[:4]
    d.label(PAGE[0] / 2, y, text, size, color, justify='center', tracking=tracking)


def title_shadow(night):
    """The night picture with the title standing on it, lit from the nearest group of lights.

    The letters are walls and the lamp is in the middle of the group, so the shadow of a letter is the letter made larger from the point of the lamp: it points
    away from the lamp and is longer farther out. A faint light from the lamp, only near
    the title, gives the shadows something to stand in.
    """
    with tempfile.TemporaryDirectory() as folder:  # the letters as VectorCraft draws them
        d = Drawing('Title', *PAGE, {'Night': '#000000', 'Title': '#ffffff'}, font=FONT)
        d.background('Night')
        title(d)
        d.save(Path(folder) / 'title', night.width * 72 // PAGE[0])
        letters = Image.open(Path(folder) / 'title.png').convert('L')
    px = night.width / PAGE[0]
    top = int(LIT[0] * px)
    lamps = [page(lon, lat) for name, lon, lat, *_ in lights.on(NAME)
             if name in TITLE[4]]
    cx, cy = np.mean(lamps, axis=0) * px
    size = (night.width, night.height - top)
    shadow = np.zeros(size[::-1], 'float32')
    for t in np.linspace(0, 1, 120):               # up the wall of the letter
        k = 1 / (1 + REACH * t)
        copy = letters.transform(size, Image.AFFINE, (k, 0, cx * (1 - k), 0, k,
                                 cy * (1 - k) + top * k), Image.BILINEAR)
        copy = ndimage.gaussian_filter(np.asarray(copy, 'float32') / 255, (0.15 + 0.9 * t) * px)
        shadow = np.maximum(shadow, copy * (1 - 0.45 * t))

    out = np.asarray(night, 'float32') / 255
    land = to_linear(out[top:])
    rows, cols = np.mgrid[top:night.height, 0:night.width].astype('float32')
    far = np.hypot(cols - cx, rows - cy) / px
    ease = ((rows / px - LIT[0]) / (LIT[1] - LIT[0])).clip(0, 1)
    light = (ease * ease * (3 - 2 * ease) / (1 + (far / TITLE[6]) ** 2))[..., None]
    gray = land.mean(axis=2, keepdims=True)
    # Take some blue out where the light is, or blue land and yellow light make gray.
    lit = land * (1 - light * np.array([0, 0.2, 0.55])) + light * (5.0 * gray + 0.010) * np.array([1.0, 0.60, 0.20])
    out[top:] = to_srgb(lit * (1 - 0.93 * shadow[..., None]))
    return Image.fromarray((out * 255).round().astype('uint8'))


def draw(look):
    width, height = PAGE
    d = Drawing(TITLE[0].title(), width, height, COLORS, font=FONT)
    d.background('Night')
    night = Image.open(OUTPUT / f'{S.picture}{SUFFIX[look]}.png').convert('RGB')
    under = CACHE / f'under-{look}-{os.getpid()}.png'  # save() reads it later
    title_shadow(night).save(under)
    d.image(under, 'Night render')

    d.layer('Lighthouses')
    for name, lon, lat, reach, colors in lights.on(NAME):
        x, y = page(lon, lat)
        tx, ty, side = PLACES[name]
        sign = 1 if side == 'left' else -1
        elbow = tx - sign * min(26, max(8, abs(x - tx)))
        start = LineString([(x, y), (elbow, ty)]).interpolate(5)
        path = line_d(LineString([start, (elbow, ty), (tx - sign * 5, ty)]))
        # A dark edge keeps the thin line visible on bright land.
        d.multiply(d.stroke(path, f'{name} leader edge', 'Night', 1.7), 45)
        d.props(d.stroke(path, f'{name} leader', 'Leader', 0.6), opacity=90)
        if not reach:
            d.dot(x, y, 2.4 if NAME == 'washington' else 1.8, name, 'Night', 'Name', 0.9)
        tone = 'Green' if colors == 'G' else 'Red' if 'R' in colors else 'Quiet'
        if NAME == 'coast':
            text = tx + sign * 15 if reach else tx
            d.label(text, ty + 3.4, name, SIZE, 'Name' if reach else 'Quiet', justify=side)
            if reach:
                number = '?' if name in lights.ASSUMED else str(round(reach / 1852))
                d.label(tx + sign * 6, ty + 3.4, number, SIZE, tone,
                        justify='center')
            continue
        d.label(tx, ty + 3.4, name, SIZE, 'Name', justify=side)
        note = f'{round(reach / 1852)} nautical miles' if reach else 'dark'
        d.label(tx, ty + 14, note, SMALL, tone, justify=side)

    d.layer('Title and key')
    title(d)
    credits = [
        'Imagery: © ESA WorldCover project 2021, contains modified Copernicus Sentinel data '
        '(2021) processed by ESA WorldCover consortium. Lights: USCG Light List, Volume VI, '
        '2025; OpenStreetMap contributors.',
        'Terrain: Copernicus GLO-90 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH '
        '2014–2018, provided under COPERNICUS by the European Union and ESA. '
        f'Heights are {S.exaggeration:g} times true height, and the lamps are raised. Map by Edward Copony.']
    for i, line in enumerate(credits):
        d.label(width / 2, CREDITS[0] + CREDITS[1] * i, line, CREDITS[2], 'Quiet', justify='center')
    if NAME == 'coast':
        NUMBERS = {15: 'Fifteen', 16: 'Sixteen', 17: 'Seventeen'}
        turning = sum(name in lights.TURNS for name, *_ in lights.on(NAME))
        lines = [
            ('Name', 'A lamp that stands still shines'), ('Name', 'in a circle. A lamp that turns'),
            ('Name', 'throws beams.'), None,
            ('Name', 'This is one moment of one night.'),
            ('Name', f'{NUMBERS[turning]} lamps turn. Their directions'),
            ('Name', 'are random, and most throw more'), ('Name', 'beams than are drawn.'), None,
            ('Name', 'Light ends where it is lost from'), ('Name', 'sight in clear air. The number is'),
            ('Name', 'that distance in nautical miles.'), ('Name', 'A cut circle is a light hidden'),
            ('Name', 'on one side.'), None,
            ('Red', 'Red: a light that shows red,'), ('Red', 'or white and red in turn.'), None,
            ('Green', 'Green: a green harbor light.')]
    elif look == 'beams':
        lines = [
            ('Name', 'A lamp that stands still shines'), ('Name', 'in a circle. A lamp that turns'),
            ('Name', 'throws beams.'), None,
            ('Name', 'This is one moment of one night.'), ('Name', 'Nine lamps turn. Their directions'),
            ('Name', 'are random, and most throw more'), ('Name', 'beams than are drawn.'), None,
            ('Name', 'Light ends where it is lost from'), ('Name', 'sight in clear air. A cut circle'),
            ('Name', 'is a light hidden on one side.'), None,
            ('Red', 'Red: a light that shows red,'), ('Red', 'or white and red in turn.')]
    else:
        lines = [
            ('Name', 'The lighthouses light this'), ('Name', 'land. Each glow ends where'),
            ('Name', 'the light is lost from sight on'), ('Name', 'a clear night. Hills leave the'),
            ('Name', 'land behind them in the dark.'), None,
            ('Red', 'Red: a light that shows red,'), ('Red', 'or white and red in turn.')]
    lines += [None, ('Quiet', 'Dark: the tower stands, but'), ('Quiet', 'its lamp is out.')]
    x = 34
    y, size, lead = (476, 10.5, 13.4) if look == 'beams' else (490, 11, 14.5)
    if NAME == 'coast':
        x, y, size, lead = 34, 1168, 12, 15.6
    for line in lines:
        if line:
            d.label(x, y, line[1], size, line[0])
        y += lead if line else lead / 2
    return d


if __name__ == '__main__':
    ppi = int(sys.argv[sys.argv.index('--ppi') + 1]) if '--ppi' in sys.argv else 150
    folder = OUTPUT if ppi <= 150 else Path.home() / 'geospatial-resources/lighthouses/output'
    folder.mkdir(parents=True, exist_ok=True)
    look = sys.argv[sys.argv.index('--look') + 1] if '--look' in sys.argv else 'glow'
    draw(look).save(folder / f'{S.file}{SUFFIX[look]}', ppi)
    (CACHE / f'under-{look}-{os.getpid()}.png').unlink()
