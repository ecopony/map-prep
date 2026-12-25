"""Finish the lighthouse sheet in VectorCraft: title, names, leaders and key.

    uv run finish.py               # 150 ppi, to output/
    uv run finish.py --ppi 300     # full size, to ~/geospatial-resources/lighthouses/output/

Draws on output/washington-night.png, made by main.py. Writes
lighthouses-of-washington.png and an editable .vectorcraft file. The full size is too
large for git.
"""
import sys
from pathlib import Path

import lights
from main import OUTPUT, PAGE, HEIGHT, WIDTH, to_sheet
from mapprep.vectorcraft import Drawing, line_d
from shapely.geometry import LineString

COLORS = {'Night': '#0a1019', 'Title': '#d9b95c', 'Name': '#efe3c4', 'Quiet': '#a3a493',
          'Leader': '#efe3c4', 'Red': '#e8785a'}
FONT = 'Gill Sans'
SIZE, SMALL = 10.5, 8.5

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
    'Gig Harbor': (545, 548, 'right'),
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


def draw():
    width, height = PAGE
    d = Drawing('Lighthouses of Washington', width, height, COLORS, font=FONT)
    d.background('Night')
    d.image(OUTPUT / 'washington-night.png', 'Night render')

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
    d.label(width / 2, 1096, 'LIGHTHOUSES OF WASHINGTON', 42, 'Title', justify='center',
            tracking=170)
    credits = [
        'Imagery: © ESA WorldCover project 2021, contains modified Copernicus Sentinel data '
        '(2021) processed by ESA WorldCover consortium. Lights: USCG Light List, Volume VI, '
        '2025; OpenStreetMap contributors.',
        'Terrain: Copernicus GLO-90 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH '
        '2014–2018, provided under COPERNICUS by the European Union and ESA. Heights are 3.2 '
        'times true height, and the lamps are raised.']
    for i, line in enumerate(credits):
        d.label(width / 2, 1120 + 9 * i, line, 6.2, 'Quiet', justify='center')
    lines = [
        ('Name', 'The lighthouses light this'), ('Name', 'land. Each glow ends where'),
        ('Name', 'the light is lost from sight on'), ('Name', 'a clear night. Hills leave the'),
        ('Name', 'land behind them in the dark.'), None,
        ('Red', 'Red: a light that shows red,'), ('Red', 'or white and red in turn.'), None,
        ('Quiet', 'Dark: the tower stands, but'), ('Quiet', 'its lamp is out.')]
    y = 490
    for line in lines:
        if line:
            d.label(34, y, line[1], 11, line[0])
        y += 14.5 if line else 7
    return d


if __name__ == '__main__':
    ppi = int(sys.argv[sys.argv.index('--ppi') + 1]) if '--ppi' in sys.argv else 150
    folder = OUTPUT if ppi <= 150 else Path.home() / 'geospatial-resources/lighthouses/output'
    folder.mkdir(parents=True, exist_ok=True)
    draw().save(folder / 'lighthouses-of-washington', ppi)
