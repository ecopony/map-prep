"""The page of map 8: an oblique view of Arizona, seen toward 68 degrees (east-northeast).

The ground is EPSG:26912, turned so that VIEW points up the page and pressed to TILT of its
depth. Heights go straight up the page. Points are 1/72 inch, y down.
"""
import math

import numpy as np

CRS = 26912
WIDTH, HEIGHT = 17, 22                 # inches
VIEW, TILT = 68, 0.6
ORIGIN = (214202.0, 3798631.0)         # Lake Havasu, near the inlet of the aqueduct
ORIGIN_AT = (234.0, 1098.0)            # where it is on the page
METERS = 400.0                         # ground metres for one point, across the page
FOOT_UP = 62 / METERS                  # points for one foot of height
EXAGGERATION = 62 / 0.3048

# Written into relief.png, so that the sheet can refuse a relief made for another page.
STAMP = f'{VIEW} {TILT} {ORIGIN} {ORIGIN_AT} {METERS}'

_b = math.radians(VIEW)
_TURN = np.array([[math.cos(_b), -math.sin(_b)], [TILT * math.sin(_b), TILT * math.cos(_b)]])


def to_points(xy):
    """Ground coordinates (n, 2) to the page."""
    across, up = _TURN @ (np.asarray(xy, float) - ORIGIN).T / METERS
    return np.column_stack((ORIGIN_AT[0] + across, ORIGIN_AT[1] - up))


def to_ground(points):
    p = np.asarray(points, float)
    flat = np.array([p[:, 0] - ORIGIN_AT[0], ORIGIN_AT[1] - p[:, 1]]) * METERS
    return (np.linalg.inv(_TURN) @ flat).T + ORIGIN
