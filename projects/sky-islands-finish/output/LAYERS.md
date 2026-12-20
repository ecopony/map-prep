# sky-islands-finish — layer documentation

**Map**: The Sky Islands
**Script**: `main.py` (branch `sky-islands-rustgis`, 2026-12-20)
**Overview**: A finished sheet, not map layers. The script reads the layers of [sky-islands](../../sky-islands/output/LAYERS.md) and draws the sheet again in VectorCraft as an illustrated sea chart. It uses no ArcGIS Pro or RustGIS project, so labels, symbols and layout come from `main.py`. The result is a PNG preview (tracked) and an editable `.vectorcraft` file (ignored by git; run the script to make it again). The script reads `SKY_ISLANDS_DIR`, by default `~/geospatial-resources/sky-islands/output`.

## the-sky-islands-chart.png
- **Role**: The Sky Islands in the [sea-chart style](../../../shared/styles/sea-chart.md), 34 x 22 in, twice the finished 17 x 11 in sheet.
- **Source**: `sky-islands.gpkg`: `islands`, `other_land`, `ocean`, `states`, `border`, `cities`, `countries`; `dem_cop90_aea.tif` for the sea floor, the height tiers and the tree symbols.
- **Processing**: Layers go from EPSG:4326 to the project Albers and then to the page: 1:2,944,000, centre 109.981°W 31.043°N, north turned 56.1° to the left, the frame of the ArcGIS Pro and RustGIS sheets. The DEM is read at its 720 m overview onto a 2 pt page grid (kept in `cache/`), smoothed, and cut into levels with contourpy: sea floor above 350, 700, 1,000 and 1,300 m; islands above 2,000, 2,400 and 2,800 m; mainland above 2,100 and 2,600 m. Island and mainland outlines are the exact polygons of the geopackage, simplified to 0.2–0.3 pt.
- **Rationale**: Made 2026-12-20 after the RustGIS version, to give the sheet an illustrated finish that suits its idea. A review of the sheet found that the cream mainlands outweighed the islands, the islands had no sign of forest or height, the raster sea read as clouds, and the Gulf of California looked like the fictional sea. So the islands get tiers, trees, an inked shore and the strongest shadow; the mainland is quiet; the sea floor is stepped; the Gulf is darker and named. Island names stay off the sheet (brief, 2026-09-20). The sea floor and tiers are generalized for looks: do not measure from them. The tree symbols are decoration, set by height (pine above 2,300 m), not by mapped vegetation. "Gulf of California" and the key are new text; the caption and credits are those of the finished sheet.
- **Facts** *(measured 2026-12-20; `extract_facts.py` doesn't read PNGs)*: 5100x3300 px @ 150 ppi, RGB, about 15 MB. The paper texture is made for 150 ppi.

## the-sky-islands-quiet.png
- **Role**: The sea chart moved toward the restraint of the first sheet: no tree symbols and no key, and the real hillshade of the islands on flat green tiers. 34 x 22 in. A separate sheet; the sea chart is not changed.
- **Source**: As the sea chart, plus `hillshade_islands_z3_sheet.tif` (relief shading of the 143 islands only, 180 m).
- **Processing**: `main.py --style quiet`. `island_shade` samples the hillshade onto the page at 150 ppi, sets its median to middle gray and makes it clear outside the islands (kept in `cache/`); VectorCraft places it on the tiers in Soft Light, so the tier colors stay on average. The tiers have no drawn inner shadows here: the hillshade models the islands.
- **Rationale**: Made 2026-12-20 after a comparison of the versions with the first sheet. The sea chart explains more, but its trees and key are decoration and furniture that the first sheet did without, and its tiers are generalized where the first sheet had true terrain. This sheet keeps the hierarchy and the stepped sea of the chart and takes back the terrain. The subtitle and the name of the Gulf stay.
- **Facts** *(measured 2026-12-20)*: 5100x3300 px @ 150 ppi, RGB. The hillshade image is made for 150 ppi.

## the-sky-islands-relief.png
- **Role**: The same sheet with the land as a stacked-paper model rendered in Blender, a quick version. 34 x 22 in.
- **Source**: As above. No new data.
- **Processing**: `relief.py` puts a class on every 1 pt cell of the page: the real sea, five steps of sea floor, nine sheets of 200 m for the islands (3.4 pt thick, about nine times the true height) and three thin sheets for the mainland, at the tiers of the chart. The elevation is smoothed first (2 cells for the islands, 7 for the mainland, 4.5 for the sea floor). `projects/west-water-finish/relief_scene.py` renders the model in Blender 5.3 (Cycles, 128 samples, orthographic, straight down, sun from the upper left at 48 degrees) at page size. `main.py --style relief` places the image and draws the same lines, names and furniture on it as on the chart; the drawn shadows, waterlines, inked shore and tree symbols are left out. The render is kept in `cache/` and used again while the model does not change.
- **Rationale**: Made 2026-12-20 to see the sheet with real light and cast shadows. The view is straight down, not tilted as on the water-balance relief, so every name stays where the flat chart has it. The first model had raw elevation in 100 m sheets for islands and mainland alike; it was far too busy and the mainland outweighed the islands. Known limit: at full size the coast edges show small knobs from the 1 pt cells.
- **Facts** *(measured 2026-12-20)*: 5100x3300 px @ 150 ppi, RGB.

## the-sky-islands-engraved.png
- **Role**: The same sheet in the [engraved-chart style](../../../shared/styles/engraved-chart.md): flat color and pen lines, with no shadows and no paper texture. 34 x 22 in.
- **Source**: As above. No new data.
- **Processing**: `main.py --style engraved` (`draw_engraved`). Water lines are cut to the sea-floor levels of the chart; hachures follow the gradient of the DEM on a 1 pt page grid, smoothed by 1.6 cells; the island tints are the chart tiers without shadows.
- **Rationale**: Made 2026-12-20 as a second vector version in a different manner from the cut-paper chart. The hachures are generalized slope strokes for looks: do not read slope or aspect from them.
- **Facts** *(measured 2026-12-20)*: 5100x3300 px @ 150 ppi, RGB.
