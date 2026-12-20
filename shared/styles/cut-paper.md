# Cut paper

**Layer kind**: whole sheet, classed polygon bands (VectorCraft finish)
**First used**: west-water-finish (2026-12-17)

## Recipe
1. Keep the finished map's classes, palette, text and layout. Leave out the terrain shading.
2. Use the colors as they look on the finished export if shading darkened them there. The pure class colors can be too bright when flat.
3. Nest the bands: each sheet holds its own class and every wetter one. Round the corners 2.2 pt and drop patches under 20 sq pt.
4. Give each sheet a flat shadow: 1.6, 2.2 pt, Multiply, 24%. Give the country one of 4, 5 pt at 28%.
5. Draw the water as halftone dots that shrink to nothing 30 pt from the coast.
6. Give every label a halo. A light label takes the color of the band it sits on; a dark label takes cream.

## Draw order
Sea, dots, neighbors, bands from driest to wettest, state lines, lakes, coast, meridian, cities, type.

## Notes
- Coast rings were tried first and were distracting. Dots with a longer reach were too much.
- The flat color makes the labels easier to read than they were over relief.
- Code: `projects/west-water-finish/cut_paper.py`.

## History
- 2026-12-17: created (west-water-finish)
- 2026-12-20: used for a sheet with no bands, Rivers by Discharge (`projects/west-water-finish/rivers.py`): one land sheet, rivers cut in with an edge shadow, no hillshade
