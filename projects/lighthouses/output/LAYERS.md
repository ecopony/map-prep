# lighthouses — layer documentation

**Map**: Lighthouses of Washington (brief: `mapmaking/projects/lighthouses-washington/brief.md`)
**Script**: `main.py`, `scene.py`, `lights.py`, `finish.py` (branch `lighthouses`, 2026-12-24)
**Overview**: A new version of the 2024 poster in `archive/lighthouses`. Each lighthouse is a lamp in Blender on the real terrain, so hills catch the light and throw shadows. A weak moon shows the land that no lamp reaches. VectorCraft adds the title, names, leaders and key. No map layers: the outputs are pictures.

Sources, outside the repo:
- Terrain and water mask: Copernicus GLO-90, in `~/geospatial-resources/copernicus-dem-90m/` (`tiles/`, `water/`), from `uv run main.py fetch`.
- Ground color: ESA WorldCover Sentinel-2 mosaic, 2021 v200 (CC BY 4.0), overview at 80 m, in `~/geospatial-resources/sentinel-2-worldcover-2021/`, from the same command.
- Lights: USCG Light List, Volume VI, 2025, in `~/geospatial-resources/lighthouses/`, copied by hand into `lights.py`. OpenStreetMap gives the 2 dark towers and the range of Gig Harbor.

## washington-night.png (not in git)
- **Role**: The rendered picture under the sheet.
- **Processing**: Terrain at 100 m in EPSG:26910, 3.2 times true height, low land smoothed. `scene.py` renders the lamps and the moon as 2 images. `grade()` adds them, times the color of the ground, and adds the glow at each lamp. The land is the satellite image (`ground_color()`: dark ground lifted, holes in snow filled); the water has one color, because the mosaic has no open sea.
- **Rationale**: Each glow ends at the nominal range of the light, so its size is data. Lamps stand 1.6 km above the ground in the model and their falloff is changed: a lamp at its true height leaves flat water black. The DEM includes trees, which made harsh noise in the lowland, so land below about 700 m is smoothed. A light that shows white and red in turn is 28% red. First values (height 4 times, a brighter moon, green-gray water) were rejected: hills too harsh, night too bright, lit water green. The first version had gray land; Ed asked for imagery (2026-12-24), so the lamps now show forest, fields, towns and snow. The light is a separate render, so this needed no new Blender run. Full color saturation made the forest too green, so it is 0.85. Water pieces under 3 km2 are left out because they made black specks.
- **Facts** *(2026-12-24)*: 3600x4800 px, RGB, 12.5 px to the km. No georeferencing; the lower left corner is 326000, 5044000 in EPSG:26910.

## lighthouses-of-washington.png
- **Role**: The finished sheet, 12 x 16 in, 150 ppi. `uv run finish.py --ppi 300` writes the full size to `~/geospatial-resources/lighthouses/output/`. The editable `.vectorcraft` file is next to each one and is not in git.
- **Rationale**: Portrait, because the lights are in a tall area; the 2024 sheet was landscape. Gill Sans in wide yellow capitals keeps the look of 2024. Names stand on dark ground with leaders, because text on lit land is not readable.
- **Facts** *(2026-12-24)*: 1800x2400 px.
