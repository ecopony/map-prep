"""Map 8 with the land, the wall and the water as a 3D model, rendered in Blender.

    uv run uphill_3d.py [--mix] [--ppi 100] [--samples 64] [--draft] [--print FOLDER]

Run model.py of projects/central-arizona-project first. The labels, the panel and the numbers
are those of uphill.py. --mix takes only the wall, the water and their shadow from Blender, and
puts them on the relief and the rays of `uphill.py --flag`. --draft writes only the render, with no labels. The image and the
.blend file go to output/uphill-3d-render.png and output/uphill-3d.blend, or uphill-mix-... (not in git).
"""
import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

import uphill
from mapprep.vectorcraft import DEFAULT_CLI, Drawing

OUT = uphill.HERE / 'output'
BLENDER = os.environ.get('BLENDER') or '/Applications/Blender.app/Contents/MacOS/Blender'
LAND = '#434446'                       # lighter than the sheet, because slopes and shadows darken it
LIGHT = {'azimuth': 305, 'elevation': 42, 'soft': 8, 'sky': .28, 'front': 1.6, 'front_azimuth': 215}


def texture(path, ppi):
    """Rivers, lakes and borders on the flat page."""
    d = Drawing('Land', uphill.W, uphill.H, {**uphill.COLORS, 'Ground': LAND, 'River': '#6FA0B5',
                                              'Border': '#C4C5C7'})
    d.layer('Land')
    d.background('Ground')
    uphill.draw_land(d)
    d.save(path.with_suffix(''), ppi)


MIX_LIGHT = {**LIGHT, 'elevation': 60, 'soft': 11, 'sky': .35}   # a shorter shadow, so the land stays visible


def screen_shadow(path):
    """Blender gives the shadow for linear light; the page is mixed in screen colors."""
    image = np.array(Image.open(path))
    shade = image[..., :3].max(-1) < 10
    clear = 1 - image[..., 3] / 255
    image[..., 3] = np.where(shade, np.round(255 * (1 - clear ** (1 / 2.2))), image[..., 3])
    Image.fromarray(image).save(path)


def render(name, ppi, samples, mix):
    model = uphill.CAP / 'output/model.npz'
    if not model.exists() or str(np.load(model)['stamp']) != uphill.page.STAMP:
        raise SystemExit('model.npz is missing or for another page. Run model.py.')
    _, _, _, plants = uphill.build_wall()
    with tempfile.TemporaryDirectory() as folder:
        flat = Path(folder) / 'land.png'
        if not mix:
            texture(flat, max(ppi, 150))
        spec = {'mix': mix, 'model': str(model), 'texture': str(flat), 'width': uphill.W, 'height': uphill.H,
                'wall': uphill.COLORS['Wall'], 'water': uphill.COLORS['Water'], 'thick': 2.4,
                'glow': .25, 'pipes': [[int(p.number), p.water_af / 1e6 * uphill.MAF]
                                       for p in plants.itertuples()],
                'light': MIX_LIGHT if mix else LIGHT, 'samples': samples, 'ppi': ppi,
                'out': str(OUT / f'{name}-render.png'), 'blend': str(OUT / f'{name}.blend')}
        (Path(folder) / 'spec.json').write_text(json.dumps(spec))
        run = subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1',
                              '--python', str(uphill.HERE / 'uphill_scene.py'), '--',
                              str(Path(folder) / 'spec.json')], capture_output=True, text=True)
        if run.returncode:
            raise SystemExit((run.stdout + run.stderr)[-3000:])
        print('\n'.join(x for x in run.stdout.splitlines() if 'GPU' in x or 'Time' in x)[-300:])

    if mix:
        screen_shadow(spec['out'])


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--ppi', type=int, default=300)
    ap.add_argument('--samples', type=int, default=128)
    ap.add_argument('--draft', action='store_true')
    ap.add_argument('--print', dest='folder', type=Path, help='write the print files here')
    ap.add_argument('--mix', action='store_true', help='only the blue parts from Blender')
    args = ap.parse_args()
    name = 'uphill-mix' if args.mix else 'uphill-3d'
    render(name, args.ppi, args.samples, args.mix)
    if not args.draft:
        stem = OUT / f'{name}-illustrated'
        picture = OUT / f'{name}-render.png'
        if args.mix:
            uphill.draw(stem, model=picture, flag=True)
        else:
            uphill.draw(stem, scene=picture)
        if args.folder:
            cli = os.environ.get('VECTORCRAFT_CLI') or DEFAULT_CLI
            for kind in ('png', 'pdf'):
                subprocess.run([cli, 'run', '--in', f'{stem}.vectorcraft', '--export',
                                str(args.folder.expanduser() / f'{name}-print.{kind}'),
                                '--ppi', '300'], check=True)
