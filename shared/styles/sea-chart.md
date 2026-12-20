# Sea chart

**Layer kind**: whole sheet, land and sea from one elevation model (VectorCraft finish)
**First used**: sky-islands-finish (2026-12-20)

## Recipe
1. Use it when the map calls some ground a sea. The sheet must look like a chart of that sea, so the look carries the metaphor.
2. Draw the sea floor as nested sheets, deep to shoal, each a step paler: `#A5C8DA` to `#DCEAED`. Smooth the elevation first (2.2 cells of 2 pt). Give each sheet a shadow of 1.2, 1.6 pt at 9%.
3. Draw the real sea darker (`#9CBFD4`) and cut it down in three steps from its coast, with two waterlines inside it and its name on it. The reader must see which water is real.
4. Keep the mainland quiet: cream `#EAE6D7` with two faint higher tiers and a thin gray coast.
5. Make the islands the strongest objects: four greens by height, a three-step shadow, an inked shore that is thicker at the lower right, and three waterlines around them that fade outward.
6. Scatter small tree symbols on the islands on a jittered grid: below 2,300 m a round oak, light (`#7A9560`, 75%); above it a conifer with two tiers of boughs, 1.55 times as tall and dark (`#24402B`).
7. Draw a compass rose in the real sea and run 16 rhumb lines from it, white at 50%, under the land. They replace the graticule.
8. Letter the title in Big Caslon with a paper outline and a soft offset shadow. Set region and sea names in spaced Baskerville Italic on curves.
9. Cover everything with the paper texture, Soft Light, strength 7.5.

## Quiet variant
Leave out the tree symbols, the key and the inner shadows of the island tiers. Put the real hillshade of the islands on the flat tiers instead: a page-sized image with its median at middle gray, clear outside the islands, in Soft Light at 100%. Use it when true terrain and restraint matter more than explanation.

## Draw order
Sea floor, real sea, rhumb lines, waterlines, mainland, state lines, islands, trees, inked shore, cities, furniture, type, paper.

## Notes
- The first try had the real sea at `#8DB5CE` with steps of 8 to 10%. Type on it could not be read, and the paper texture looked like leather.
- Rhumb lines must be above the real sea. Below it they stop at the coast, away from the rose.
- A locator in the color of the real sea disappears. Cut it from the mainland cream.
- Plain triangles for the pines, the size and nearly the tone of the oaks, could not be told from them. The two symbols must differ in shape, size and tone.
- Check each name against the islands and the other names: a state name crossed a range name, and the name of the real sea ran onto an island.
- Body text on the sea takes no halo. A halo at 8 pt gave each letter a doubled, soft look. Use Medium weight in a dark ink (`#1B3654`), and stop the state lines, the border and the rhumb lines at the edge of the text block.
- The trees are decoration. They show the idea of two forest zones by height, not mapped vegetation.
- No plants in the corners, no display face: this sheet takes its manner from charts, not from the [Illustrated](illustrated.md) posters. The paper, the stepped shadows and the pen-line shore come from there.
- Big Caslon and Baskerville come with macOS.
- Code: `projects/sky-islands-finish/main.py`.

## History
- 2026-12-20: created (sky-islands-finish)
