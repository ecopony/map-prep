# arcade-fruit — layer documentation

**Map**: The Fruit of Pac-Man, a new version of the ArcGIS Pro map of October 2024
**Script**: `main.py` (branch `arcade-fruit`, 2026-12-21)
**Overview**: A finished sheet, not map layers. The script draws the lower 48 states as an arcade maze in VectorCraft. The crop areas are the ones that [cropland](../../cropland/output/LAYERS.md) calculated for the 2024 map. The PNG preview is tracked; the editable `.vectorcraft` file is ignored by git, so run the script to make it again.

## arcade-fruit.png
- **Role**: One fruit on the state with the most land in that crop, and the top three states for each crop.
- **Source**: States from Natural Earth 50m (`ne.us_states`). Hectares copied from the published 2024 map (USDA Cropland Data Layer 2023, "CDL"); the raster and CSV are not on this machine.
- **Processing**: EPSG:5070; islands dropped; `coverage_simplify` at 45 km, so neighbors keep one shared border; border points moved by hand (`NUDGES`); each state inset for its wall (thinner in small states); pellets spaced along the shared borders, and left out where a lane is too thin or crowded. Sprites and letters are pixel squares from `pixels.py`. The glow is a live Outer Glow effect.
- **Rationale**:
  - Made 2026-12-21 to see what VectorCraft adds. The 2024 map used the Project Linework "1981" states; that layer is not on this machine, so Natural Earth is simplified instead.
  - `NUDGES` makes the Oklahoma panhandle taller. At true size its walls closed and Texas got a double row of pellets. It also clears knots at Maryland, Delaware and the Upper Peninsula.
  - A version with one colored pellet per 5,000 ha was made and rejected (Ed, 2026-12-21). It is in the first commit of the branch.
  - Fruit are own drawings, and the characters of the game are left out, as in 2024. Scan lines are upright because the arcade screen was turned on its side.
- **Caution** *(checked 2026-12-21 against the NASS 2023 summaries: Citrus Fruits, Noncitrus Fruits and Nuts, Vegetables)*. Survey acres are bearing (tree fruit) or planted (strawberries, honeydew), converted to hectares here:

  | Crop | CDL leader (ha) | Survey (ha) | Same leader? |
  | --- | --- | --- | --- |
  | Apples | Washington 120,726 | Washington 70,000; New York 17,800; Michigan 15,000 | yes, but New York is second |
  | Oranges | Florida 258,426 | Florida 112,600; California 55,000; Texas 2,400 | yes; CDL has only 5,194 for California |
  | Cherries | Michigan 34,831 | Washington 15,800 sweet; California 15,000 sweet; Michigan 10,700 tart | no; Michigan's sweet and Washington's tart acres are not published |
  | Strawberries | California 4,782 | California 17,400; Florida 5,700 | yes |
  | Honeydew | California 1,294 | California 3,400, the only state listed | yes |

  Class 213 is honeydew only; cantaloupe (209) and watermelon (48) are separate, so the heading says Honeydew. Oranges are class 212, and Citrus (72) is separate.
- **Facts** *(measured 2026-12-21; `extract_facts.py` doesn't read PNGs)*: 3300x2550 px @ 150 ppi
