"""The page of the Colorado sheet (map 6). The band, the RustGIS layout and the VectorCraft
finish must all use these numbers, or the band leaves the river."""
from shapely import box

CRS = 26912               # NAD83 / UTM zone 12N: upright on the basin, its center is 111 W
WIDTH, HEIGHT = 17, 22    # inches
SCALE = 2_900_000         # 1 : SCALE
CENTER = (470_000, 4_140_000)

METERS_PER_INCH = SCALE * 0.0254
BOUNDS = (CENTER[0] - WIDTH / 2 * METERS_PER_INCH, CENTER[1] - HEIGHT / 2 * METERS_PER_INCH,
          CENTER[0] + WIDTH / 2 * METERS_PER_INCH, CENTER[1] + HEIGHT / 2 * METERS_PER_INCH)
PAGE = box(*BOUNDS)


def to_points(xy):
    """Map metres to page points, from the top left corner."""
    k = 72 / METERS_PER_INCH
    return (xy[0] - BOUNDS[0]) * k, (BOUNDS[3] - xy[1]) * k
