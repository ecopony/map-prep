# vintage-topo — layer documentation

**Map**: Nehalem Quadrangle, 1985, with Blender relief (brief: `mapmaking/projects/vintage-topo-nehalem/brief.md`). No ArcGIS Pro project; RustGIS is the finishing tool if a finish is wanted.
**Script**: `main.py` and `scene.py` (branch `vintage-topo-blender`, 2026-12-18; bold look on branch `vintage-topo-bold-relief`, 2026-12-20)
**Overview**: A scanned USGS sheet gets modern terrain. Blender (Cycles) renders light only on a white model of the whole sheet: flat paper at zero, the terrain inside the neatline at 2 times its true height, an orthographic camera straight down. The script multiplies that light onto the scan. There are 4 looks, and each is a full alternative, not a layer of the other. Sun (`uv run main.py nehalem`): `nehalem-relief.tif` is the finished image and `nehalem-shade.tif` is its light as a separate layer for a Multiply blend. Lamp (`uv run main.py nehalem --look lamp`): `nehalem-lamp.tif` and `nehalem-lamp-shade.tif`, the sheet as if a warm table lamp shines on it. Bold (`uv run main.py nehalem --look bold`): `nehalem-bold.tif` and `nehalem-bold-shade.tif`, the sun look with stronger relief and a warm sun. Lamp bold (`uv run main.py nehalem --look lamp-bold`): `nehalem-lamp-bold.tif` and `nehalem-lamp-bold-shade.tif`, the lamp look with stronger relief and a warmer, more level light. This project replaces the method of the 2024 map in `archive/vintage-topo` (ArcGIS Pro hillshade stack and Sky Model shadows); the archive stays as the record of that version.

Sources, both USGS and public domain, are downloaded to `input/` (not in git) with `uv run main.py fetch nehalem`:
- Scan: USGS Historical Topographic Map Collection, Nehalem OR 1985, 1:24,000, scan 280907 (`.../Maps/HistoricalTopo/GeoTIFF/OR/OR_Nehalem_280907_1985_24000_geo.tif`).
- DEM: USGS 3DEP 1/3 arc-second, tile n46w124 of 2026-11-09, EPSG:4269. Only the window for the sheet is read from the 502 MB tile.

## nehalem-relief.tif
- **Role**: The finished map: the 1985 sheet with shaded terrain and with shadows that the terrain throws on the margin.
- **Source**: The scan and the DEM above.
- **Processing**: `model()` warps the DEM to the grid of the scan at 2 scan pixels for each cell (cubic), sets the sea and all cells outside the neatline to zero, and scales heights by `EXAGGERATION` 2.0. The neatline is the 4 corners 45°37'30" to 45°45' N, 123°52'30" to 124°00' W in NAD27, put into the projection of the scan. `scene.py` makes one white surface (albedo 0.8, no gloss) and renders it at half the resolution of the scan, 256 samples, with a sun at azimuth 315, elevation 45, 8 degrees wide, and a white sky of 0.4. `render()` divides by the median of the flat cells, so open flat paper is 1.0. `tone()` keeps half of the gain above 1.0 on sunlit slopes. `composite()` multiplies in linear light.
- **Rationale**: The 2024 map had crisp margin shadows from 3 fixed shadow lengths, and the author's note in the post says so. A sun with an angular size makes a penumbra that grows with distance, so the shadows are sharp at the neatline and soft at their far edge. Sky light makes valleys darker, which replaces the stack of blurred hillshades for ambient occlusion. Sun and sky together put 1.0 on flat ground (learned on the west-water relief sheet), so paper, sea and margin text keep the scan colors. Blender renders light only, not the scan as a texture: the scan stays at full resolution and the type is not filtered. The DEM is warped to the scan, not the scan to the DEM, for the same reason. Scan 280907 was chosen over 280908 because it has the "JUN 19 1995" archive stamp of the 2024 map. 1 m lidar was not used: it covers only the eastern part of the sheet. First values for height (2 times) and sun width (8 degrees) came from a synthetic test and looked correct on the real data; they were not tuned further.
- **Defect found and corrected (2026-12-18)**: The first run showed false relief in the sea. The DEM window went 210 columns past the west edge of the tile; the read does not fill cells outside the tile, so the data moved about 1.5 km west and the georeferencing did not. `fetch()` now limits the window to the tile.
- **Facts** *(extracted 2026-12-18)*: Lambert Conformal Conic on NAD27, no EPSG code (`+proj=lcc +lat_0=45.625 +lon_0=-123.938 +lat_1=33 +lat_2=45 +datum=NAD27 +units=m`, the projection of the scan), 6592x8058 px @ 2.032 units, bounds (-6578.7694, -1779.1062, 6816.1746, 14594.7498), uint8, nodata=None, overviews none, deflate, 66.9 MB

## nehalem-shade.tif
- **Role**: The light alone, as one gray band. Put it over the original scan with a Multiply blend to get the relief image in a GIS, with control of the opacity.
- **Source**: The same render as `nehalem-relief.tif`.
- **Processing**: The toned light, limited to 1.0 and encoded with the sRGB curve, so a Multiply blend on display values is close to the multiplication in linear light.
- **Rationale**: RustGIS is the finishing tool, and a separate shade layer lets the strength change there without a new render. Limit: a Multiply blend cannot make a pixel lighter, so the gain on sunlit slopes is not in this layer. Use `nehalem-relief.tif` if that gain is wanted.
- **Facts** *(extracted 2026-12-18)*: same projection and grid as `nehalem-relief.tif`, 6592x8058 px @ 2.032 units, bounds (-6578.7694, -1779.1062, 6816.1746, 14594.7498), uint8, nodata=None, overviews none, deflate, 4.4 MB

## nehalem-relief.png
- **Role**: Preview of `nehalem-relief.tif` for git and for the brief. Not a layer.
- **Processing**: The relief image made smaller (Lanczos) to a height of 1600 px.
- **Facts** *(2026-12-18)*: 1309x1600 px, RGB, 3.0 MB. No georeferencing.

## nehalem-lamp.tif
- **Role**: A second finished map: the sheet as if a warm table lamp, outside the frame at the top left, shines on it. An alternative to `nehalem-relief.tif`.
- **Source**: The same scan, DEM and model as `nehalem-relief.tif`.
- **Processing**: `lamp_light()` in `scene.py` puts a spot light at 0.15 sheet widths left of the sheet, 0.10 above its top edge and 1.6 sheet widths high, aimed at the center, with a cone of 120 degrees and a radius of 0.03 sheet widths. Its color is linear RGB (1.0, 0.80, 0.58). The room is a weak cool light from all directions, (0.6, 0.75, 1.0) at 0.18 of the lamp light on the nearest paper. `render()` makes the 99th percentile of the brightness on flat paper 1.0. `tone()` works on brightness, so the color of the light stays. The composite multiplies RGB light onto the scan.
- **Rationale**: Requested 2026-12-18: a warm table light that makes the shadows, with no lamp in the picture. Three things make light read as a lamp and not as the sun: the paper is brighter near the lamp, the shadows point away from it and get longer with distance, and the lamp is warm against a cool room. Thus this look gives up the rule of the sun look that flat paper keeps the scan colors. First values (height 1.2, cone 100, color (1.0, 0.72, 0.44), room 0.12) were rejected: the far corner was too dark to read the margin text and the paper was too orange. The colors are set by eye, not from a color temperature.
- **Facts** *(extracted 2026-12-18)*: same projection and grid as `nehalem-relief.tif`, 6592x8058 px @ 2.032 units, bounds (-6578.7694, -1779.1062, 6816.1746, 14594.7498), uint8, nodata=None, overviews none, deflate, 71.7 MB

## nehalem-lamp-shade.tif
- **Role**: The lamp light alone, as 3 color bands. Put it over the original scan with a Multiply blend.
- **Source**: The same render as `nehalem-lamp.tif`.
- **Processing**: The toned light, limited to 1.0 for each band and encoded with the sRGB curve.
- **Rationale**: The same purpose as `nehalem-shade.tif`. It has 3 bands because the lamp light has color. The same limit applies: no gain above 1.0.
- **Facts** *(extracted 2026-12-18)*: same projection and grid as `nehalem-relief.tif`, 6592x8058 px @ 2.032 units, bounds (-6578.7694, -1779.1062, 6816.1746, 14594.7498), uint8, nodata=None, overviews none, deflate, 16.3 MB

## nehalem-lamp.png
- **Role**: Preview of `nehalem-lamp.tif` for git and for the brief. Not a layer.
- **Facts** *(2026-12-18)*: 1309x1600 px, RGB, 3.0 MB. No georeferencing.

## nehalem-bold.tif
- **Role**: A third finished map: the sun look with stronger relief, warm light on the lit slopes and cool shade. An alternative to `nehalem-relief.tif`.
- **Source**: The same scan and DEM as `nehalem-relief.tif`.
- **Processing**: The `bold` entry of `LOOKS` in `main.py`. Against the sun look: terrain at 2.5 times its true height (2.0), sun elevation 40 degrees (45), sun 15 degrees wide (8), sky 0.3 (0.4), and `highlight` 1.0 (0.5), so lit slopes keep their full gain. The sun has the color (1.0, 0.95, 0.85). `sun_light()` in `scene.py` gives the sky the opposite color, `(1 - (1 - sky) * sun) / sky` for each band, so sun and sky together are white on flat ground. `render()` divides each band by its own median on flat cells. A look can now carry its own `exaggeration`, `shadow` and `highlight`; the sun and lamp looks do not, and their results did not change.
- **Rationale**: Requested 2026-12-20, after a look at the vintage relief prints of Muir Way: can their methods make this map better? The pipeline already had their method (path-traced light, orthographic camera, soft sun, multiply on the scan). The difference was strength: on the sun look, shade on the hills was mild and the light was gray. Seven variants were compared at a quarter of the resolution. Rejected: sun 35 degrees with 3 times height and color (1.0, 0.90, 0.72), because the margin shadow was a strong blue and cast shadows covered type on the north slopes of the map; sun 30 degrees with 4 times height, because the margin shadow reached the archive stamp; a sun 20 degrees wide, because the margin shadow lost its edge and the sheet looked less like an object; sun 45 degrees with 3 times height and sky 0.25, because the margin shadow was too dark. The values here were the middle of those. The measured light on flat paper is 1.00 in all 3 bands, so paper, sea and margin keep the scan colors. Values set by eye on previews; no print test.
- **Facts** *(extracted 2026-12-20)*: same projection and grid as `nehalem-relief.tif`, 6592x8058 px @ 2.032 units, bounds (-6578.7694, -1779.1062, 6816.1746, 14594.7498), uint8, nodata=None, overviews none, deflate, 67.6 MB

## nehalem-bold-shade.tif
- **Role**: The light of the bold look alone, as 3 color bands. Put it over the original scan with a Multiply blend.
- **Source**: The same render as `nehalem-bold.tif`.
- **Processing**: The toned light, limited to 1.0 for each band and encoded with the sRGB curve.
- **Rationale**: The same purpose as `nehalem-shade.tif`. It has 3 bands because the light has color. The limit matters more here: this look gets much of its effect from the gain on lit slopes, and a Multiply blend cannot show it. Use `nehalem-bold.tif` for the full look.
- **Facts** *(extracted 2026-12-20)*: same projection and grid as `nehalem-relief.tif`, 6592x8058 px @ 2.032 units, bounds (-6578.7694, -1779.1062, 6816.1746, 14594.7498), uint8, nodata=None, overviews none, deflate, 10.7 MB

## nehalem-bold.png
- **Role**: Preview of `nehalem-bold.tif` for git and for the brief. Not a layer.
- **Facts** *(2026-12-20)*: 1309x1600 px, RGB, 3.1 MB. No georeferencing.

## nehalem-lamp-bold.tif
- **Role**: A fourth finished map: the lamp look with stronger relief and a warmer, brighter light. An alternative to `nehalem-lamp.tif`.
- **Source**: The same scan and DEM as `nehalem-relief.tif`.
- **Processing**: The `lamp-bold` entry of `LOOKS` in `main.py`. Against the lamp look: terrain at 3 times its true height (2.0), `highlight` 1.0 (0.5), the lamp at 0.30 sheet widths left of the sheet, 0.20 above its top edge and 2.2 sheet widths high (0.15, 0.10, 1.6), color (1.0, 0.76, 0.50) in linear RGB (1.0, 0.80, 0.58), room 0.16 (0.18), and `white` 90 (99): the 90th percentile of the brightness on flat paper is 1.0, so the paper nearest to the lamp goes a little past white.
- **Rationale**: Requested 2026-12-20: a warm lamp version of the sheet, after the bold look and after a trial of the 1927 Mount Hood sheet that was not wanted. Six variants were compared at a quarter of the resolution. The stronger relief values alone were not sufficient: on the lamp look the far corner gets 0.45 of the light near the lamp, and the hills in the south-east stayed dull. A lower lamp (height 1.1) made it worse, 0.31, and was rejected. A higher lamp that is farther out gives 0.64 on the far corner, and the falloff still shows that the light is a lamp. With the higher lamp the light is steeper, so the terrain went from 2.5 to 3 times to keep the shade. Values set by eye on previews; no print test.
- **Facts** *(extracted 2026-12-20)*: same projection and grid as `nehalem-relief.tif`, 6592x8058 px @ 2.032 units, bounds (-6578.7694, -1779.1062, 6816.1746, 14594.7498), uint8, nodata=None, overviews none, deflate, 72.8 MB

## nehalem-lamp-bold-shade.tif
- **Role**: The light of the lamp bold look alone, as 3 color bands. Put it over the original scan with a Multiply blend.
- **Source**: The same render as `nehalem-lamp-bold.tif`.
- **Processing**: The toned light, limited to 1.0 for each band and encoded with the sRGB curve.
- **Rationale**: The same purpose and limit as `nehalem-bold-shade.tif`: no gain above 1.0, so the bright paper near the lamp and the lit slopes are flatter than in `nehalem-lamp-bold.tif`.
- **Facts** *(extracted 2026-12-20)*: same projection and grid as `nehalem-relief.tif`, 6592x8058 px @ 2.032 units, bounds (-6578.7694, -1779.1062, 6816.1746, 14594.7498), uint8, nodata=None, overviews none, deflate, 17.8 MB

## nehalem-lamp-bold.png
- **Role**: Preview of `nehalem-lamp-bold.tif` for git and for the brief. Not a layer.
- **Facts** *(2026-12-20)*: 1309x1600 px, RGB, 3.1 MB. No georeferencing.

## Notes for reuse
- A new look is one more entry in `LOOKS` in `main.py`. For a sun look, `sun_color`, `exaggeration`, `shadow` and `highlight` are optional. To move the lamp, change `at`; a lower lamp gives more falloff and longer shadows.
- A second sheet is one more entry in `SHEETS`: the scan address, the DEM tile address, the neatline corners and the datum of the sheet. The 1891 Ashland sheet is the other map of the 2024 work.
- The scans are in a custom projection for each sheet. Do not expect an EPSG code.
- A render of the full sheet takes about 2.5 minutes on this Mac (Metal GPU). `cache/` holds the height grid and the light; it is not in git.
- macOS: the project uses `rasterio`, which brings its own GDAL. It does not import `mapprep`.
