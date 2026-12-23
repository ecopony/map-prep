"""Map 8 with the land, the wall and the water as a 3D model, rendered in Blender.

    uv run uphill_3d.py --test soft rings sections metal
    uv run uphill_3d.py [--mix] [--style metal] [--ppi 100] [--samples 64] [--draft]
                        [--look tan] [--reuse] [--print FOLDER]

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
from PIL import Image, ImageDraw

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


def tinted(path, folder):
    """The render with its black shadow in the shadow color of the sheet."""
    image = np.array(Image.open(path))
    shade = (image[..., :3].max(-1) < 10) & (image[..., 3] < 255)
    color = uphill.COLORS['Shadow']
    image[shade, :3] = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    out = Path(folder) / 'tinted.png'
    Image.fromarray(image).save(out)
    return out


def render(name, ppi, samples, mix, styles, crop=None):
    """styles: {name in uphill_scene.STYLES: image to write}. crop: only this part of the page."""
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
                'joint': '#7FBBD2', 'crop': crop, 'pipes': [[int(p.number), p.water_af / 1e6 * uphill.MAF]
                                       for p in plants.itertuples()],
                'light': MIX_LIGHT if mix else LIGHT, 'samples': samples, 'ppi': ppi,
                'styles': {k: str(v) for k, v in styles.items()},
                'blend': None if crop else str(OUT / f'{name}.blend')}
        (Path(folder) / 'spec.json').write_text(json.dumps(spec))
        run = subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1',
                              '--python', str(uphill.HERE / 'uphill_scene.py'), '--',
                              str(Path(folder) / 'spec.json')], capture_output=True, text=True)
        if run.returncode:
            raise SystemExit((run.stdout + run.stderr)[-3000:])
        print('\n'.join(x for x in run.stdout.splitlines() if 'GPU' in x or 'Time' in x)[-300:])

    if mix:
        for path in styles.values():
            screen_shadow(path)


def test(path, styles, ppi, samples, crop=(190, 640, 730, 1130)):
    """One part of the page in each style, side by side on the relief, with no labels."""
    with tempfile.TemporaryDirectory() as folder:
        files = {s: Path(folder) / f'{s}.png' for s in styles}
        render('test', ppi, samples, True, files, crop)
        uphill.ground_picture(Path(folder) / 'land.jpg')
        land = Image.open(Path(folder) / 'land.jpg')
        k = land.width / uphill.W
        parts = [Image.open(f).convert('RGBA') for f in files.values()]
        w, h = parts[0].size
        land = land.crop([round(v * k) for v in crop]).resize((w, h)).convert('RGBA')
        sheet = Image.new('RGB', (2 * w + 8, (len(parts) + 1) // 2 * (h + 8) - 8), 'white')
        for i, part in enumerate(parts):
            sheet.paste(Image.alpha_composite(land, part).convert('RGB'),
                        (i % 2 * (w + 8), i // 2 * (h + 8)))
            ImageDraw.Draw(sheet).text((i % 2 * (w + 8) + 24, i // 2 * (h + 8) + 18),
                                       f'{i + 1}  {styles[i]}', 'white', font_size=34)
        sheet.save(path)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--ppi', type=int, default=300)
    ap.add_argument('--samples', type=int, default=128)
    ap.add_argument('--draft', action='store_true')
    ap.add_argument('--print', dest='folder', type=Path, help='write the print files here')
    ap.add_argument('--mix', action='store_true', help='only the blue parts from Blender')
    ap.add_argument('--style', default='satin', help='the look of the pipe; see STYLES')
    ap.add_argument('--test', nargs='+', metavar='STYLE',
                    help='fast: one part of the page in these styles, to output/uphill-test.png')
    ap.add_argument('--look', default='charcoal', choices=uphill.LOOKS, help='with --mix')
    ap.add_argument('--reuse', action='store_true', help='draw with the last render, no Blender')
    args = ap.parse_args()
    if args.test:
        test(OUT / 'uphill-test.png', args.test, 130, 16)
        raise SystemExit
    name = 'uphill-mix' if args.mix else 'uphill-3d'
    picture = OUT / f'{name}-render.png'
    if not args.reuse:
        render(name, args.ppi, args.samples, args.mix, {args.style: picture})
    if args.mix and args.look != 'charcoal':
        uphill.use(args.look)
        name += f'-{args.look}'
    if not args.draft:
        stem = OUT / f'{name}-illustrated'
        if args.mix:
            with tempfile.TemporaryDirectory() as folder:
                uphill.draw(stem, model=tinted(picture, folder), flag=True)
        else:
            uphill.draw(stem, scene=picture)
        if args.folder:
            cli = os.environ.get('VECTORCRAFT_CLI') or DEFAULT_CLI
            for kind in ('png', 'pdf'):
                subprocess.run([cli, 'run', '--in', f'{stem}.vectorcraft', '--export',
                                str(args.folder.expanduser() / f'{name}-print.{kind}'),
                                '--ppi', '300'], check=True)
