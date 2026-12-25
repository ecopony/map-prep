"""Finish the lighthouse sheet in VectorCraft: title, names, leaders and key.

    uv run finish.py               # 150 ppi, to output/
    uv run finish.py --ppi 300     # full size, to ~/geospatial-resources/lighthouses/output/
    uv run finish.py --look beams  # the sheet with turning beams

Draws on output/washington-night.png (or -beams.png), made by main.py. Writes
lighthouses-of-washington.png and an editable .vectorcraft file. The full size is too
large for git.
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
from mapprep.vectorcraft import Drawing, line_d
from shapely.geometry import LineString

COLORS = {'Night': '#0a1019', 'Title': '#d9b95c', 'Name': '#efe3c4', 'Quiet': '#a3a493',
          'Leader': '#efe3c4', 'Red': '#e8785a'}
FONT = 'Gill Sans'
SIZE, SMALL = 10.5, 8.5

# The light on the title: how far down the page it starts and is full. A shadow is as long
# as REACH times the distance to the lamp.
LIT, REACH = (905, 1075), 0.20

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


def page(lon, lat):
    x, y = to_sheet(lon, lat)
    return float(x) * PAGE[0] / WIDTH, (HEIGHT - float(y)) * PAGE[1] / HEIGHT


def title(d, color='Title'):
    d.label(PAGE[0] / 2, 1092, 'LIGHTHOUSES OF WASHINGTON', 42, color, justify='center',
            tracking=170)


def title_shadow(night):
    """The night picture with the title standing on it, lit from the mouth of the Columbia.

    The letters are walls and the lamp is above North Head and Cape Disappointment, so
    the shadow of a letter is the letter made larger from the point of the lamp: it points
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
    lamps = [page(lon, lat) for name, lon, lat, *_ in lights.washington()
             if name in ('North Head', 'Cape Disappointment')]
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
    light = (ease * ease * (3 - 2 * ease) / (1 + (far / 230) ** 2))[..., None]
    gray = land.mean(axis=2, keepdims=True)
    # Take some blue out where the light is, or blue land and yellow light make gray.
    lit = land * (1 - light * np.array([0, 0.2, 0.55])) + light * (5.0 * gray + 0.010) * np.array([1.0, 0.60, 0.20])
    out[top:] = to_srgb(lit * (1 - 0.93 * shadow[..., None]))
    return Image.fromarray((out * 255).round().astype('uint8'))


def draw(look):
    width, height = PAGE
    d = Drawing('Lighthouses of Washington', width, height, COLORS, font=FONT)
    d.background('Night')
    night = Image.open(OUTPUT / f'washington-night{SUFFIX[look]}.png').convert('RGB')
    under = CACHE / f'under-{look}-{os.getpid()}.png'     # save() reads it later
    title_shadow(night).save(under)
    d.image(under, 'Night render')

    d.layer('Lighthouses')
    for name, lon, lat, reach, colors in lights.washington():
        x, y = page(lon, lat)
        tx, ty, side = PLACES[name]
        sign = 1 if side == 'left' else -1
        elbow = tx - sign * 26
        start = LineString([(x, y), (elbow, ty)]).interpolate(5)
        path = line_d(LineString([start, (elbow, ty), (tx - sign * 5, ty)]))
        # A dark edge keeps the thin line visible on bright land.
        d.multiply(d.stroke(path, f'{name} leader edge', 'Night', 1.7), 45)
        d.props(d.stroke(path, f'{name} leader', 'Leader', 0.6), opacity=90)
        if not reach:
            d.dot(x, y, 2.4, name, 'Night', 'Name', 0.9)
        d.label(tx, ty + 3.4, name, SIZE, 'Name', justify=side)
        note = f'{round(reach / 1852)} nautical miles' if reach else 'dark'
        d.label(tx, ty + 14, note, SMALL, 'Red' if 'R' in colors else 'Quiet', justify=side)

    d.layer('Title and key')
    title(d)
    credits = [
        'Imagery: © ESA WorldCover project 2021, contains modified Copernicus Sentinel data '
        '(2021) processed by ESA WorldCover consortium. Lights: USCG Light List, Volume VI, '
        '2025; OpenStreetMap contributors.',
        'Terrain: Copernicus GLO-90 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH '
        '2014–2018, provided under COPERNICUS by the European Union and ESA. Heights are 3.2 '
        'times true height, and the lamps are raised.']
    d.label(width / 2, 1115, 'Map by Edward Copony', 9.5, 'Name', justify='center')
    for i, line in enumerate(credits):
        d.label(width / 2, 1128 + 9 * i, line, 6.2, 'Quiet', justify='center')
    if look == 'beams':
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
    y, size, lead = (476, 10.5, 13.4) if look == 'beams' else (490, 11, 14.5)
    for line in lines:
        if line:
            d.label(34, y, line[1], size, line[0])
        y += lead if line else 6.5
    return d


if __name__ == '__main__':
    ppi = int(sys.argv[sys.argv.index('--ppi') + 1]) if '--ppi' in sys.argv else 150
    folder = OUTPUT if ppi <= 150 else Path.home() / 'geospatial-resources/lighthouses/output'
    folder.mkdir(parents=True, exist_ok=True)
    look = sys.argv[sys.argv.index('--look') + 1] if '--look' in sys.argv else 'glow'
    draw(look).save(folder / f'lighthouses-of-washington{SUFFIX[look]}', ppi)
    (CACHE / f'under-{look}-{os.getpid()}.png').unlink()
