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
    """An arch dam in a canyon, seen from downstream and a little above, with its lake.

    Sand for rock and concrete, marsh green for water, see-through as the plants are.
    """
    s = size / 200
    p = lambda u, v: (x + u * s, y - v * s)          # u to the right, v up
    t = np.linspace(-1, 1, 25)
    arc = lambda half, base, rise: [p(half * k, base + rise * (1 - k * k)) for k in t]
    top, under = arc(64, 86, 13), arc(62, 80, 13)    # the middle is farther away, so higher
    foot = arc(25, 15, 4)
    road = poly(top + under[::-1])
    face = poly(under + foot[::-1])
    shade = face.intersection(box(*p(-70, 0), *p(-4, 100)))
    lake = poly([p(-64, 86), p(-78, 104), p(-68, 124), p(68, 124), p(80, 104), p(64, 86)]
                + top[::-1][1:-1])
    shore = poly([p(-68, 124), p(-44, 134), p(-20, 128), p(8, 137), p(40, 129), p(68, 124)])
    left = poly([p(-104, 0), p(-104, 120), p(-90, 132), p(-78, 104), p(-64, 86), p(-25, 15),
                 p(-20, 0)])
    right = poly([p(104, 0), p(104, 112), p(92, 126), p(80, 104), p(64, 86), p(25, 15),
                  p(20, 0)])
    river = poly([p(-20, 0), p(-9, 16), p(9, 16), p(20, 0)])
    house = shapely.union_all([poly([p(-27, 16), p(-27, 27), p(-10, 27), p(-10, 16)]),
                               poly([p(27, 16), p(27, 27), p(10, 27), p(10, 16)])])
    spots = [(u, 86 + 13 * (1 - (u / 64) ** 2) + 3) for u in (-40, -21, 21, 40)]
    towers = shapely.union_all([box(*p(u - 3.2, v), *p(u + 3.2, v + 17)) for u, v in spots] +
                               [box(*p(u - 4.6, v + 17), *p(u + 4.6, v + 20)) for u, v in spots])
    ribs = shapely.MultiLineString(
        [[p(62 * k, 80 + 13 * (1 - k * k) - 3), p(25 * k, 15 + 4 * (1 - k * k) + 13)]
         for k in np.linspace(-0.84, 0.84, 11)])
    strata = shapely.MultiLineString(
        [[p(-104, v), p(-31 - (v - 15) * 0.55, v - 3)] for v in (24, 46, 68, 92, 112)] +
        [[p(104, v), p(31 + (v - 15) * 0.55, v - 2)] for v in (32, 54, 78, 100)])
    ripples = shapely.MultiLineString([[p(-58, 116), p(-30, 116)], [p(14, 118), p(50, 118)],
                                       [p(-10, 110), p(8, 110)]])

    d.multiply(d.shape(path_d(shore, 0), 'Dam far shore', 'Desert'), 50)
    d.multiply(d.shape(path_d(lake, 0), 'Dam lake', 'Marsh'), 62)
    line(d, ripples, 'Dam lake ripples', 'Marsh dark', 1.1 * s + 0.4, 70)
    d.multiply(d.shape(path_d(towers, 0), 'Dam intake towers', 'Desert dark'), 75)
    for name, wall in (('left', left), ('right', right)):
        d.multiply(d.shape(path_d(wall, 0), f'Dam canyon wall, {name}', 'Desert dark'), 62)
    line(d, strata, 'Dam canyon strata', 'Desert dark', 1.2 * s + 0.4, 60)
    d.multiply(d.shape(path_d(face, 0), 'Dam face', 'Desert'), 62)
    d.multiply(d.shape(path_d(shade, 0), 'Dam face shade', 'Desert'), 50)
    line(d, ribs, 'Dam face joints', 'Desert dark', 0.9 * s + 0.3, 60)
    d.multiply(d.shape(path_d(road, 0), 'Dam crest', 'Desert dark'), 80)
    d.multiply(d.shape(path_d(house, 0), 'Dam power houses', 'Desert dark'), 75)
    d.multiply(d.shape(path_d(river, 0), 'Dam river', 'Marsh'), 62)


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
ORNAMENTS = {'dam': (dam, 662, H + 2, 264), 'river': (river, 668, H + 2, 292)}


def draw(d, name):
    function, x, y, size = ORNAMENTS[name]
    d.layer('Illustrations')
    function(d, x, y, size)


def footprint(name):
    """The box a drawing covers on the sheet, so that map lines can stay out of it."""
    _, x, y, size = ORNAMENTS[name]
    return shapely.box(x - 0.53 * size, y - 0.75 * size, x + 0.53 * size, y)
