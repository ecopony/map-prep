"""Draw a finished map in VectorCraft from prepared layers.

A `Drawing` queues VectorCraft commands and runs them in one go with vectorcraft-cli, so
no window has to be open. Geometry is in page points, y down: project the layers first and
move them to the page with `page_transform`.

Needs no GDAL. Set VECTORCRAFT_CLI if the program is not in the default macOS place.
"""
import json
import os
import subprocess
from pathlib import Path

import numpy as np
import shapely
from PIL import Image
from shapely.geometry import MultiPolygon

DEFAULT_CLI = '/Applications/VectorCraft.app/Contents/MacOS/vectorcraft-cli'


# ---------- geometry ----------
def page_transform(bounds, width, margin, top):
    """Return a function from projected coordinates to the page, for shapely.transform.

    bounds: projected extent that must fill the page between the side margins.
    """
    x0, _, x1, y1 = bounds
    scale = (width - 2 * margin) / (x1 - x0)

    def to_page(xy):
        return np.column_stack(((xy[:, 0] - x0) * scale + margin,
                                (y1 - xy[:, 1]) * scale + top))
    return to_page


def polygons(geom, min_area=0.0):
    return [p for p in shapely.get_parts(geom)
            if p.geom_type == 'Polygon' and p.area >= min_area]


def fill_holes(geom, max_area=150):
    return MultiPolygon([shapely.Polygon(
        p.exterior, [h for h in p.interiors if shapely.Polygon(h).area > max_area])
        for p in polygons(geom)])


def rounded(geom, r):
    """Round corners both ways and drop what a knife could not cut."""
    return geom.buffer(-r).buffer(2 * r).buffer(-r)


# ---------- path data ----------
def path_d(geom, min_area=6):
    """Path data for polygons. Pieces smaller than min_area are dropped."""
    out = []
    for p in polygons(geom, min_area):
        for ring in [p.exterior, *p.interiors]:
            xy = shapely.get_coordinates(ring)[:-1]
            out.append('M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in xy) + 'Z')
    return ''.join(out)


def line_d(geom):
    out = []
    for ln in shapely.get_parts(geom):
        xy = shapely.get_coordinates(ln)
        if len(xy) > 1:
            out.append('M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in xy))
    return ''.join(out)


def dot_d(x, y, r):
    k = 0.5523 * r
    return (f'M{x - r:.2f} {y:.2f}c0 {-k:.2f} {r - k:.2f} {-r:.2f} {r:.2f} {-r:.2f}'
            f's{r:.2f} {r - k:.2f} {r:.2f} {r:.2f}s{k - r:.2f} {r:.2f} {-r:.2f} {r:.2f}'
            f's{-r:.2f} {k - r:.2f} {-r:.2f} {-r:.2f}Z')


def coast_dots_d(coast, width, height, pitch=6.4, reach=30, big=1.75, small=0.4):
    """Halftone water: dots shrink from the coast until they disappear at `reach`."""
    n = np.arange(-2, int(2 * max(width, height) / pitch))
    gx, gy = np.meshgrid(n, n)
    keep = (gx + gy) % 2 == 0
    h = pitch / 2 ** 0.5
    x, y = gx[keep] * h, gy[keep] * h
    on = (x < width + 5) & (y < height + 5)
    x, y = x[on], y[on]
    shapely.prepare(coast)
    far = shapely.distance(coast, shapely.points(x, y))
    r = big * (1 - far / reach)
    on = (far > 0) & (r > small)
    return ''.join(dot_d(*v) for v in zip(x[on], y[on], r[on]))


# ---------- texture ----------
def paper_texture(path, width, height, ppi=150, strength=7.5):
    """Write a sheet of cold-press paper: soft bumps lit from the upper left.

    The mean is middle gray, so Soft Light leaves the colors alone on average. Above a
    strength of about 10 it looks like leather on dark colors.
    """
    rng = np.random.default_rng(100)
    w, h = width * ppi // 72, height * ppi // 72
    bumps = np.zeros((h, w), np.float32)
    for step, weight in ((3, 0.45), (6, 1.0), (14, 1.3), (60, 1.6)):
        small = rng.random((h // step + 2, w // step + 2), np.float32) * 255
        smooth = Image.fromarray(small).resize((w, h), Image.Resampling.BICUBIC)
        bumps += weight * np.asarray(smooth) / 255
    gy, gx = np.gradient(bumps)
    light = gx + gy
    light = (light - light.mean()) / light.std()
    Image.fromarray(np.uint8(np.clip(127.5 + strength * light, 0, 255))).save(
        path, quality=88)


# ---------- drawing ----------
class Drawing:
    """One VectorCraft document. Colors are global swatches, named when they are added."""

    def __init__(self, name, width, height, colors, font='Kumbh Sans'):
        """width, height: points. colors: {swatch name: hex}."""
        self.width, self.height, self.font = width, height, font
        self.steps = []
        self.swatches = {}  # our name -> reference to the name VectorCraft gave it
        self.cmd('file.new', name=name, width=width, height=height, units='Inches',
                 colorMode='rgb')
        for key, color in colors.items():
            # VectorCraft renames a duplicate, so keep a reference to the name it returns.
            made = self.cmd('swatch.new', name=f'Map {key}', color=color, **{'global': True})
            self.swatches[key] = made.replace('.id', '.name')

    def cmd(self, command, **params):
        """Queue a command and return a reference to the id of its result."""
        self.steps.append({'command': command, 'params': params})
        return f'${len(self.steps) - 1}.id'

    def props(self, ref, **props):
        self.cmd('object.setProps', ids=[ref], **props)
        return ref

    def layer(self, name):
        """Add a layer on top. Everything after this goes on it."""
        ref = self.cmd('layer.new', name=name, top=True)
        self.cmd('layer.setCurrent', id=ref)

    def fill(self, ref, name, color):
        self.cmd('paint.setFill', ids=[ref], swatch=self.swatches[color])
        self.cmd('paint.setStroke', ids=[ref], none=True)
        return self.props(ref, name=name)

    def outline(self, ref, color, weight, **style):
        self.cmd('paint.setStroke', ids=[ref], swatch=self.swatches[color])
        self.cmd('stroke.set', ids=[ref], weight=weight, **style)
        return ref

    def background(self, color):
        return self.fill(self.cmd('shape.rectangle', x=0, y=0, width=self.width,
                                  height=self.height), color, color)

    def shape(self, d, name, color):
        return self.fill(self.cmd('path.create', anchors=[], d=d, closed=True), name, color)

    def stroke(self, d, name, color, weight):
        ref = self.cmd('path.create', anchors=[], d=d)
        self.cmd('paint.setFill', ids=[ref], none=True)
        self.outline(ref, color, weight, cap='round', join='round')
        return self.props(ref, name=name)

    def dot(self, x, y, r, name, color, edge, weight):
        ref = self.fill(self.cmd('shape.ellipse', x=x - r, y=y - r, width=2 * r,
                                 height=2 * r), name, color)
        return self.outline(ref, edge, weight)

    def label(self, x, y, s, size, color='Ink', font=None, style='Regular',
              justify='left', tracking=0):
        ref = self.cmd('text.create', x=x, y=y, text=s, size=size, font=font or self.font,
                       style=style, justify=justify)
        if tracking:
            self.cmd('text.setStyle', ids=[ref], tracking=tracking)
        self.cmd('paint.setFill', ids=[ref], swatch=self.swatches[color])
        return ref

    def multiply(self, ref, opacity):
        """See-through ink: overlaps get darker."""
        return self.props(ref, opacity=opacity, blend='Multiply')

    def shadow(self, geom, name, opacity, color='Shadow'):
        return self.multiply(self.shape(path_d(geom), name, color), opacity)

    def image(self, path, name):
        """Put an embedded image the size of the sheet on the current layer."""
        self.cmd('file.place', path=str(path), link=False,
                 rect=[0, 0, self.width, self.height])
        self.cmd('object.setProps', name=name)

    def texture(self, path, name='Paper texture'):
        """Cover the sheet with an embedded texture. Call it last, on its own layer."""
        self.cmd('file.place', path=str(path), link=False,
                 rect=[0, 0, self.width, self.height])
        self.cmd('object.setProps', name=name, blend='Soft Light', opacity=100)

    def save(self, stem, ppi=150):
        """Write <stem>.vectorcraft, the editable drawing, and <stem>.png, a preview."""
        stem = Path(stem).resolve()
        cli = os.environ.get('VECTORCRAFT_CLI') or DEFAULT_CLI
        if not Path(cli).exists():
            raise SystemExit(f'No vectorcraft-cli at {cli}. Set VECTORCRAFT_CLI.')
        steps = [*self.steps, {'command': 'select.none', 'params': {}},
                 {'command': 'document.save',
                  'params': {'path': f'{stem}.vectorcraft', 'compress': True}}]
        run = subprocess.run([cli, 'run', '--commands', '-', '--export', f'{stem}.png',
                              '--ppi', str(ppi)],
                             input=json.dumps(steps, ensure_ascii=False), text=True,
                             encoding='utf-8', capture_output=True)
        for line in run.stdout.splitlines():
            if '"warnings":[' in line and '"warnings":[]' not in line:
                print(line[:600])
        if run.returncode:
            raise SystemExit(run.stderr[-2000:])
