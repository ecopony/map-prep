"""Spot drawings for the illustrated sheets: dry country at the left, wet at the right.

Decoration, not data. They stay behind the map and clear of its text, and every part is
see-through, so overlaps get darker. Each plant is a function of its place and its size.
"""
import numpy as np
import shapely
import shapely.ops
from shapely.affinity import rotate, scale

from mapprep.vectorcraft import line_d, path_d
from sheets import H


def curve(points, n=24):
    """Quadratic curve through three control points."""
    p = np.array(points, float)
    t = np.linspace(0, 1, n)[:, None]
    return shapely.LineString((1 - t) ** 2 * p[0] + 2 * t * (1 - t) * p[1] + t ** 2 * p[2])


def agave(x, y, size):
    """Return (leaf, midrib) pairs of one rosette, back leaves first."""
    out = []
    # angle from the right, length, how far the leaf bows outward
    for deg, long, bow in ((97, 1.0, 0.04), (72, 0.97, -0.10), (121, 0.95, 0.12),
                           (50, 0.96, -0.17), (143, 0.98, 0.18), (85, 0.78, -0.05),
                           (29, 0.92, -0.20), (161, 0.88, 0.21),
                           (110, 0.70, 0.10), (13, 0.74, -0.16),
                           (172, 0.78, 0.15)):
        u = np.array([np.cos(np.radians(deg)), -np.sin(np.radians(deg))])
        side = np.array([-u[1], u[0]])
        root, n = np.array([x, y], float), size * long
        mid = curve([root, root + u * n * 0.55 - side * n * bow, root + u * n], 40)
        xy, t = np.array(mid.coords), np.linspace(0, 1, 40)
        run = np.gradient(xy, axis=0)
        across = np.c_[-run[:, 1], run[:, 0]] / np.hypot(*run.T)[:, None]
        wide = (size * 0.185 * (t + 0.16) ** 0.6 * (1 - t) ** 0.72)[:, None]
        leaf = shapely.Polygon(np.vstack([xy + across * wide, (xy - across * wide)[::-1]]))
        out.append((leaf.buffer(0), shapely.ops.substring(mid, 0.12, 0.86, normalized=True)))
    return out


def prickly_pear(x, y, size):
    """Return pads, fruit and spine dots of one plant that grows from (x, y)."""
    pads, fruit, dots = [], [], []
    # parent pad, direction from upright, place on the parent's rim, length
    plan = ((None, 4, 0, 1.0), (0, -38, -34, 0.92), (0, 33, 30, 0.95), (1, -62, -48, 0.72),
            (1, 2, 8, 0.80), (2, 12, -14, 0.82), (2, 66, 52, 0.74), (4, -24, -22, 0.60),
            (5, 36, 28, 0.62), (5, -20, -26, 0.56))
    made = []
    for parent, lean, rim, long in plan:
        n = size * long
        if parent is None:
            root = np.array([x, y], float)
        else:
            at, turn, m = made[parent]
            q = np.radians(rim)
            local = np.array([0.36 * m * np.sin(q), -m * 0.52 - 0.45 * m * np.cos(q)])
            c, d = np.cos(np.radians(turn)), np.sin(np.radians(turn))
            root = at + np.array([c * local[0] - d * local[1], d * local[0] + c * local[1]])
        made.append((root, lean, n))
        # An egg, narrow at the joint, with its base a little inside the parent.
        a = np.linspace(0, 2 * np.pi, 60, endpoint=False)
        h = (1 - np.cos(a)) / 2
        egg = np.c_[0.40 * n * np.sin(a) * (0.62 + 0.42 * h), 0.06 * n - n * h]
        pads.append(rotate(shapely.Polygon(egg + root), lean, origin=tuple(root)))
        for u, v in ((-0.16, 0.42), (0.13, 0.38), (0, 0.58), (-0.2, 0.68), (0.2, 0.64),
                     (0, 0.82)):
            spot = shapely.Point(root + np.array([u * n, -v * n]))
            dots.append(rotate(spot, lean, origin=tuple(root)).buffer(size * 0.016))
    for pad, rims in ((3, (-25, 15)), (6, (-20, 18)), (7, (-20, 20)), (8, (0,)), (9, (-12,))):
        root, lean, n = made[pad]
        for q in rims:
            tip = scale(shapely.Point(root + np.array(
                [0.34 * n * np.sin(np.radians(q)), -n * 0.99])).buffer(1), size * 0.05,
                size * 0.085)
            fruit.append(rotate(rotate(tip, q), lean, origin=tuple(root)))
    return pads, fruit, dots


def cattails(x, y, k):
    """Return blades, stalks and heads of one clump, k times life size, from (x, y)."""
    blades, stalks, heads = [], [], []
    for dx, lean, h in ((-52, -44, 150), (-34, -40, 215), (-10, -16, 255), (8, 22, 200),
                        (20, 40, 240), (34, 34, 165), (-22, 30, 180), (-44, 14, 120)):
        mid = curve([(x + dx, y), (x + dx, y - h * 0.6), (x + dx + lean, y - h)], 40)
        xy = np.array(mid.coords)
        wide = 6.5 * np.sin(np.linspace(0.9, np.pi, 40)) + 0.2
        blades.append(shapely.Polygon(np.vstack(
            [xy - np.c_[wide, 0 * wide], (xy + np.c_[wide, 0 * wide])[::-1]])).buffer(0))
    for dx, lean, h in ((-36, -22, 236), (-4, 6, 284), (24, 20, 252)):
        mid = curve([(x + dx, y), (x + dx, y - h * 0.5), (x + dx + lean, y - h)], 40)
        stalks.append(mid)
        n = mid.length
        heads.append(shapely.ops.substring(mid, n - 66, n - 20).buffer(7.2))
    return [[scale(g, k, k, origin=(x, y)) for g in part]
            for part in (blades, stalks, heads)]


def blade(points, wide, n=40, start=0.9):
    """A tapered leaf along a quadratic curve; returns the leaf and its midrib."""
    mid = curve(points, n)
    xy = np.array(mid.coords)
    run = np.gradient(xy, axis=0)
    across = np.c_[-run[:, 1], run[:, 0]] / np.hypot(*run.T)[:, None]
    half = (wide * np.sin(np.linspace(start, np.pi, n)) + 0.15)[:, None]
    leaf = shapely.Polygon(np.vstack([xy + across * half, (xy - across * half)[::-1]]))
    return leaf.buffer(0), mid


def yucca(x, y, size):
    """Return blades, the flower stalk and its bells."""
    blades = []
    for deg, long in ((90, 0.9), (76, 1.0), (104, 0.98), (62, 0.96), (119, 1.0), (48, 0.98),
                      (133, 0.95), (35, 0.93), (147, 0.97), (22, 0.86), (159, 0.9), (10, 0.8),
                      (171, 0.82), (83, 0.7), (97, 0.72), (55, 0.72), (126, 0.7)):
        q = np.radians(deg)
        tip = (x + size * long * np.cos(q), y - size * long * np.sin(q))
        blades.append(blade([(x, y), ((x + tip[0]) / 2, (y + tip[1]) / 2 - size * 0.04), tip],
                            size * 0.042, start=1.1)[0])
    stalk = curve([(x, y), (x - size * 0.04, y - size), (x + size * 0.07, y - size * 1.95)])
    bells = []
    for i, t in enumerate(np.linspace(0.60, 0.985, 19)):
        at = stalk.interpolate(t, normalized=True)
        side = (-1, 1, 0)[i % 3]
        reach = size * 0.13 * (1.15 - t) / 0.55 * side
        bell = scale(shapely.Point(at.x + reach, at.y + size * 0.03).buffer(1),
                     size * 0.042 * (1.5 - t), size * 0.062 * (1.5 - t))
        bells.append(rotate(bell, -24 * side))
    return blades, stalk, bells


def fern(x, y, lean, height):
    """Return the leaflets and the stem of one frond that bends over at the tip."""
    stem = curve([(x, y), (x + lean * 0.15, y - height * 0.85), (x + lean, y - height)], 60)
    leaflets = []
    for t in np.linspace(0.15, 0.975, 17):
        at, on = (np.array(stem.interpolate(v, normalized=True).coords[0])
                  for v in (t, min(t + 0.01, 1)))
        u = (on - at) / np.hypot(*(on - at))
        n = height * 0.25 * np.sin(np.pi * min(1, (1.04 - t) * 0.95)) ** 0.8 + 2
        for side in (-1, 1):
            out = np.array([-u[1], u[0]]) * side
            tip = at + out * n * 0.93 + u * n * 0.36
            leaflets.append(blade([at, at + out * n * 0.5 + u * n * 0.05, tip],
                                  height * 0.023, 16, 0.7)[0])
    return shapely.union_all(leaflets), stem


def ocotillo(x, y, height):
    """Return the canes and the flower tips of one plant."""
    canes, tips = [], []
    for lean, long in ((-0.52, 0.80), (-0.36, 0.93), (-0.20, 0.88), (-0.07, 1.0), (0.08, 0.90),
                       (0.22, 0.98), (0.37, 0.86), (0.53, 0.76)):
        top = np.array([x + height * lean, y - height * long])
        cane, mid = blade([(x + lean * 10, y), (x + height * lean * 0.28,
                           y - height * long * 0.55), tuple(top)], height * 0.016, 50, 1.3)
        # Short leaves all along the cane.
        for i, t in enumerate(np.linspace(0.2, 0.92, 17)):
            at = mid.interpolate(t, normalized=True)
            leaf = scale(shapely.Point(at.x + (-1) ** i * height * 0.014, at.y).buffer(1),
                         height * 0.011, height * 0.0065)
            cane = cane.union(rotate(leaf, -35 * (-1) ** i))
        canes.append(cane)
        end = mid.interpolate(0.94, normalized=True)
        angle = np.degrees(np.arctan2(top[0] - end.x, end.y - top[1]))
        flame = scale(shapely.Point(*top).buffer(1), height * 0.017, height * 0.05)
        tips.append(rotate(flame, angle))
    return canes, tips


def corn(x, y, height, flip=1):
    """Return the leaves, stalk, ears and tassel of one plant."""
    stalk = curve([(x, y), (x + flip * 3, y - height / 2), (x, y - height)])
    leaves = []
    for at, side, reach, rise, drop in ((0.16, -1, 0.34, 0.20, 0.02), (0.27, 1, 0.38, 0.22, 0.03),
                                        (0.39, -1, 0.40, 0.22, 0.05), (0.51, 1, 0.38, 0.21, 0.06),
                                        (0.63, -1, 0.33, 0.20, 0.08), (0.74, 1, 0.28, 0.18, 0.09),
                                        (0.84, -1, 0.20, 0.15, 0.10)):
        p, d = stalk.interpolate(at, normalized=True), side * flip
        leaves.append(blade([(p.x, p.y), (p.x + d * height * reach * 0.5,
                             p.y - height * rise * 1.5),
                             (p.x + d * height * reach, p.y - height * drop)],
                            height * 0.025, start=0.7))
    ears = []
    for at, side in ((0.45, 1), (0.57, -1)):
        p, d = stalk.interpolate(at, normalized=True), side * flip
        ear = scale(shapely.Point(p.x + d * height * 0.036, p.y - height * 0.05).buffer(1),
                    height * 0.026, height * 0.072)
        ears.append(rotate(ear, d * 17))
    top = (x, y - height + 2)
    tassel = [curve([top, (x + v * height * 0.02, top[1] - height * 0.09),
                     (x + v * height * 0.065, top[1] - height * (0.15 - 0.02 * abs(v)))], 12)
              for v in (-2, -1, 0, 1, 2)]
    return leaves, stalk, ears, shapely.MultiLineString(tassel)


def line(d, geom, name, color, weight, opacity):
    d.multiply(d.stroke(line_d(shapely.MultiLineString(
        [geom] if geom.geom_type == "LineString" else geom)), name, color, weight), opacity)


def draw_prickly_pear(d, x, y, size):
    pads, fruit, dots = prickly_pear(x, y, size)
    for i, g in enumerate(pads, 1):
        d.multiply(d.shape(path_d(g, 1), f"Prickly pear pad {i}", "Desert"), 62)
    d.multiply(d.shape("".join(path_d(g, 0) for g in fruit), "Prickly pear fruit", "Blush"), 80)
    d.multiply(d.shape("".join(path_d(g, 0) for g in dots), "Prickly pear spines",
                "Desert dark"), 75)


def wetland(d):
    draw_prickly_pear(d, 660, H + 18, 70)
    for n, (x, y, size) in enumerate(((562, H + 16, 172), (730, H + 12, 88)), 1):
        for i, (leaf, rib) in enumerate(agave(x, y, size), 1):
            d.multiply(d.shape(path_d(leaf, 1), f"Agave {n} leaf {i}", "Desert"), 50)
            d.multiply(d.stroke(line_d(shapely.MultiLineString([rib])), f"Agave {n} rib {i}",
                         "Desert dark", size / 170), 60)
    blades, stalks, heads = cattails(1500, H + 8, 1.72)
    for i, g in enumerate(blades, 1):
        d.multiply(d.shape(path_d(g, 1), f"Cattail leaf {i}", "Marsh"), 48)
    for i, (stalk, head) in enumerate(zip(stalks, heads), 1):
        d.multiply(d.stroke(line_d(shapely.MultiLineString([stalk])), f"Cattail stalk {i}",
                     "Marsh dark", 3.4), 60)
        d.multiply(d.shape(path_d(head, 1), f"Cattail head {i}", "Marsh dark"), 70)


def rain(d):
    for n, (x, y, size) in enumerate(((612, H + 10, 138), (718, H + 12, 88)), 1):
        blades, stalk, bells = yucca(x, y, size)
        line(d, stalk, f"Yucca {n} stalk", "Desert dark", size / 34, 70)
        for i, g in enumerate(blades, 1):
            d.multiply(d.shape(path_d(g, 1), f"Yucca {n} blade {i}", "Desert"), 58)
        for i, g in enumerate(bells, 1):
            d.multiply(d.shape(path_d(g, 0), f"Yucca {n} flower {i}", "Desert"), 80)
    for i, (x, lean, height) in enumerate(((1522, -84, 235), (1534, 4, 345),
                                           (1556, 74, 250)), 1):
        leaflets, stem = fern(x, H + 10, lean, height)
        d.multiply(d.shape(path_d(leaflets, 1), f"Fern {i}", "Marsh"), 62)
        line(d, stem, f"Fern {i} stem", "Marsh dark", 2.4, 70)


def farm(d):
    for n, (x, height) in enumerate(((642, 212),), 1):
        canes, tips = ocotillo(x, H + 8, height)
        for i, g in enumerate(canes, 1):
            d.multiply(d.shape(path_d(g, 0), f"Ocotillo {n} cane {i}", "Desert dark"), 62)
        d.multiply(d.shape("".join(path_d(g, 0) for g in tips), f"Ocotillo {n} flowers", "Blush"), 90)
    draw_prickly_pear(d, 726, H + 14, 44)
    for n, (x, height, flip) in enumerate(((1462, 235, 1), (1522, 320, -1), (1574, 262, 1)), 1):
        leaves, stalk, ears, tassel = corn(x, H + 8, height, flip)
        line(d, stalk, f"Corn {n} stalk", "Marsh dark", height / 44, 60)
        for i, (leaf, rib) in enumerate(leaves, 1):
            d.multiply(d.shape(path_d(leaf, 1), f"Corn {n} leaf {i}", "Marsh"), 62)
            line(d, rib, f"Corn {n} rib {i}", "Marsh dark", 1, 60)
        for i, g in enumerate(ears, 1):
            d.multiply(d.shape(path_d(g, 1), f"Corn {n} ear {i}", "Desert dark"), 80)
        line(d, tassel, f"Corn {n} tassel", "Desert dark", 2.6, 90)


PLANTS = {"water-balance": wetland, "rainfall": rain, "cadillac": farm, "rivers": wetland}
