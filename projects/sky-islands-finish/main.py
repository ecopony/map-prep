"""Finish The Sky Islands in VectorCraft, as an illustrated sea chart.

    uv run main.py [--style chart | quiet | relief | engraved] [--out DIR]

Reads the layers that projects/sky-islands makes (SKY_ISLANDS_DIR, default
~/geospatial-resources/sky-islands/output). Writes output/the-sky-islands-chart.png and
.vectorcraft, and overwrites them, so save hand edits under another name.

Recipe and rationale: shared/styles/sea-chart.md.
"""
import argparse
import os
import tempfile
from pathlib import Path

import contourpy
import dotenv
import geopandas as gpd
import numpy as np
import rasterio
import shapely
from PIL import Image
from pyproj import Transformer
from scipy import ndimage
from shapely.affinity import translate

import relief as relief_model
from mapprep import vectorcraft
from mapprep.vectorcraft import Drawing, dot_d, line_d, paper_texture, polygons

dotenv.load_dotenv(dotenv.find_dotenv())
DATA = Path(os.environ.get('SKY_ISLANDS_DIR')
            or Path.home() / 'geospatial-resources/sky-islands/output')

W, H = 2448, 1584  # 34 x 22 in, twice the finished 17 x 11 in sheet
SCALE = 2_944_000
CENTER = (-109.981, 31.043)  # lon, lat at the middle of the page
BEARING = 56.1  # degrees: north points up and to the left
K = 2 * 72 / 0.0254 / SCALE  # points for one metre on the ground
SEA_LEVEL = 1600
# The projection of projects/sky-islands. Its rasters use it; its geopackage is in
# longitude and latitude.
MAP_CRS = '+proj=aea +lat_1=28.3 +lat_2=33.7 +lat_0=31 +lon_0=-110 +datum=WGS84'

# Sea floor, deep to shoal: the sheet over each level lies on the one before.
SEA_LEVELS = (350, 700, 1000, 1300)
SEA = ('#A5C8DA', '#B3D1DF', '#C1DAE4', '#CFE2E9', '#DCEAED')
# Islands by height. The first is the shore at 1,600 m.
ISLAND_LEVELS = (2000, 2400, 2800)
ISLAND = ('#BBC8A0', '#A0B584', '#829D69', '#617F51')
MAINLAND_LEVELS = (2100, 2600)
MAINLAND = ('#EAE6D7', '#E0DCCB', '#D4D0BC')

COLORS = {
    'Ocean': '#9CBFD4', 'Ocean line': '#5C87A8', 'Depth': '#2C4656',
    'Waterline': '#6F9AB8', 'Rhumb': '#FFFFFF', 'Shadow': '#22384A',
    'Island ink': '#3F4D35', 'Coast ink': '#8496A0', 'Oak': '#7A9560', 'Pine': '#24402B',
    'Ink': '#2B4868', 'Text': '#1B3654', 'Title': '#2F5B88', 'Soft shadow': '#9DB9CB', 'Paper': '#F6F3E8',
    'Land name': '#8B8876', 'Land name on relief': '#4E4A3A', 'State': '#7F9AB5', 'Sea name': '#3F6A92',
    'Locator': '#6C95B4',
    **{f'Sea {i}': c for i, c in enumerate(SEA)},
    **{f'Island {i}': c for i, c in enumerate(ISLAND)},
    **{f'Mainland {i}': c for i, c in enumerate(MAINLAND)},
}

CAPTION = ('Some fifty forested mountain ranges rise from the deserts of Arizona, New Mexico\n'
           'and northern Mexico. Ecologists call them sky islands: for the plants and animals\n'
           'that live on them, the nearest neighbor is the next range over, and the desert\n'
           'between is as much a barrier as open sea. This map draws the metaphor literally.\n'
           'Sea level is 1,600 meters, where oak woodland begins. Everything below it is\n'
           'water, and high ground that never grew the woodland stays bare.')
CREDIT = ('Elevation: Copernicus DEM GLO-90 © DLR 2010–2014, © Airbus Defence and Space '
          '2014–2018, via OpenTopography. Tree cover:\nEarthEnv (Tuanmu & Jetz 2014). '
          'Vegetation zones after Whittaker & Niering 1965. Made with Natural Earth. '
          'Sky-island\ndefinition after Deyo; range names after Van Devender and the '
          'Madrean Discovery Expeditions. Map by Edward Copony, 2026.')
# Names along curves: text, size, tracking, color, (start, control, end) on the page.
COAST_NAMES = (
    ('COLORADO PLATEAU', 27, 420, 'Land name', ((330, 318), (585, 150), (880, 92))),
    ('MOGOLLON RIM', 23, 420, 'Land name', ((392, 590), (548, 480), (742, 428))),
    ('SIERRA MADRE OCCIDENTAL', 27, 420, 'Land name', ((1690, 598), (2040, 640), (2400, 790))),
    ('Gulf of California', 30, 200, 'Sea name', ((770, 1442), (940, 1404), (1110, 1434))),
)
# State names: text, x, y. They run along the map's north-east direction.
STATES = (('New Mexico', 905, 215), ('Texas', 1545, 78), ('Arizona', 440, 920),
          ('Chihuahua', 2301, 438), ('Sonora', 1340, 1140), ('Sinaloa', 2280, 1160),
          ('California', 250, 1400), ('Baja\nCalifornia', 445, 1440))
TEXT_BLOCK = shapely.box(118, 1128, 800, 1326)  # no lines behind the subtitle and caption
LABEL_SIDE = {}  # city name -> 'left' where the default right side is taken


# ---------- page geometry ----------
def projection(crs):
    """Return to_page and from_page between the map's projected metres and page points."""
    cx, cy = Transformer.from_crs(4326, crs, always_xy=True).transform(*CENTER)
    c, s = np.cos(np.radians(BEARING)), np.sin(np.radians(BEARING))

    def to_page(xy):
        dx, dy = xy[:, 0] - cx, xy[:, 1] - cy
        return np.column_stack((W / 2 + K * (dx * c - dy * s), H / 2 - K * (dx * s + dy * c)))

    def from_page(px, py):
        u, v = (px - W / 2) / K, (H / 2 - py) / K
        return cx + u * c + v * s, cy - u * s + v * c
    return to_page, from_page


def on_page(layer, crs, to_page, tolerance=0.3, bleed=40):
    """Read a layer, move it to the page, and keep what is on the sheet."""
    gdf = gpd.read_file(DATA / 'sky-islands.gpkg', layer=layer).to_crs(crs)
    gdf.geometry = shapely.transform(gdf.geometry.values, to_page)
    box = shapely.box(-bleed, -bleed, W + bleed, H + bleed)
    gdf = gdf[gdf.intersects(box)].copy()
    gdf.geometry = gdf.geometry.intersection(box).simplify(tolerance)
    return gdf[~gdf.geometry.is_empty]


def elevation(crs, from_page, cell=2.0, bleed=40, step=8):
    """Sample the DEM on a page grid. Returns x, y and z, metres.

    step: read the DEM at this fraction of its 90 m cells. A 2 pt cell of the page is
    about 1 km, so the default reads the 720 m overview.
    """
    x = np.arange(-bleed, W + bleed + cell, cell)
    y = np.arange(-bleed, H + bleed + cell, cell)
    cache = Path(__file__).resolve().parent / 'cache' / f'elevation_{cell}.npy'
    cache.parent.mkdir(exist_ok=True)
    if cache.exists():
        return x, y, np.load(cache)
    with rasterio.open(DATA / 'dem_cop90_aea.tif') as src:
        z = src.read([1], out_shape=(1, src.height // step, src.width // step))[0].astype(
            np.float32)
        z[z == src.nodata] = 0
        gx, gy = from_page(*np.meshgrid(x, y))
        col = (gx - src.bounds.left) / (src.res[0] * src.width / z.shape[1])
        row = (src.bounds.top - gy) / (src.res[1] * src.height / z.shape[0])
    grid = ndimage.map_coordinates(z, [row, col], order=1, mode='nearest')
    np.save(cache, grid)
    return x, y, grid


def above(x, y, z, level, sigma, min_area):
    """Polygons of the ground above a level, from the grid smoothed by sigma cells."""
    smooth = ndimage.gaussian_filter(z, sigma) if sigma else z
    gen = contourpy.contour_generator(x, y, smooth, fill_type='OuterOffset')
    points, offsets = gen.filled(level, 1e9)
    out = []
    for pts, off in zip(points, offsets):
        rings = [pts[a:b] for a, b in zip(off[:-1], off[1:])]
        p = shapely.Polygon(rings[0], [r for r in rings[1:] if len(r) > 3])
        if p.area >= min_area:
            out.append(p)
    return shapely.union_all(shapely.make_valid(shapely.MultiPolygon(out)))


def path_d(geom, min_area=6):
    """Path data for polygons, without the empty pieces that an overlay can leave."""
    solid = [p for p in polygons(geom, min_area) if p.area > 0]
    return vectorcraft.path_d(shapely.MultiPolygon(solid), 0) if solid else ''


class Chart(Drawing):
    """A Drawing that leaves out a shape or line with no path data.

    A level, a shadow or a waterline can be empty on this sheet, and VectorCraft refuses
    an empty path.
    """
    def shape(self, d, name, color):
        return super().shape(d, name, color) if d else None

    def stroke(self, d, name, color, weight):
        return super().stroke(d, name, color, weight) if d else None

    def shadow(self, geom, name, opacity, color='Shadow'):
        ref = self.shape(path_d(geom), name, color)
        return self.multiply(ref, opacity) if ref else None

    def props(self, ref, **props):
        return super().props(ref, **props) if ref else None

    def outline(self, ref, color, weight, **style):
        return super().outline(ref, color, weight, **style) if ref else None


# ---------- drawing parts ----------
def text(d, x, y, s, size, color, font=None, style='Regular', justify='left', tracking=0,
         rotation=0, leading=None, halo=0, halo_color='Paper'):
    """Point type, turned clockwise by rotation, with a halo behind it when asked."""
    def one():
        ref = d.cmd('text.create', x=x, y=y, text=s, size=size, font=font or d.font,
                    style=style, justify=justify, rotation=rotation)
        extra = {k: v for k, v in (('tracking', tracking), ('leading', leading)) if v}
        if extra:
            d.cmd('text.setStyle', ids=[ref], **extra)
        return ref
    if halo:
        back = one()
        d.cmd('paint.setFill', ids=[back], swatch=d.swatches[halo_color])
        d.outline(back, halo_color, halo, join='round')
    ref = one()
    d.cmd('paint.setFill', ids=[ref], swatch=d.swatches[color])
    return ref


def curved(d, s, size, tracking, color, curve, font='Baskerville', style='Italic', halo=0,
           halo_color='Paper'):
    """Type along a quadratic curve, centred on it, on a paper halo when asked."""
    if halo:
        back = curved(d, s, size, tracking, halo_color, curve, font, style)
        d.props(d.outline(back, halo_color, halo, join='round'), opacity=70)
    (x0, y0), (cx, cy), (x1, y1) = curve
    path = d.cmd('path.create', anchors=[], d=f'M{x0} {y0}Q{cx} {cy} {x1} {y1}')
    ref = d.cmd('text.createInPath', path=path, mode='onPath', text=s, size=size,
                font=font, style=style, justify='center')
    d.cmd('text.setStyle', ids=[ref], tracking=tracking)
    d.cmd('paint.setFill', ids=[ref], swatch=d.swatches[color])
    return ref


def rings(geom, steps, away=None):
    """Lines at set distances outside a shape, for waterlines. `away` hides them on land."""
    out = []
    for r in steps:
        line = geom.buffer(r, quad_segs=6).boundary
        out.append(line.difference(away) if away is not None else line)
    return out


def pine_d(x, y, tall):
    """A conifer that stands on (x, y): two tiers of boughs and a short trunk."""
    w = 0.3 * tall
    pts = ((0, -1), (-0.62, -0.52), (-0.3, -0.52), (-1, -0.12), (-0.16, -0.12), (-0.16, 0),
           (0.16, 0), (0.16, -0.12), (1, -0.12), (0.3, -0.52), (0.62, -0.52))
    return 'M' + 'L'.join(f'{x + u * w:.1f} {y + v * tall:.1f}' for u, v in pts) + 'Z'


def trees(islands, x, y, z, pitch=6.4):
    """Path data for oak and pine symbols, scattered on the islands by height."""
    rng = np.random.default_rng(1600)
    inside = islands.buffer(-1.6)
    shapely.prepare(inside)
    gx, gy = np.meshgrid(np.arange(0, W, pitch), np.arange(0, H, pitch * 0.82))
    gx = gx + (np.arange(gy.shape[0])[:, None] % 2) * pitch / 2
    px = (gx + rng.uniform(-2.3, 2.3, gx.shape)).ravel()
    py = (gy + rng.uniform(-2.0, 2.0, gy.shape)).ravel()
    keep = shapely.contains_xy(inside, px, py)
    px, py = px[keep], py[keep]
    high = ndimage.map_coordinates(
        z, [(py - y[0]) / (y[1] - y[0]), (px - x[0]) / (x[1] - x[0])], order=1)
    size = rng.uniform(3.6, 6.4, px.size)
    oaks, pines = [], []
    for tx, ty, s, h in sorted(zip(px, py, size, high), key=lambda t: t[1]):
        if h >= 2300:
            pines.append(pine_d(tx, ty, 1.55 * s))
        else:
            oaks.append(dot_d(tx, ty - 0.3 * s, 0.3 * s))
    return ''.join(oaks), ''.join(pines)


def compass(d, x, y, r):
    """A chart rose: north follows the map. Returns nothing; draws on the current layer."""
    def at(radius, deg):  # deg clockwise from map north
        a = np.radians(deg - BEARING)
        return x + radius * np.sin(a), y - radius * np.cos(a)

    def kite(deg, long, wide, half):
        tip, side = at(long, deg), at(wide, deg + half)
        return f'M{x:.1f} {y:.1f}L{side[0]:.1f} {side[1]:.1f}L{tip[0]:.1f} {tip[1]:.1f}Z'

    for radius, weight in ((r, 1.6), (r * 0.9, 0.7), (r * 0.36, 0.7)):
        ring = d.cmd('shape.ellipse', x=x - radius, y=y - radius, width=2 * radius,
                     height=2 * radius)
        d.cmd('paint.setFill', ids=[ring], none=True)
        d.outline(ring, 'Ink', weight)
    ticks = ''.join('M{:.1f} {:.1f}L{:.1f} {:.1f}'.format(*at(r * 0.9, a), *at(r, a))
                    for a in np.arange(0, 360, 11.25))
    d.stroke(ticks, 'Rose ticks', 'Ink', 0.7)
    for start, step, long, wide in ((45, 90, 0.72, 0.15), (0, 90, 1.22, 0.17)):
        for deg in np.arange(start, 360, step):
            d.shape(kite(deg, r * long, r * wide, 45), 'Rose point, light', 'Paper')
            d.shape(kite(deg, r * long, r * wide, -45), 'Rose point, dark', 'Ink')
            d.stroke(kite(deg, r * long, r * wide, 45), 'Rose point edge', 'Ink', 0.7)
    nx, ny = at(r * 1.5, 0)
    text(d, nx, ny, 'N', r * 0.5, 'Ink', 'Big Caslon', 'Medium', 'center',
         rotation=-BEARING)


def scale_bar(d, x, y, km=100, parts=4):
    """A chart bar: alternate filled and open blocks, with the distance under it."""
    n = km * 1000 * K
    for i in range(parts):
        ref = d.cmd('shape.rectangle', x=x + n * i / parts, y=y, width=n / parts, height=5)
        d.fill(ref, 'Scale block', 'Ink' if i % 2 == 0 else 'Paper')
        d.outline(ref, 'Ink', 0.8)
    for at, s in ((0, '0'), (n / 2, f'{km // 2}'), (n, f'{km} km')):
        text(d, x + at, y + 24, s, 13, 'Ink', justify='center')


def key(d, x, y, trees=True):
    """Blocks for the island heights, values under the edges."""
    text(d, x, y - 12, 'Height of the islands (meters)', 15, 'Ink', style='SemiBold')
    wide, tall, gap = 62, 20, 5
    for i in range(len(ISLAND)):
        ref = d.cmd('shape.rectangle', x=x + i * (wide + gap), y=y, width=wide, height=tall)
        d.fill(ref, f'Key {i}', f'Island {i}')
        d.outline(ref, 'Island ink', 0.8)
    for i, level in enumerate((SEA_LEVEL, *ISLAND_LEVELS)):
        text(d, x + i * (wide + gap) - gap / 2 * (i > 0), y + tall + 17, f'{level:,}', 13,
             'Ink', justify='left' if i == 0 else 'center')
    if not trees:
        return
    oak = x + 4 * (wide + gap) + 26
    d.shape(dot_d(oak, y + 9, 5), 'Key oak', 'Oak')
    text(d, oak + 11, y + 14, 'oak woodland', 13, 'Ink')
    d.shape(pine_d(oak, y + 38, 15), 'Key pine', 'Pine')
    text(d, oak + 11, y + 36, 'pine and fir', 13, 'Ink')


def locator(d, crs, from_page, x, y, scale=228_000_000, flat=False):
    """North and South America as a cut shape, with the sheet's outline on it."""
    k = 2 * 72 / 0.0254 / scale
    albers = '+proj=aea +lat_1=25 +lat_2=55 +lat_0=40 +lon_0=-100 +datum=WGS84'
    lon, lat = CENTER
    cx, cy = Transformer.from_crs(4326, albers, always_xy=True).transform(lon, lat)

    def place(xy):
        return np.column_stack((x + k * (xy[:, 0] - cx), y - k * (xy[:, 1] - cy)))

    lands = gpd.read_file(DATA / 'sky-islands.gpkg', layer='countries')
    lands = lands[lands.continent.isin(['North America', 'South America'])
                  & (lands.admin != 'Greenland')].to_crs(albers)
    shape = shapely.transform(shapely.union_all(lands.geometry.values), place)
    shape = shape.intersection(shapely.box(0, 0, W, H)).simplify(0.25)
    for drop, opacity in (() if flat else ((3.2, 16), (1.6, 24))):
        d.shadow(translate(shape, drop * 0.7, drop), 'Locator shadow', opacity, 'Depth')
    d.shape(path_d(shape, 1), 'Locator', 'Mainland 0')
    if flat:
        d.stroke(line_d(shape.boundary.intersection(shapely.box(1, 1, W - 1, H - 1))),
                 'Locator coast', 'Coast ink', 0.7)
    corners = np.array([[0, 0], [W, 0], [W, H], [0, H], [0, 0]], float)
    gx, gy = from_page(corners[:, 0], corners[:, 1])
    ex, ey = Transformer.from_crs(crs, albers, always_xy=True).transform(gx, gy)
    d.stroke(line_d(shapely.LineString(place(np.column_stack((ex, ey))))),
             'Extent of the sheet', 'Ink', 1.6)


def draw(stem, relief=False, quiet=False):
    crs = MAP_CRS
    to_page, from_page = projection(crs)
    page = shapely.box(0, 0, W, H)

    islands_gdf = on_page('islands', crs, to_page, 0.2)
    islands = shapely.union_all(islands_gdf.geometry.values)
    mainland = shapely.union_all(on_page('other_land', crs, to_page).geometry.values)
    ocean = shapely.union_all(on_page('ocean', crs, to_page).geometry.values)
    x, y, z = elevation(crs, from_page)
    rough_land = above(x, y, z, SEA_LEVEL, 0, 4)  # cheap stand-in for clips

    name = 'relief' if relief else 'quiet sea chart' if quiet else 'sea chart'
    d = Chart(f'The Sky Islands, {name}', W, H, COLORS)
    rose = (2052, 1372)
    if relief:
        fine = elevation(crs, from_page, cell=relief_model.CELL, bleed=0, step=4)[2]
        look = {'sea_level': SEA_LEVEL, 'sea_levels': SEA_LEVELS, 'ocean': COLORS['Ocean'],
                'sea': SEA, 'island': ISLAND, 'mainland': MAINLAND,
                'mainland_levels': MAINLAND_LEVELS}
        d.layer('Model')
        d.image(relief_model.render(Path(stem).name, fine, islands, mainland, ocean, look,
                                    W, H), 'Relief model')
    else:
        draw_sea(d, x, y, z, ocean, page)
    draw_rhumb_lines(d, rose, page, rough_land if relief else None)
    if not relief:
        draw_land(d, x, y, z, islands, mainland, rough_land, page, before_islands=True)
    draw_lines(d, crs, to_page)
    if not relief:
        draw_islands(d, x, y, z, islands, island_shade(from_page) if quiet else None)
    draw_top(d, crs, to_page, from_page, rose, relief, plain=quiet)
    d.layer('Paper')
    with tempfile.TemporaryDirectory() as folder:
        paper = Path(folder) / 'paper.jpg'
        paper_texture(paper, W, H)
        d.texture(paper)
        d.save(stem)


def island_shade(from_page, ppi=150, contrast=1.0):
    """The hillshade of the islands as a page-sized image, clear outside the islands.

    Middle gray stands for the median shade, so Soft Light keeps the colors of the tiers
    on average and only models them. Returns the path of the image.
    """
    out = Path(__file__).resolve().parent / 'cache' / f'island-shade-{ppi}.png'
    out.parent.mkdir(exist_ok=True)
    if out.exists():
        return out
    w, h = W * ppi // 72, H * ppi // 72
    px, py = np.meshgrid((np.arange(w) + 0.5) * 72 / ppi, (np.arange(h) + 0.5) * 72 / ppi)
    gx, gy = from_page(px, py)
    with rasterio.open(DATA / 'hillshade_islands_z3_sheet.tif') as src:
        shade = src.read(1)
        at = [(src.bounds.top - gy) / src.res[1] - 0.5, (gx - src.bounds.left) / src.res[0] - 0.5]
    land = shade > 0  # 0 is no data: sea and mainland
    middle = np.median(shade[land])
    filled = np.where(land, shade, middle).astype(np.float32)
    gray = ndimage.map_coordinates(filled, at, order=1, mode='nearest')
    alpha = ndimage.map_coordinates(land.astype(np.float32), at, order=1, mode='constant')
    gray = np.clip(127.5 + (gray - middle) * contrast, 0, 255).astype(np.uint8)
    rgba = np.dstack([gray, gray, gray, (alpha > 0.5).astype(np.uint8) * 255])
    Image.fromarray(rgba, 'RGBA').save(out)
    return out


# ---------- engraved style ----------
ENGRAVED = {
    'Paper': '#F4F1E6', 'Sea': '#E3ECEC', 'Ocean': '#CFDFE4', 'Mainland 0': '#F1EBD8',
    'Mainland edge': '#E2D9BE', 'Sea line': '#6E97B3', 'Ocean line': '#4F7FA2',
    'Rhumb': '#6E97B3', 'Coast ink': '#3B566C', 'Island ink': '#2C4630',
    'Hachure': '#34503A', 'Ink': '#22405F', 'Text': '#1B3654', 'Title': '#22405F',
    'Land name': '#6F6A55', 'State': '#6B8AA6', 'Sea name': '#3F6A92',
    'Island 0': '#DDE5C4', 'Island 1': '#CCDAAE', 'Island 2': '#B9CC98', 'Island 3': '#A3BC82',
}
MARGIN = 30  # the neatline stands this far inside the sheet


def wave_lines(spacing=3.0, amp=0.55, length=46, step=5.0):
    """Horizontal lines over the sheet with a slight wave, as a graver cuts water."""
    rng = np.random.default_rng(56)
    xs = np.arange(-10, W + 10 + step, step)
    return [shapely.LineString(np.column_stack(
        (xs, y0 + amp * np.sin(xs * 2 * np.pi / (length * rng.uniform(0.8, 1.25))
                               + rng.uniform(0, 6.28)))))
        for y0 in np.arange(2, H, spacing)]


def hachures(islands, z, cell, pitch=2.5):
    """Short strokes down the slopes of the islands. Returns (light side, shaded side)."""
    rng = np.random.default_rng(1600)
    soft = ndimage.gaussian_filter(z, 1.6)
    gy, gx = np.gradient(soft, cell)  # metres for each point of the page
    inside = islands.buffer(-0.6)
    shapely.prepare(inside)
    px, py = np.meshgrid(np.arange(0, W, pitch), np.arange(0, H, pitch * 0.9))
    px = (px + (np.arange(px.shape[0])[:, None] % 2) * pitch / 2
          + rng.uniform(-0.8, 0.8, px.shape)).ravel()
    py = (py + rng.uniform(-0.8, 0.8, py.shape)).ravel()
    keep = shapely.contains_xy(inside, px, py)
    px, py = px[keep], py[keep]
    at = [py / cell, px / cell]
    dx = ndimage.map_coordinates(gx, at, order=1)
    dy = ndimage.map_coordinates(gy, at, order=1)
    slope = np.hypot(dx, dy)
    steep = slope > 22  # flat tops and valley floors stay open
    px, py, dx, dy, slope = px[steep], py[steep], dx[steep], dy[steep], slope[steep]
    half = np.clip(slope / 55, 0.8, 2.4)
    ux, uy = dx / slope, dy / slope
    # Light from the upper left: a slope that falls to the lower right is in shade.
    shade = (-ux - uy) / 2 ** 0.5 > 0.25
    out = []
    for side in (~shade, shade):
        out.append(''.join(
            f'M{a:.1f} {b:.1f}L{c:.1f} {e:.1f}' for a, b, c, e in zip(
                px[side] - ux[side] * half[side], py[side] - uy[side] * half[side],
                px[side] + ux[side] * half[side], py[side] + uy[side] * half[side])))
    return out


def draw_engraved(stem):
    """The sheet as an engraved chart: flat color and pen lines, no shadows, no texture."""
    crs = MAP_CRS
    to_page, from_page = projection(crs)
    page = shapely.box(0, 0, W, H)
    frame = shapely.box(MARGIN, MARGIN, W - MARGIN, H - MARGIN)
    islands = shapely.union_all(on_page('islands', crs, to_page, 0.2).geometry.values)
    mainland = shapely.union_all(on_page('other_land', crs, to_page).geometry.values)
    ocean = shapely.union_all(on_page('ocean', crs, to_page).geometry.values)
    x, y, z = elevation(crs, from_page)
    rough_land = above(x, y, z, SEA_LEVEL, 0, 4)
    d = Chart('The Sky Islands, engraved', W, H, ENGRAVED)
    rose = (2052, 1372)

    # Water: the deeper the floor, the closer the lines. The shoals stay open.
    d.layer('Sea')
    d.background('Sea')
    d.shape(path_d(ocean), 'Ocean', 'Ocean')
    lines = wave_lines()
    wet = page.difference(rough_land.buffer(2.5))
    sheets = [above(x, y, z, level, 2.2, 60) for level in SEA_LEVELS]
    floors = [page.difference(sheets[0]), *(a.difference(b) for a, b in zip(sheets, sheets[1:]))]
    for i, (floor, every, opacity) in enumerate(zip(floors, (1, 2, 3, 6), (50, 44, 38, 32))):
        cut = shapely.MultiLineString(lines[::every]).intersection(
            floor.intersection(wet).difference(ocean))
        d.props(d.stroke(line_d(cut), f'Water lines, floor {i}', 'Sea line', 0.5),
                opacity=opacity)
    cut = shapely.MultiLineString(lines).intersection(ocean.buffer(-3))
    d.props(d.stroke(line_d(cut), 'Water lines, ocean', 'Ocean line', 0.55), opacity=55)

    d.layer('Rhumb lines')
    far = 2 * W
    rhumbs = shapely.MultiLineString([
        [rose, (rose[0] + far * np.sin(a), rose[1] - far * np.cos(a))]
        for a in np.radians(np.arange(0, 360, 22.5) - BEARING)]).intersection(frame)
    rhumbs = rhumbs.difference(TEXT_BLOCK).difference(rough_land.buffer(1))
    d.props(d.stroke(line_d(rhumbs), 'Rhumb lines', 'Rhumb', 0.6), opacity=55)

    d.layer('Waterlines')
    for r, opacity in ((2.2, 85), (4.8, 62), (7.8, 42), (11.4, 26)):
        d.props(d.stroke(line_d(rings(islands, (r,), rough_land)[0]), f'Island waterline {r}',
                         'Sea line', 0.6), opacity=opacity)
    solid = shapely.MultiPolygon(polygons(rough_land, 60))  # no rings around specks
    for r, opacity in ((2.4, 60), (5.2, 36)):
        ring = solid.buffer(r, quad_segs=4).boundary.difference(islands.buffer(12))
        d.props(d.stroke(line_d(ring.intersection(page)), f'Coast waterline {r}', 'Sea line',
                         0.55), opacity=opacity)
    d.stroke(line_d(ocean.boundary.intersection(page.buffer(-0.5))), 'Ocean coast',
             'Ocean line', 1.3)

    d.layer('Land')
    d.shape(path_d(mainland, 2), 'Mainland edge tint', 'Mainland edge')
    d.shape(path_d(ndimage_round(rough_land, 4.5)), 'High ground without woodland',
            'Mainland 0')
    for i, level in enumerate(MAINLAND_LEVELS):
        form = above(x, y, z, level, 2.0, 60).boundary
        d.props(d.stroke(line_d(form), f'Form line {level} m', 'Land name', 0.5),
                opacity=(45, 60)[i])
    d.stroke(line_d(mainland.boundary.intersection(page.buffer(-0.5))), 'Mainland coast',
             'Coast ink', 0.9)

    draw_lines(d, crs, to_page)

    d.layer('Islands')
    d.shape(path_d(islands, 0.5), 'Islands', 'Island 0')
    for i, level in enumerate(ISLAND_LEVELS, 1):
        d.shape(path_d(above(x, y, z, level, 0.7, 8).intersection(islands), 2),
                f'Islands above {level} m', f'Island {i}')
    fine = elevation(crs, from_page, cell=1.0, bleed=0, step=4)[2]
    light, shaded = hachures(islands, fine, 1.0)
    d.props(d.stroke(light, 'Hachures, light side', 'Hachure', 0.42), opacity=80)
    d.stroke(shaded, 'Hachures, shaded side', 'Hachure', 0.85)
    d.stroke(line_d(islands.boundary), 'Island shore', 'Island ink', 1.0)

    draw_top(d, crs, to_page, from_page, rose, relief=True, flat=True, lift=18)

    d.layer('Neatline')
    d.shape(path_d(page.difference(frame), 0), 'Margin', 'Paper')
    for inset, weight in ((0, 2.4), (5, 0.7)):
        ref = d.cmd('shape.rectangle', x=MARGIN + inset, y=MARGIN + inset,
                    width=W - 2 * (MARGIN + inset), height=H - 2 * (MARGIN + inset))
        d.cmd('paint.setFill', ids=[ref], none=True)
        d.outline(ref, 'Ink', weight)
    d.save(stem)


def ndimage_round(geom, inset):
    """The inside of a coarse land shape, with the corners rounded."""
    return geom.buffer(-inset, quad_segs=4).buffer(inset * 0.4, quad_segs=4)


def draw_sea(d, x, y, z, ocean, page):
    # The desert floor as a sea: pale shoals lie on deeper sheets.
    d.layer('Sea')
    d.background('Sea 0')
    below = page
    for i, level in enumerate(SEA_LEVELS, 1):
        sheet = above(x, y, z, level, 2.2, 60).intersection(page)
        d.shadow(translate(sheet, 1.2, 1.6).intersection(below), f'Sea shadow {i}', 9,
                 'Depth')
        d.shape(path_d(sheet), f'Sea floor above {level} m', f'Sea {i}')
        below = sheet

    # The real sea: deeper, and cut down in steps from its coast.
    d.layer('Gulf of California')
    d.shape(path_d(ocean), 'Ocean', 'Ocean')
    for inset, opacity in ((6, 5), (15, 4), (28, 3)):
        d.shadow(ocean.buffer(-inset), f'Ocean step {inset}', opacity, 'Depth')
    d.props(d.stroke(line_d(shapely.union_all(
        [g.intersection(ocean) for g in rings(ocean, (-2.4, -5.4))])),
        'Ocean waterlines', 'Ocean line', 0.6), opacity=60)
    d.stroke(line_d(ocean.boundary.intersection(page.buffer(-0.5))), 'Ocean coast',
             'Ocean line', 1.5)



def draw_rhumb_lines(d, rose, page, land=None):
    """Lines from the rose. On the flat chart the land covers them; `land` cuts them."""
    d.layer('Rhumb lines')
    far = 2 * W
    lines = shapely.MultiLineString([
        [rose, (rose[0] + far * np.sin(a), rose[1] - far * np.cos(a))]
        for a in np.radians(np.arange(0, 360, 22.5) - BEARING)]).intersection(page)
    lines = lines.difference(TEXT_BLOCK)
    if land is not None:
        lines = lines.difference(land.buffer(1))
    d.props(d.stroke(line_d(lines), 'Rhumb lines', 'Rhumb', 0.9), opacity=50)


def draw_land(d, x, y, z, islands, mainland, rough_land, page, before_islands):
    """Waterlines and mainland. The state lines go between these and the islands."""
    d.layer('Waterlines')
    for r, opacity in ((2.6, 70), (5.8, 46), (9.6, 26)):
        d.props(d.stroke(line_d(rings(islands, (r,), rough_land)[0]), f'Island waterline {r}',
                         'Waterline', 0.65), opacity=opacity)

    d.layer('Land')
    for drop, opacity in ((5, 7), (2.8, 9), (1.4, 12)):
        d.shadow(translate(mainland, drop * 0.7, drop), 'Mainland shadow', opacity)
    d.shape(path_d(mainland, 2), 'High ground without woodland', 'Mainland 0')
    below = rough_land
    for i, level in enumerate(MAINLAND_LEVELS, 1):
        sheet = above(x, y, z, level, 1.6, 40)
        d.shadow(translate(sheet, 1.0, 1.4).intersection(below), f'Mainland shadow {i}', 9)
        d.shape(path_d(sheet), f'Mainland above {level} m', f'Mainland {i}')
        below = sheet
    d.stroke(line_d(mainland.boundary.intersection(page.buffer(-0.5))), 'Mainland coast',
             'Coast ink', 0.9)



def draw_lines(d, crs, to_page):
    d.layer('Lines')
    states = on_page('states', crs, to_page)
    d.props(d.stroke(line_d(shapely.union_all(states.geometry.boundary.values)
                            .difference(TEXT_BLOCK)),
                     'State lines', 'State', 0.9), opacity=45)
    border = d.stroke(line_d(shapely.union_all(on_page('border', crs, to_page)
                                               .geometry.values).difference(TEXT_BLOCK)),
                      'United States – Mexico', 'State', 1.5)
    d.cmd('stroke.set', ids=[border], weight=1.3, cap='butt', dash=[10, 4, 2, 4])



def draw_islands(d, x, y, z, islands, shade=None):
    """The islands. With `shade`, a hillshade image models them and no trees stand."""
    d.layer('Islands')
    for drop, opacity in ((7, 10), (4, 14), (2, 20)):
        d.shadow(translate(islands, drop * 0.7, drop), 'Island shadow', opacity)
    d.shape(path_d(islands, 0.5), 'Islands', 'Island 0')
    below = islands
    for i, level in enumerate(ISLAND_LEVELS, 1):
        sheet = above(x, y, z, level, 0.7, 8).intersection(islands)
        if shade is None:
            d.shadow(translate(sheet, 0.9, 1.3).intersection(below), f'Island shadow {i}', 16)
        d.shape(path_d(sheet, 2), f'Islands above {level} m', f'Island {i}')
        below = sheet
    if shade is None:
        oaks, pines = trees(islands, x, y, z)
        d.props(d.shape(oaks, 'Oaks', 'Oak'), opacity=75)
        d.shape(pines, 'Pines', 'Pine')
    else:
        d.texture(shade, 'Island hillshade')
    # A filled shape, not a stroke: thicker at the lower right, like a pen line.
    ink = translate(islands.buffer(1.0), 0.6, 0.8).union(islands.buffer(0.45)).difference(
        islands.buffer(-0.4))
    d.shape(path_d(ink, 0), 'Inked shore', 'Island ink')



def draw_top(d, crs, to_page, from_page, rose, relief, flat=False, lift=0, plain=False):
    """Cities, furniture and type: the same on the flat chart and on the model."""
    d.layer('Cities')
    for _, row in on_page('cities', crs, to_page).iterrows():
        cx, cy = row.geometry.x, row.geometry.y
        d.dot(cx, cy, 4.2, row['name'], 'Paper', 'Ink', 1.8)
        left = LABEL_SIDE.get(row['name']) == 'left'
        text(d, cx + (-10 if left else 10), cy + 5, row['name'], 17, 'Ink',
             style='SemiBold', justify='right' if left else 'left', halo=3.5)

    d.layer('Furniture')
    compass(d, *rose, 50)
    scale_bar(d, 1560, 1462 - lift)
    if not plain:
        key(d, 1100, 1250, trees=not relief)
    locator(d, crs, from_page, 2328, 1495, flat=flat)

    d.layer('Type')
    for s, size, tracking, color, curve in COAST_NAMES:
        on_relief = relief and not flat and color == 'Land name'  # busy terrain below
        on_lines = flat and color == 'Sea name'  # water lines run below this name
        curved(d, s, size, tracking, 'Land name on relief' if on_relief else color, curve,
               halo=5 if on_lines else 3 if on_relief else 0,
               halo_color='Ocean' if on_lines else 'Paper')
    for s, sx, sy in STATES:
        text(d, sx, sy, s.upper(), 13.5, 'State', style='Medium', justify='center',
             tracking=260, rotation=-BEARING)
    for dx, dy, ink, weight in (((0, 0, 'Title', 0),) if flat else (
            (2.2, 3.0, 'Soft shadow', 4), (0, 0, 'Paper', 4), (0, 0, 'Title', 0))):
        ref = text(d, 132 + dx, 1108 + dy, 'SKY ISLANDS', 108, ink, 'Big Caslon', 'Medium',
                   tracking=150)
        if weight:
            d.outline(ref, ink, weight, join='round')
    text(d, 136, 1010, 'The', 44, 'Title', 'Baskerville', 'Italic', halo=3)
    text(d, 136, 1151, 'THE MADREAN ARCHIPELAGO, WITH THE SEA RAISED TO 1,600 METERS', 15.5,
         'Text', style='Bold', tracking=200)
    text(d, 136, 1193, CAPTION, 16.8, 'Text', style='Medium', leading=24)

    text(d, 1560, 1528 - lift, CREDIT, 10.5, 'Ink', leading=14,
         halo=2.5 if flat else 0, halo_color='Ocean' if flat else 'Paper')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--style', choices=('chart', 'quiet', 'relief', 'engraved'),
                    help='default: all')
    ap.add_argument('--out', type=Path, default=Path(__file__).resolve().parent / 'output')
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for style in [args.style] if args.style else ('chart', 'quiet', 'relief', 'engraved'):
        if style == 'engraved':
            draw_engraved(args.out / f'the-sky-islands-{style}')
        else:
            draw(args.out / f'the-sky-islands-{style}', relief=style == 'relief',
                 quiet=style == 'quiet')
        print(f'the-sky-islands-{style}')
