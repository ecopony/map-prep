"""Spot drawings for the sheets that have no plants: a dam and a river.

Decoration, not data, in the manner of plants.py: flat see-through shapes in the colors
of the paper, so overlaps get darker. Each drawing is a function of its place and size.
(x, y) is the middle of the base of the drawing; `size` is its width in points.
"""
import numpy as np
import shapely

from mapprep.vectorcraft import line_d, path_d
from plants import line
from sheets import H


def poly(points):
    return shapely.Polygon(points).buffer(0)


def box(x0, y0, x1, y1):
    return shapely.box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))


def dam(d, x, y, size):
    """An arch dam between two cliffs, seen from downstream and a little above.

    A tall wall that gets narrow to its foot. Curved lines along the face show that it
    bows away. Sand for rock and concrete, marsh green for water, see-through as the
    plants are.
    """
    s = size / 200
    p = lambda u, v: (x + u * s, y - v * s)          # u to the right, v up
    t = np.linspace(-1, 1, 25)
    arc = lambda half, base, rise, ks=t: [p(half * k, base + rise * (1 - k * k)) for k in ks]
    # The face, from its top (f = 0) to its foot (f = 1): half width, height, bow.
    at = lambda f: (48 - 33 * f ** 0.85, 96 - 76 * f, 17 - 11 * f)
    top = arc(50, 101, 17)
    face = poly(arc(*at(0)) + arc(*at(1))[::-1])
    road = poly(top + arc(*at(0))[::-1])
    fs = np.linspace(0, 1, 12)
    edge = lambda k: [p(at(f)[0] * k, at(f)[1] + at(f)[2] * (1 - k * k)) for f in fs]
    shade = face.intersection(poly([p(-70, 130)] + edge(-0.25) + [p(-70, 0)]))
    lifts = shapely.MultiLineString([arc(*at(f), ks=np.linspace(-0.93, 0.93, 21))
                                     for f in (0.16, 0.33, 0.5, 0.67, 0.84)])
    left = poly([p(-128, 0), p(-121, 30), p(-110, 36), p(-106, 66), p(-94, 72), p(-91, 104),
                 p(-78, 110), p(-75, 128), p(-60, 126), p(-56, 106), p(-50, 101)]
                + edge(-1) + [p(-19, 0)])
    right = poly([p(126, 0), p(120, 26), p(108, 34), p(104, 58), p(95, 66), p(92, 94),
                  p(80, 102), p(77, 121), p(62, 119), p(57, 105), p(50, 101)]
                 + edge(1) + [p(19, 0)])
    lake = poly([p(-50, 101), p(-56, 106), p(-60, 126), p(-52, 132), p(54, 132), p(62, 119),
                 p(57, 105), p(50, 101)] + top[::-1][1:-1])
    mesas = poly([p(-52, 132), p(-44, 140), p(-20, 140), p(-14, 135), p(10, 135), p(16, 143),
                  p(40, 143), p(46, 136), p(54, 132)])
    spots = [(u, 101 + 17 * (1 - (u / 50) ** 2) + 2.5) for u in (-31, -17, 17, 31)]
    towers = shapely.union_all([box(*p(u - 2.6, v), *p(u + 2.6, v + 13)) for u, v in spots])
    river = poly([p(-19, 0)] + arc(*at(1)) + [p(19, 0)])
    ledges = shapely.MultiLineString(
        [[p(-110, 36), p(-64, 30)], [p(-94, 72), p(-58, 66)], [p(-78, 110), p(-60, 104)],
         [p(108, 34), p(60, 28)], [p(95, 66), p(52, 60)], [p(80, 102), p(60, 97)]])

    # Quiet: pale fills, few thin lines. The dam must not pull the eye from the rings.
    d.multiply(d.shape(path_d(mesas, 0), 'Dam far shore', 'Desert'), 35)
    d.multiply(d.shape(path_d(lake, 0), 'Dam lake', 'Marsh'), 48)
    d.multiply(d.shape(path_d(towers, 0), 'Dam intake towers', 'Desert dark'), 50)
    for name, wall in (('left', left), ('right', right)):
        d.multiply(d.shape(path_d(wall, 0), f'Dam cliff, {name}', 'Desert'), 58)
    line(d, ledges, 'Dam cliff ledges', 'Desert dark', 0.8 * s + 0.3, 45)
    d.multiply(d.shape(path_d(face, 0), 'Dam face', 'Desert'), 22)
    d.multiply(d.shape(path_d(shade, 0), 'Dam face shade', 'Desert'), 30)
    line(d, lifts, 'Dam face lines', 'Desert dark', 0.7 * s + 0.3, 40)
    d.multiply(d.shape(path_d(road, 0), 'Dam crest', 'Desert dark'), 55)
    d.multiply(d.shape(path_d(river, 0), 'Dam river', 'Marsh'), 48)


FAR = 122          # the horizon of the river drawing, in units above its base


def river(d, x, y, size):
    """A river that bends away to the horizon: wide and slow near, thin and tight far."""
    s = size / 200
    p = lambda u, v: (x + u * s, y - v * s)
    t = np.linspace(0, 1, 160)
    v = FAR * (1 - (1 - t) ** 1.7)                             # far bends crowd together
    u = (62 * (1 - t) ** 1.15 + 3) * np.sin(2 * np.pi * (0.85 * t + 1.5 * t * t) + 2.5)
    wide = 30 * (1 - t) ** 2.0 + 0.8
    water = poly([p(a - w, b) for a, b, w in zip(u, v, wide)] +
                 [p(a + w, b) for a, b, w in zip(u, v, wide)][::-1])
    near = shapely.LineString([p(a - w, b) for a, b, w in zip(u, v, wide)])
    far = shapely.LineString([p(a + w, b) for a, b, w in zip(u, v, wide)])
    hills = shapely.union_all([
        poly([p(a + c * np.cos(q), FAR + h * np.sin(q)) for q in np.linspace(0, np.pi, 24)])
        for a, c, h in ((-58, 36, 13), (-6, 30, 8), (44, 40, 16))])
    ground = shapely.MultiLineString(
        [[p(a, b), p(a + w, b)] for a, b, w in ((-96, 8, 40), (44, 4, 50), (-30, 30, 26),
                                                (60, 34, 34), (-88, 46, 30), (-12, 58, 22),
                                                (50, 66, 26), (-70, 80, 22), (20, 92, 18),
                                                (-40, 104, 16), (34, 110, 14))])
    ground = ground.difference(water.buffer(5 * s))

    d.multiply(d.shape(path_d(hills, 0), 'River hills', 'Desert'), 58)
    line(d, shapely.LineString([p(-96, FAR), p(86, FAR)]), 'River horizon', 'Desert dark',
         1.0 * s + 0.3, 60)
    line(d, ground, 'River plain', 'Desert dark', 1.1 * s + 0.3, 60)
    d.multiply(d.shape(path_d(water, 0), 'River water', 'Marsh'), 62)
    line(d, near, 'River bank, left', 'Marsh dark', 1.3 * s + 0.4, 70)
    line(d, far, 'River bank, right', 'Marsh dark', 1.3 * s + 0.4, 70)


# Sheet "ornament" value: what to draw, as (function, x, y, size).
# They stand on the bottom edge of the sheet, where the plants of the Act I sheets are.
ORNAMENTS = {'dam': (dam, 655, H + 2, 250), 'river': (river, 668, H + 2, 292)}


def draw(d, name):
    function, x, y, size = ORNAMENTS[name]
    d.layer('Illustrations')
    function(d, x, y, size)


def footprint(name):
    """The box a drawing covers on the sheet, so that map lines can stay out of it."""
    _, x, y, size = ORNAMENTS[name]
    return shapely.box(x - 0.53 * size, y - 0.75 * size, x + 0.53 * size, y)
