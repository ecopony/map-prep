"""Finish the Water in the West maps in VectorCraft.

    uv run main.py [--style cut-paper | illustrated | relief]
                   [water-balance | rainfall | cadillac | rivers | reservoirs | reservoirs-owner | rivers-ornament | reservoirs-ornament ...]

With no arguments it draws every map in every style that has it (relief: water-balance
only, and it needs Blender). Reads rainfall.gpkg, made by projects/rainfall, and for the
rivers and reservoirs sheets rivers.gpkg and reclamation.gpkg, made by projects/rivers
and projects/reclamation. Overwrites the files in output/, so
save hand edits under another name.
"""
import argparse
from pathlib import Path

import cut_paper
import illustrated
import relief
import reservoirs
import rivers
from sheets import MAPS

STYLES = {'cut-paper': cut_paper.draw, 'illustrated': illustrated.draw, 'relief': relief.draw}
ONLY = {'relief': relief.ONLY}  # styles that do not have every map
# Sheets with their own drawing code, by style.
OWN = {'rivers': rivers.DRAW, 'reservoirs': reservoirs.DRAW,
       'reservoirs-owner': reservoirs.DRAW,
       'rivers-ornament': {'illustrated': rivers.DRAW['illustrated']},
       'reservoirs-ornament': reservoirs.DRAW}

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('maps', nargs='*', metavar='map', help=', '.join(MAPS))
    ap.add_argument('--style', choices=STYLES, help='default: all')
    ap.add_argument('--out', type=Path, default=Path(__file__).resolve().parent / 'output')
    args = ap.parse_args()
    unknown = set(args.maps) - set(MAPS)
    if unknown:
        ap.error(f"unknown map: {', '.join(sorted(unknown))}")
    args.out.mkdir(parents=True, exist_ok=True)
    for style in [args.style] if args.style else STYLES:
        for slug in args.maps or MAPS:
            draw = OWN[slug].get(style) if slug in OWN else STYLES[style]
            if not draw or slug not in ONLY.get(style, MAPS):
                if args.style:
                    ap.error(f'no {style} style for {slug}')
                continue
            draw(slug, args.out / f'{slug}-{style}')
            print(f'{slug}-{style}')
