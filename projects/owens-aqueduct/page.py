"""The page of map 9: an oblique view of California, seen toward 314 degrees (northwest).

The ground is EPSG:26911, turned so that VIEW points up the page and pressed to TILT of its
depth. Heights go straight up the page. Points are 1/72 inch, y down. The lake has the same
view at a larger scale, so make a second Page for it.
"""
import math

import numpy as np

CRS = 26911
WIDTH, HEIGHT = 17, 22                 # inches
W, H = WIDTH * 72, HEIGHT * 72
VIEW, TILT = 314, 0.42


class Page:
    def __init__(self, origin, at, meters):
        """origin: ground coordinates. at: where it is on the page. meters: for one point."""
        self.origin, self.at, self.meters = origin, at, meters
        b = math.radians(VIEW)
        self.turn = np.array([[math.cos(b), -math.sin(b)],
                              [TILT * math.sin(b), TILT * math.cos(b)]])
        self.stamp = f'{VIEW} {TILT} {origin} {at} {meters}'

    def to_points(self, xy):
        # By element: a matrix product can give the same point two values, and a ring stays open.
        e, n = (np.asarray(xy, float) - self.origin).T / self.meters
        t = self.turn
        return np.column_stack((self.at[0] + (e * t[0, 0] + n * t[0, 1]),
                                self.at[1] - (e * t[1, 0] + n * t[1, 1])))

    def to_ground(self, points):
        p = np.asarray(points, float)
        flat = np.array([p[:, 0] - self.at[0], self.at[1] - p[:, 1]]) * self.meters
        return (np.linalg.inv(self.turn) @ flat).T + self.origin


MAIN = Page((364200.0, 3797000.0), (150.0, 942.0), 243.0)     # the end of the aqueduct, Sylmar
FOOT_UP = 0.142                        # points for one foot of height
EXAGGERATION = FOOT_UP * MAIN.meters / 0.3048
LAKE = Page((414400.0, 4031500.0), (792.0, 1212.0), 52.0)     # the middle of the block
BLOCK = (404000, 4017500, 424800, 4045500)                    # EPSG:26911
