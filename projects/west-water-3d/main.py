"""3D relief of the Water Surplus and Deficit map, rendered in Blender.

The water balance (P - PET, inches) is the height: surplus stands above the zero level,
deficit goes below it. Two steps: this script reprojects the balance raster to EPSG:5070
and saves a plain grid (Blender's Python has numpy but no rasterio), then starts Blender
headless on scene.py once per variant.

    uv run main.py                 # all variants
    uv run main.py terraces-slab   # one variant
    uv run main.py --draft ...     # quick, low-sample renders
"""
import argparse
import os
import subprocess
from pathlib import Path

import dotenv
import numpy as np
import rasterio
from rasterio.warp import Resampling, calculate_default_transform, reproject
from scipy.ndimage import gaussian_filter

dotenv.load_dotenv(dotenv.find_dotenv())

HERE = Path(__file__).parent
SOURCE = Path(os.environ.get('WATER_BALANCE_TIF')
              or HERE.parent / 'rainfall' / 'output' / 'water_balance_in.tif')
BLENDER = os.environ.get('BLENDER') or '/Applications/Blender.app/Contents/MacOS/Blender'
CACHE = HERE / 'cache'
OUTPUT = HERE / 'output'

CELL_M = 2000          # grid cell in EPSG:5070; the source is ~4 km, so this is ~2x
SMOOTH_M = 20_000      # same generalization as water_balance_classes (sigma 5 px of 4 km)

# name -> (surface, base). See scene.py for what each one means.
VARIANTS = {
    'terraces-slab': ('terraces', 'slab'),
    'terraces-pit': ('terraces', 'pit'),
    'smooth-slab': ('smooth', 'slab'),
    'smooth-pit': ('smooth', 'pit'),
}


def nan_gaussian(a, sigma):
    """Gaussian blur that ignores NaN and keeps the NaN mask (normalized convolution)."""
    mask = np.isfinite(a)
    num = gaussian_filter(np.where(mask, a, 0.0), sigma)
    den = gaussian_filter(mask.astype('float32'), sigma)
    out = np.full_like(a, np.nan)
    np.divide(num, den, out=out, where=mask & (den > 1e-6))
    return out


def build_grid():
    if not SOURCE.exists():
        raise SystemExit(f'No {SOURCE}. Run projects/rainfall or set WATER_BALANCE_TIF.')
    with rasterio.open(SOURCE) as src:
        data = src.read(1).astype('float32')
        data[data == src.nodata] = np.nan
        transform, width, height = calculate_default_transform(
            src.crs, 'EPSG:5070', src.width, src.height, *src.bounds, resolution=CELL_M)
        grid = np.full((height, width), np.nan, 'float32')
        reproject(data, grid, src_transform=src.transform, src_crs=src.crs,
                  src_nodata=np.nan, dst_transform=transform, dst_crs='EPSG:5070',
                  dst_nodata=np.nan, resampling=Resampling.bilinear)
    CACHE.mkdir(exist_ok=True)
    path = CACHE / 'water_balance_5070.npz'
    np.savez_compressed(
        path,
        classed=nan_gaussian(grid, SMOOTH_M / CELL_M),   # for class breaks / terraces
        smooth=nan_gaussian(grid, 3.0),                  # light blur: keeps the ranges
        cell_m=CELL_M)
    print(f'{path.name}: {width}x{height} px at {CELL_M} m, '
          f'{np.nanmin(grid):.0f} to {np.nanmax(grid):.0f} in')
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('variants', nargs='*', choices=[*VARIANTS, []], default=[])
    ap.add_argument('--draft', action='store_true', help='half size, few samples')
    ap.add_argument('--azimuth', type=float, help='sun azimuth, degrees from north')
    ap.add_argument('--exaggeration', type=float, help='scene units per inch of balance')
    args = ap.parse_args()

    grid = build_grid()
    OUTPUT.mkdir(exist_ok=True)
    for name in args.variants or VARIANTS:
        surface, base = VARIANTS[name]
        out = OUTPUT / f'water-balance-3d-{name}{"-draft" if args.draft else ""}.png'
        cmd = [BLENDER, '-b', '--factory-startup', '--python', str(HERE / 'scene.py'), '--',
               '--grid', str(grid), '--out', str(out), '--surface', surface, '--base', base]
        if args.draft:
            cmd.append('--draft')
        if args.azimuth is not None:
            cmd += ['--azimuth', str(args.azimuth)]
        if args.exaggeration is not None:
            cmd += ['--exaggeration', str(args.exaggeration)]
        subprocess.run(cmd, check=True, stdout=None if os.environ.get("BLENDER_LOG") else subprocess.DEVNULL)
        print(out.relative_to(HERE))


if __name__ == '__main__':
    main()
