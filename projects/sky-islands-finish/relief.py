"""Relief: the land of the sea chart as a stacked-paper model, rendered in Blender.

On the islands every 200 m above the shore is one sheet, so they stand up as layered
contour models. The mainland is three thin sheets, so it stays behind them. The sea floor
is five thin steps down and the real sea is the lowest. The elevation is smoothed first:
raw terrain in 100 m sheets was far too busy. The camera looks straight down, so the model fills the page as the flat chart
does and main.py puts the same lines, names and furniture on it.

The scene script is that of projects/west-water-finish (relief_scene.py). Recipe and
rationale: shared/styles/sea-chart.md. Set BLENDER if Blender is not in the default macOS
place.
"""
import json
import os
import subprocess
from pathlib import Path

import numpy as np
import shapely
from PIL import Image, ImageDraw
from scipy import ndimage

from mapprep.vectorcraft import polygons

BLENDER = os.environ.get('BLENDER') or '/Applications/Blender.app/Contents/MacOS/Blender'
HERE = Path(__file__).resolve().parent
SCENE = HERE.parent / 'west-water-finish' / 'relief_scene.py'

CELL = 1.0     # page points for each cell of the model
STEP = 200     # metres of height for one sheet of an island
SHEETS = 9     # 1,600 m to 3,400 m
THICK = 3.4    # page points for one sheet of an island: about nine times the true height
THIN = 1.3     # page points for one sheet of the mainland
SMOOTH = {'island': 2.0, 'mainland': 7.0, 'sea': 4.5}  # cells, before the levels are cut
SUN = {'sun_azimuth': 315, 'sun_elevation': 48, 'sun_softness': 4, 'sky': 0.5}


def mask(geom, width, height):
    """Polygons as a grid of 0 and 1 on the page. Largest first, so holes stay open."""
    img = Image.new('L', (width, height), 0)
    pen = ImageDraw.Draw(img)
    for p in sorted(polygons(geom), key=lambda p: -p.area):
        for ring, value in [(p.exterior, 1), *((r, 0) for r in p.interiors)]:
            pen.polygon([tuple(v) for v in shapely.get_coordinates(ring) / CELL], fill=value)
    return np.asarray(img, dtype=bool)


def ramp(colors, n):
    """n colors that run through the given hex colors."""
    rgb = np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in colors], float)
    at = np.linspace(0, len(colors) - 1, n)
    out = np.column_stack([np.interp(at, np.arange(len(colors)), rgb[:, k]) for k in range(3)])
    return ['#%02X%02X%02X' % tuple(int(round(v)) for v in c) for c in out]


def render(name, z, islands, mainland, ocean, look, width, height, ppi=150, samples=128):
    """Build the grid of classes, start Blender, and return the image of the model.

    z: elevation in metres for every CELL of the page, shape (height + 1, width + 1).
    look: sea_level, sea_levels, mainland_levels, and the hex colors ocean, sea, island
    and mainland.
    """
    rows, cols = z.shape
    island, land = mask(islands, cols, rows), mask(mainland, cols, rows)
    soft = {k: ndimage.gaussian_filter(z, sigma) for k, sigma in SMOOTH.items()}
    sea_floor = 1 + np.searchsorted(
        look['sea_levels'], np.minimum(soft['sea'], look['sea_level'] - 1), side='right')
    level = np.clip((soft['island'] - look['sea_level']) // STEP, 0, SHEETS - 1).astype(int)
    tier = np.searchsorted(look['mainland_levels'], soft['mainland'], side='right')
    first = 2 + len(look['sea_levels'])  # the first class of land
    cls = np.where(island, first + level,
                   np.where(land, first + SHEETS + tier, sea_floor)).astype(np.int8)
    cls[mask(ocean, cols, rows) & ~island & ~land] = 0

    seas = len(look['sea_levels']) + 1
    shore = 4 + 1.1 * (seas - 1) + 1.6
    heights = [1.5, *(4 + 1.1 * k for k in range(seas)),
               *[shore + THICK * i for i in range(SHEETS)],
               *[shore + THIN * j for j in range(len(look['mainland']))]]
    # Most islands are below 2,800 m, so the ramp uses its colors up to there.
    top = (2800 - look['sea_level']) // STEP + 1
    colors = [look['ocean'], *look['sea'],
              *ramp(look['island'], top), *[look['island'][-1]] * (SHEETS - top),
              *look['mainland']]

    cache = HERE / 'cache'
    cache.mkdir(exist_ok=True)
    grid, out = cache / f'{name}-classes.npy', cache / f'{name}-model.png'
    same_grid = grid.exists() and np.array_equal(np.load(grid), cls)
    np.save(grid, cls)
    spec = {'grid': str(grid), 'out': str(out), 'x0': 0, 'y0': 0, 'cell': CELL,
            'heights': heights, 'colors': colors, 'ground': look['ocean'],
            'width': width, 'height': height, 'ppi': ppi, 'tilt': 90,
            'anchor': height / 2, 'samples': samples, 'smooth': False, **SUN}
    spec_path = cache / f'{name}-spec.json'
    # The render takes minutes: use the image again when the model did not change.
    if same_grid and out.exists() and spec_path.exists() \
            and spec_path.read_text() == json.dumps(spec):
        return out
    spec_path.write_text(json.dumps(spec))
    if not Path(BLENDER).exists():
        raise SystemExit(f'No Blender at {BLENDER}. Set BLENDER.')
    run = subprocess.run([BLENDER, '-b', '--factory-startup', '--python', str(SCENE), '--',
                          str(spec_path)], capture_output=True, text=True)
    if run.returncode or not out.exists():
        raise SystemExit((run.stdout + run.stderr)[-3000:])
    return out
