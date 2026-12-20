# Engraved chart

**Layer kind**: whole sheet, land and sea from one elevation model (VectorCraft finish)
**First used**: sky-islands-finish (2026-12-20)

## Recipe
1. Flat color and pen lines only: no shadows, no blend modes, no paper texture. Form comes from the lines.
2. Sea `#E3ECEC`, real sea `#CFDFE4`, mainland `#F1EBD8`, islands in four flat greens `#DDE5C4` to `#A3BC82`, ink `#22405F`.
3. Draw the water as horizontal lines with a slight wave, 3 pt apart. The deepest floor takes every line, the next every second, then every third and sixth; the shoals stay open. Opacity 50 down to 32%. The real sea takes every line in a darker blue.
4. Put four waterlines around the islands (2.2 to 11.4 pt, fading) and two along the mainland coast.
5. Draw hachures on the islands: short strokes down the slope on a jittered 2.5 pt grid, longer where it is steeper, none where the slope is under 22 m for each point. Strokes on slopes that face the lower right are twice as heavy (0.85 against 0.42 pt), as if lit from the upper left.
6. Keep the mainland to an edge tint, two form lines and a thin coast.
7. Ink rhumb lines from the rose at 55%, cut at the land.
8. Title in Big Caslon without outline or shadow. Close the sheet with a double neatline 30 pt inside the edge, on a paper margin.

## Draw order
Sea and water lines, rhumb lines, waterlines, mainland, state lines, islands with tints, hachures and shore, cities, furniture, type, margin and neatline.

## Notes
- Do not cut a clear box in the water lines behind text. It shows as a box. Give the text a halo in the sea color.
- With a slope limit of 55 only the summits had hachures; 22 covers the flanks.
- Rings along a coarse land shape go around specks of high ground. Drop pieces under 60 sq pt first.
- Keep credits 18 pt higher than on the sea-chart sheet, or the neatline cuts them.
- Code: `projects/sky-islands-finish/main.py`, `draw_engraved`.

## History
- 2026-12-20: created (sky-islands-finish)
