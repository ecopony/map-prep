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
    """An arch dam in a canyon, seen from downstream, with its reservoir behind it."""
    s = size / 200
    p = lambda u, v: (x + u * s, y - v * s)          # u to the right, v up
    t = np.linspace(-1, 1, 25)
    crest = [p(62 * k, 88 - 8 * (1 - k * k)) for k in t]       # bows away from the viewer
    foot = [p(30 * k, 14 - 2 * (1 - k * k)) for k in t]
    face = poly(crest + foot[::-1])
    lake = poly([p(-62, 88), p(-70, 104), p(-60, 113), p(60, 113), p(70, 104), p(62, 88)]
                + crest[::-1][1:-1])
    far = poly([p(-62, 113), p(-40, 121), p(-18, 116), p(6, 124), p(34, 117), p(62, 113)])
    left = poly([p(-100, 0), p(-100, 116), p(-88, 126), p(-76, 118), p(-70, 104), p(-62, 88),
                 p(-30, 14), p(-16, 0)])
    right = poly([p(100, 0), p(100, 110), p(90, 122), p(78, 116), p(70, 104), p(62, 88),
                  p(30, 14), p(16, 0)])
    river = poly([p(-16, 0), p(-12, 14), p(12, 14), p(16, 0)])
    house = shapely.union_all([box(*p(-27, 14), *p(-11, 24)), box(*p(11, 14), *p(27, 24))])
    towers = shapely.union_all([box(*p(u - 3, 84), *p(u + 3, 102)) for u in (-30, -13, 13, 30)])
    caps = shapely.union_all([box(*p(u - 4.5, 102), *p(u + 4.5, 105)) for u in (-30, -13, 13, 30)])
    ribs = shapely.MultiLineString(
        [[p(62 * k, 88 - 8 * (1 - k * k) - 3), p(30 * k, 14 - 2 * (1 - k * k) + 11)]
         for k in np.linspace(-0.82, 0.82, 9)])
    strata = shapely.MultiLineString(
        [[p(-100, v), p(-36 - (v - 14) * 0.43 - 6, v - 3)] for v in (22, 44, 66, 90, 108)] +
        [[p(100, v), p(36 + (v - 14) * 0.43 + 6, v - 2)] for v in (30, 52, 76, 98)])
    ripples = shapely.MultiLineString([[p(-46, 107), p(-20, 107)], [p(8, 109), p(40, 109)],
                                       [p(-16, 101), p(14, 101)]])

    # Two sand tones and one water tone, as the plants have.
    d.multiply(d.shape(path_d(far, 0), 'Dam far shore', 'Desert'), 90)
    d.shape(path_d(lake, 0), 'Dam reservoir', 'Marsh')
    line(d, ripples, 'Dam reservoir ripples', 'Marsh dark', 1.1 * s + 0.4, 95)
    for name, wall in (('left', left), ('right', right)):
        d.multiply(d.shape(path_d(wall, 0), f'Dam canyon wall, {name}', 'Desert dark'), 90)
    line(d, strata, 'Dam canyon strata', 'Desert dark', 1.2 * s + 0.4, 90)
    d.shape(path_d(face, 0), 'Dam face', 'Line')
    d.multiply(d.shape(path_d(face, 0), 'Dam face tone', 'Desert'), 80)
    d.multiply(d.shape(path_d(face.intersection(box(*p(-70, 0), *p(-8, 100))), 0),
                       'Dam face shade', 'Desert'), 70)
    line(d, ribs, 'Dam face joints', 'Desert dark', 0.9 * s + 0.3, 85)
    d.shape(path_d(shapely.union_all([towers, caps]), 0), 'Dam intake towers', 'Desert dark')
    line(d, shapely.LineString(crest), 'Dam crest', 'Desert dark', 2.0 * s + 0.4, 100)
    d.shape(path_d(house, 0), 'Dam powerhouse', 'Desert dark')
    d.shape(path_d(river, 0), 'Dam tailwater', 'Marsh')


def river(d, x, y, size):
    """A river that bends away to the horizon: wide and slow near, thin and tight far."""
    s = size / 200
    p = lambda u, v: (x + u * s, y - v * s)
    t = np.linspace(0, 1, 160)
    v = 96 * (1 - (1 - t) ** 1.7)                             # far bends crowd together
    u = (62 * (1 - t) ** 1.15 + 3) * np.sin(2 * np.pi * (0.85 * t + 1.5 * t * t) + 2.5)
    wide = 30 * (1 - t) ** 2.0 + 0.8
    water = poly([p(a - w, b) for a, b, w in zip(u, v, wide)] +
                 [p(a + w, b) for a, b, w in zip(u, v, wide)][::-1])
    near = shapely.LineString([p(a - w, b) for a, b, w in zip(u, v, wide)])
    far = shapely.LineString([p(a + w, b) for a, b, w in zip(u, v, wide)])
    hills = shapely.union_all([
        poly([p(a + c * np.cos(q), 96 + h * np.sin(q)) for q in np.linspace(0, np.pi, 24)])
        for a, c, h in ((-58, 36, 13), (-6, 30, 8), (44, 40, 16))])
    ground = shapely.MultiLineString(
        [[p(a, b), p(a + w, b)] for a, b, w in ((-96, 8, 40), (44, 4, 50), (-30, 30, 26),
                                                (60, 34, 34), (-88, 46, 30), (-12, 58, 22),
                                                (50, 66, 26), (-70, 76, 22), (20, 84, 18))])
    ground = ground.difference(water.buffer(5 * s))

    d.multiply(d.shape(path_d(hills, 0), 'River hills', 'Desert'), 95)
    line(d, shapely.LineString([p(-96, 96), p(86, 96)]), 'River horizon', 'Desert dark',
         1.0 * s + 0.3, 80)
    line(d, ground, 'River plain', 'Desert dark', 1.1 * s + 0.3, 70)
    d.shape(path_d(water, 0), 'River water', 'Marsh')
    d.multiply(d.shape(path_d(water, 0), 'River water, deep', 'Marsh dark'), 45)
    line(d, near, 'River bank, left', 'Marsh dark', 1.3 * s + 0.4, 95)
    line(d, far, 'River bank, right', 'Marsh dark', 1.3 * s + 0.4, 95)


# Sheet "ornament" value: what to draw, as (function, x, y, size).
# They stand on the bottom edge of the sheet, where the plants of the Act I sheets are.
ORNAMENTS = {'dam': (dam, 640, H + 2, 200), 'river': (river, 640, H + 2, 210)}


def draw(d, name):
    function, x, y, size = ORNAMENTS[name]
    d.layer('Illustrations')
    function(d, x, y, size)
