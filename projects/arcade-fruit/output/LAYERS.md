# arcade-fruit — layer documentation

**Map**: The Fruit of Pac-Man, a new version of the ArcGIS Pro map of October 2024
**Script**: `main.py` (branch `arcade-fruit`, 2026-12-21)
**Overview**: Finished sheets, not map layers, and both are drafts. The script draws the lower 48 states as an arcade maze in VectorCraft. The crop areas are the ones that [cropland](../../cropland/output/LAYERS.md) calculated for the 2024 map. Each sheet is a PNG preview (tracked) and an editable `.vectorcraft` file (ignored by git; run the script to make it again).

## arcade-fruit-maze.png
- **Role**: One fruit on the state with the most land in that crop, and the top three states for each crop.
- **Source**: States from Natural Earth 50m (`ne.us_states`). Hectares copied from the published 2024 map (USDA Cropland Data Layer 2023); the raster and CSV are not on this machine.
- **Processing**: EPSG:5070; islands dropped; `coverage_simplify` at 45 km, so neighbors keep one shared border; each state inset for its wall (thinner in small states); pellets spaced along the shared borders, and left out where a lane is too thin or crowded. Sprites and letters are pixel squares from `pixels.py`. The glow is a live Outer Glow effect.
- **Rationale**: Made 2026-12-21 to see what VectorCraft adds. The 2024 map used the Project Linework "1981" states; that layer is not on this machine, so Natural Earth is simplified instead. Fruit are own drawings, and the characters of the game are left out, as in 2024. Scan lines are upright because the arcade screen was turned on its side.
- **Caution**: Not checked: the cropland script counts one melon class (213, thought to be honeydew only) and one orange class (212); citrus has a class of its own, so California oranges can be too low.
- **Facts** *(measured 2026-12-21; `extract_facts.py` doesn't read PNGs)*: 3300x2550 px @ 150 ppi

## arcade-fruit-pellets.png
- **Role**: Test of pellets as data: the maze sheet plus one colored pellet per 5,000 ha, for apples in Washington (24) and oranges in Florida (52) only.
- **Source**: As above.
- **Processing**: As above; pellets on a 7.4 pt grid, nearest the fruit first, so filled area is proportional to hectares.
- **Rationale**: 2,000 ha per pellet was tried first: Florida needed 129 pellets and had no room. At 5,000 ha, melons (1,294 ha at most) and strawberries (4,782) get one pellet or none, so a full version needs another symbol for small crops. Pellet position in a state is decoration, not location.
- **Facts** *(measured 2026-12-21)*: 3300x2550 px @ 150 ppi
