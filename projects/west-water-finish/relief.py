"""Relief: the illustrated sheet with the bands as a 3D model, rendered in Blender.

The height of a band is its value, not terrain: on the water-balance sheet the driest
band is a thin sheet on the table and each wetter band stands higher. Blender draws only
the model, seen from the south at a tilt, on a transparent ground. VectorCraft draws everything else and puts the
lines, lakes, meridian and cities on the model with the same projection.

Recipe and rationale: shared/styles/relief.md. Set BLENDER if Blender is not in the
default macOS place.
"""
import json
import math
import os
import subprocess
from pathlib import Path

import numpy as np
import shapely
from PIL import Image, ImageDraw
from shapely.geometry import MultiPolygon

from illustrated import COLORS, LOOKS, draw_paper, draw_type
from mapprep.vectorcraft import Drawing, coast_dots_d, line_d, path_d, polygons
from plants import PLANTS
from sheets import H, MAPS, W, draw_cities, draw_meridian, geometry, state_lines

BLENDER = os.environ.get('BLENDER') or '/Applications/Blender.app/Contents/MacOS/Blender'
CACHE = Path(__file__).resolve().parent / 'cache'

CELL = 0.5        # page points for each cell of the model; about one pixel at 150 ppi
PPI = 150
TILT = 58         # degrees from the horizon; 90 is straight down
MAP_TOP = 200     # page y of the northern edge of the country, at ground level
TITLE = (340, 20, W - 340, 140)   # no lake behind the title
SUN = {'sun_azimuth': 315, 'sun_elevation': 52, 'sun_softness': 5, 'sky': 0.48}

# levels: the value of each band in the sheet's units. The lowest band is `base` units
# thick, so the country is a solid block. scale: page points per unit.
# note: an extra note that tells the reader what height means; the other notes move up
# by `notes_up` to make room for it above the plants.
RELIEF = {
    "water-balance": {
        # Class midpoints; the open classes stand at +-50, so the tails are not to scale.
        "levels": (-50, -30, -15, -7.5, -2.5, 2.5, 7.5, 15, 30, 50),
        "base": 10,
        "scale": 0.6,
        "notes_up": 64,
        "note": (1111, "Height shows the same balance: the higher the land\n"
                       "stands, the more water it has to spare."),
    },
}
ONLY = tuple(RELIEF)


def mask(geom, x0, y0, shape):
    """Polygons as a grid of 0 and 1. Largest first, so an island in a hole stays."""
    img = Image.new('L', shape[::-1], 0)
    pen = ImageDraw.Draw(img)
    for p in sorted(polygons(geom), key=lambda p: -p.area):
        for ring, value in [(p.exterior, 1), *((r, 0) for r in p.interiors)]:
            xy = (shapely.get_coordinates(ring) - (x0, y0)) / CELL
            pen.polygon([tuple(v) for v in xy], fill=value)
    return np.asarray(img, dtype=np.int8)


class View:
    """The class of every cell, and the projection that the camera in Blender uses."""

    def __init__(self, geo, relief):
        x0, y0, x1, y1 = geo['land'].bounds
        self.x0, self.y0 = math.floor(x0) - 4, math.floor(y0) - 4
        shape = (int((y1 - self.y0 + 4) / CELL), int((x1 - self.x0 + 4) / CELL))
        # sheets[c - 1] holds class c and every wetter one, so the class is a count.
        self.cls = mask(geo['land'], self.x0, self.y0, shape) - 1
        for g in geo['sheets']:
            self.cls += mask(g, self.x0, self.y0, shape)
        low = min(relief['levels']) - relief['base']
        self.heights = [(v - low) * relief['scale'] for v in relief['levels']]
        t = math.radians(TILT)
        self.sin, self.cos = math.sin(t), math.cos(t)
        self.anchor = geo['land'].bounds[1] - (MAP_TOP - H / 2) / self.sin

    def height(self, xy):
        j = np.rint((xy[:, 1] - self.y0) / CELL).astype(int)
        i = np.rint((xy[:, 0] - self.x0) / CELL).astype(int)
        inside = (j >= 0) & (j < self.cls.shape[0]) & (i >= 0) & (i < self.cls.shape[1])
        c = np.where(inside, self.cls[j.clip(0, self.cls.shape[0] - 1),
                                      i.clip(0, self.cls.shape[1] - 1)], -1)
        return np.append(self.heights, 0.0)[c]

    def project(self, xy, z):
        return np.column_stack((xy[:, 0], H / 2 + (xy[:, 1] - self.anchor) * self.sin
                                - z * self.cos))

    def flat(self, xy):
        """Flat page to the tilted page, at ground level."""
        return self.project(xy, 0)

    def draped(self, xy):
        """Flat page to the tilted page, on the surface of the model."""
        return self.project(xy, self.height(xy))

    def point(self, x, y):
        return self.draped(np.array([[x, y]], float))[0]

    def render(self, stem, colors):
        """Start Blender and return the image of the model, the size of the page."""
        CACHE.mkdir(exist_ok=True)
        grid, out = CACHE / f'{stem}-classes.npy', CACHE / f'{stem}-model.png'
        np.save(grid, self.cls)
        spec = {'grid': str(grid), 'out': str(out), 'x0': self.x0, 'y0': self.y0,
                'cell': CELL, 'heights': self.heights, 'colors': colors,
                'ground': COLORS['Sea'], 'width': W, 'height': H, 'ppi': PPI,
                'tilt': TILT, 'anchor': self.anchor, 'samples': 192, 'smooth': True, **SUN}
        spec_path = CACHE / f'{stem}-spec.json'
        spec_path.write_text(json.dumps(spec))
        if not Path(BLENDER).exists():
            raise SystemExit(f'No Blender at {BLENDER}. Set BLENDER.')
        run = subprocess.run([BLENDER, '-b', '--factory-startup', '--python',
                              str(Path(__file__).with_name('relief_scene.py')), '--',
                              str(spec_path)], capture_output=True, text=True)
        if run.returncode or not out.exists():
            raise SystemExit((run.stdout + run.stderr)[-3000:])
        return out


def draw(slug, stem):
    sheet, look, relief = MAPS[slug], LOOKS[slug], RELIEF[slug]
    breaks, bands = sheet['breaks'], look.get('bands', sheet['bands'])
    # The tilt shows more of the neighbors than the flat page does, and it moves the
    # lakes, so the title is kept clear below, on the tilted page.
    geo = geometry(sheet['layer'], len(bands), clear=(0, -9000, 1, -8999), bleed=320)
    view = View(geo, relief)
    model = view.render(Path(stem).name, bands)

    def on_ground(g):
        return shapely.make_valid(shapely.transform(g, view.flat))

    def on_model(g, step=2.0):
        return shapely.transform(shapely.segmentize(g, step), view.draped)

    land, near = on_ground(geo['land']), on_ground(geo['near'])
    # A lake on the land lies flat on its band, above the model. A lake at ground level
    # (the Great Lakes) goes below the model, so the land in front of it covers its edge.
    high, low = [], []
    for g in polygons(geo['lakes']):
        z = view.height(shapely.get_coordinates(g.representative_point()))[0]
        if z:
            high.append(shapely.transform(g, lambda xy, z=z: view.project(xy, z)))
        elif not on_ground(g).intersects(shapely.box(*TITLE)):
            low.append(on_ground(g))
    high, low = MultiPolygon(high), shapely.union_all(low)

    d = Drawing(f"{sheet['title'][0].title()}, relief", W, H,
                {**COLORS, **{f'Band {i}': color for i, color in enumerate(bands)}})

    d.layer('Sea')
    d.background('Sea')
    d.shape(coast_dots_d(shapely.union_all([near, land, low]), W, H, reach=34),
            'Sea dots', 'Sea dots')

    d.layer('Neighbors')
    d.shape(path_d(near), 'Canada and Mexico', 'Neighbors')
    d.shape(path_d(low), 'Lakes at ground level', 'Lake')

    d.layer('Illustrations')
    PLANTS[slug](d)

    d.layer('Bands')
    d.image(model, 'Relief model')

    d.layer('Lines')
    d.props(d.stroke(line_d(on_model(state_lines(geo['states'], geo['land']))),
                     'State lines', 'Line', 1.25), opacity=85)
    d.shape(path_d(high), 'Lakes', 'Lake')
    draw_meridian(d, geo, look['meridian'], top=150, place=on_model)

    d.layer('Cities')
    draw_cities(d, geo, sheet, r=4.2, edge=2.2, gap=10, halo=4,
                styles=('SemiBold', 'Medium'), at=view.point)

    d.layer('Type')
    notes = [(y - relief['notes_up'], s) for y, s in sheet['notes']]
    draw_type(d, {**sheet, 'notes': (*notes, relief['note'])}, look)
    draw_paper(d, stem)
