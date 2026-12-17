# west-water-finish — layer documentation

**Map**: Water in the American West, Act I: Where the Rain Falls, No Place to Inhabit at All, Water Surplus and Deficit
**Script**: `main.py` (branch `vectorcraft-finish`, 2026-12-17)
**Overview**: Finished sheets, not map layers. The script reads the layers of [rainfall](../../rainfall/output/LAYERS.md) and draws each sheet again in VectorCraft, in two styles: cut paper and illustrated. It uses no ArcGIS Pro or RustGIS project, so labels, symbols and layout come from `sheets.py`. Each sheet is a PNG preview (tracked) and an editable `.vectorcraft` file (ignored by git; run the script to make it again).

## {water-balance,rainfall,cadillac}-cut-paper.png
- **Role**: The three sheets in the [cut-paper style](../../../shared/styles/cut-paper.md), 22 x 17 in.
- **Source**: `rainfall.gpkg`: `water_balance_classes`, `rainfall_classes_smooth`, `rainfall_classes_cadillac`, plus `us_states`, `surrounding_countries`, `lakes`, `populated_places`, `meridian_100_faded`.
- **Processing**: EPSG:5070; shared edges simplified together (`coverage_simplify`, 1500 m); `sheets.py` `geometry` rounds and nests the bands and keeps the exact classes in a strip along the coast; `mapprep/vectorcraft.py` `Drawing` draws them.
- **Rationale**: Made 2026-12-17 because the relief and woodland tint distracted from the data and made labels hard to read. A screen-print poster came first and was too stylized. Bands are generalized for looks, so do not measure from them: 99.88–99.94% of about 166,000 sample points fell in the same class as the source (measured on the first build, with the same drawing code).
- **Facts** *(measured 2026-12-17; `extract_facts.py` doesn't read PNGs)*: 3300x2550 px @ 150 ppi, RGB, 0.6–0.9 MB each

## {water-balance,rainfall,cadillac}-illustrated.png
- **Role**: The same sheets in the [illustrated style](../../../shared/styles/illustrated.md), 22 x 17 in.
- **Source**: As above.
- **Processing**: Same geometry as the cut-paper sheets. `illustrated.py` adds the inked coast, lettering and paper texture; `plants.py` draws the plants.
- **Rationale**: Made 2026-12-17 to push cut paper toward illustration without going as far as the poster. Plants are decoration, not data: yucca and ferns for rainfall, ocotillo, prickly pear and corn for cadillac (Reisner's 20-inch line is about farms), agave, prickly pear and cattails for water balance. Saguaros were dropped: they do not grow in northeastern Mexico, where the plants stand. The rainfall sheet has quieter bands than the cut-paper one.
- **Facts** *(measured 2026-12-17)*: 3300x2550 px @ 150 ppi, RGB, 6.2–6.6 MB each. The texture is made for 150 ppi.
