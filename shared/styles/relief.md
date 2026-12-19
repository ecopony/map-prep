# Relief

**Layer kind**: whole sheet, classed polygon bands as a 3D model (Blender render, VectorCraft finish)
**First used**: west-water-finish, water-balance sheet (2026-12-18)

## Recipe
1. Start from [Illustrated](illustrated.md): same paper, lettering, notes, key, plants and texture.
2. Make the bands a solid model. The height of a band is its value, not terrain. The lowest band is a thin sheet (10 units); each band stands at its class midpoint, and the open classes at a fixed value. Scale 0.6 pt for each inch.
3. Build the model from the same rounded, nested band shapes that the flat styles draw, at 0.5 pt for each cell, so coast and band edges agree with the vector work.
4. Render it in Blender (Cycles), orthographic, from the south, tilted 58 degrees from the horizon, the size of the page, on a transparent ground that catches shadows.
5. Light it from the upper left: sun at 52 degrees, sky fill 0.48. Sun and sky together put 1.0 on a flat top and the view transform is Standard, so flat tops keep the band colors.
6. Put the vector work on the model with the camera's projection: page y = H/2 + (y - anchor) sin(tilt) - z cos(tilt). State lines, meridian, cities and lakes on the land take the height of the surface; neighbors, sea dots and the Great Lakes stay at ground level, below the model.
7. No inked coast and no drawn shadows: the walls and the cast shadows do that work.
8. Add one note that says what height means, and move the notes up to keep them clear of the plants.

## Draw order
Sea and dots, neighbors and ground-level lakes, plants, the model image, lines and lakes on the land, cities, type, paper.

## Notes
- A zero-level table with the deficit cut into it (a pit) was tried first. From the south the table hides the floor along the southern edge: San Diego, Los Angeles and the Arizona border disappeared. Do not use it for a country that is driest in the south.
- Tilt 52 squeezed the country to 79% of its height and looked wrong; 58 gives 85%.
- Sun at 40 degrees put Lake Michigan in black shadow.
- Sun strength in Cycles is divided by pi for a diffuse surface; without that factor the render is dark.
- AgX and Filmic desaturate the band colors. Use Standard.
- Known limits: coast walls show fine vertical ribs (the cell staircase; smooth shading does not remove them). Vector lines are not hidden behind higher land. Lake Erie and Lake Ontario are partly covered by the land in front of them.
- Code: `projects/west-water-finish/relief.py` and `relief_scene.py`.

## History
- 2026-12-18: created (west-water-finish)
