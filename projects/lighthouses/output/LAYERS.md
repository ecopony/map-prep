# lighthouses — layer documentation

**Map**: Lighthouses of Washington (brief: `mapmaking/projects/lighthouses-washington/brief.md`)
**Script**: `main.py`, `scene.py`, `lights.py`, `finish.py` (branch `lighthouses`, 2026-12-24). Two looks: glow (default) and `--look beams`.
**Overview**: A new version of the 2024 poster in `archive/lighthouses`. Each lighthouse is a lamp in Blender on the real terrain, so hills catch the light and throw shadows. A weak moon shows the land that no lamp reaches. VectorCraft adds the title, names, leaders and key. No map layers: the outputs are pictures.

Sources, outside the repo:
- Terrain and water mask: Copernicus GLO-90, in `~/geospatial-resources/copernicus-dem-90m/` (`tiles/`, `water/`), from `uv run main.py fetch`.
- Ground color: ESA WorldCover Sentinel-2 mosaic, 2021 v200 (CC BY 4.0), overview at 80 m, in `~/geospatial-resources/sentinel-2-worldcover-2021/`, from the same command.
- Lights: USCG Light List, Volume VI, 2025, in `~/geospatial-resources/lighthouses/`, copied by hand into `lights.py`. OpenStreetMap gives the 2 dark towers and the range of Gig Harbor.

## washington-night.png and washington-night-beams.png (not in git)
- **Role**: The rendered picture under the sheet.
- **Processing**: Terrain at 100 m in EPSG:26910, 3.2 times true height, low land smoothed. `scene.py` renders the lamps and the moon as 2 images. `grade()` adds them, times the color of the ground, and adds the glow at each lamp. The land is the satellite image (`ground_color()`: dark ground lifted, holes in snow filled); the water has one color, because the mosaic has no open sea.
- **Rationale**: Each glow ends at the nominal range of the light, so its size is data. Lamps stand 1.6 km above the ground in the model and their falloff is changed: a lamp at its true height leaves flat water black. The DEM includes trees, which made harsh noise in the lowland, so land below about 700 m is smoothed. A light that shows white and red in turn is 28% red. First values (height 4 times, a brighter moon, green-gray water) were rejected: hills too harsh, night too bright, lit water green. The first version had gray land; Ed asked for imagery (2026-12-24), so the lamps now show forest, fields, towns and snow. The light is a separate render, so this needed no new Blender run. Full color saturation made the forest too green, so it is 0.75, and only 5% of the green above the other bands stays (`GREEN`; Ed: tone the greens down). Water pieces under 3 km2 are left out because they made black specks.
- **Beams look**: a lamp that turns throws beams (22 degrees wide, random direction, `SEED` 259, chosen from 500 for few overlaps and a New Dungeness beam on the Olympics). A lamp that does not turn makes a circle (`pattern()` in `main.py`). Both end at the nominal range. Lights that flash white and red get 2 opposite beams; this is an inference from the flash. Hidden sectors and the red sectors of Patos Island are from the Light List. `AIR` is the beam in the air; it ignores the hills. This sheet has 1.35 times the moonlight of the glow sheet and a pale line on the shore of the sea (`shoreline()`), made bold because Ed likes a bold touch.
- **Simplified**: a VRB-25 has 6 (some sources: 6 or 8) lens panels, so it throws several beams at one time; some panels can be blank or colored, and no source gives this for each light. One beam is drawn, and the key says so. Point Wilson is drawn from a source: steady white and 3 red panels.
- **Facts** *(2026-12-24)*: 3600x4800 px, RGB, 12.5 px to the km. No georeferencing; the lower left corner is 326000, 5044000 in EPSG:26910.

## lighthouses-of-washington.png and lighthouses-of-washington-beams.png
- **Role**: The finished sheet, 12 x 16 in, 150 ppi. `uv run finish.py --ppi 300` writes the full size to `~/geospatial-resources/lighthouses/output/`. The editable `.vectorcraft` file is next to each one and is not in git.
- **Rationale**: Portrait, because the lights are in a tall area; the 2024 sheet was landscape. Gill Sans in wide yellow capitals keeps the look of 2024. Names stand on dark ground with leaders, because text on lit land is not readable. The title throws a shadow (`title_shadow()`, Ed's idea): the letters are walls lit from North Head and Cape Disappointment. The faint light around the title is decoration. It goes past the range of those lights and is not data.
- **Facts** *(2026-12-24)*: 1800x2400 px.

## Which lamps turn
Read 2026-12-24. IB: ibiblio Lighthouse Directory. LF: lighthousefriends.com. SOC: archives.uslhs.org (entries of 2017). WP: Wikipedia.

| Light | Drawn | Evidence |
|---|---|---|
| Lime Kiln | beam | VRB-25 (IB, SOC). WP list says 375 mm, the lens before 1998 |
| New Dungeness | beam | VRB-25 since 1998 (IB, WP) |
| Point Wilson | circle + 3 red beams | Lens of 1879 relit 2024-10-29: turns once a minute, white with 3 red flash panels (KPTZ, Peninsula Daily News) |
| Point No Point | beam | "Rotating beacon" 2006 (WP); VRB-25 (IB) |
| West Point | 2 beams | VRB-25 (WP). SOC says fourth order; IB says that lens is not in use |
| Alki Point | beam | VRB-25 (IB, WP, HistoryLink) |
| Grays Harbor | 2 beams | FA-251 on the balcony (IB, SOC); the FA-251 is a rotating beacon (page on New Dungeness) |
| North Head | beam | Vega rotating beacon (LF), VRB-25 (IB, SOC). A 2025 visitor review says LED; not confirmed |
| Cape Disappointment | 2 beams | Fourth-order lens (IB, LF, WP) or a rotating beacon of 1998 (Evergreen Coast). Both turn |
| Cape Flattery | circle | Solar LED on a skeleton tower, 2008 (LF). WP says VRB-25 there |
| Patos Island | circle, sectors | 300 mm lens, solar (IB, SOC) |
| Turn Point | circle, sector | 300 mm light (LF, WP) |
| Burrows Island | circle | LED (SOC); 300 mm lens (IB) |
| Marrowstone Point | circle | 250 mm lens on a mast (IB) |
| Mukilteo | circle | Fixed fourth-order lens (LF, Peninsula Daily News) |
| Point Robinson | circle | Flash is 3 s on, 1 s off (IB), too long for a turning lens; plastic beacon of 2008 (LF). An inference |
| Browns Point | circle, sector | LED lamp in the lantern, 2021 (LF). WP and SOC (2017) say VRB-25 |
| Dofflemyer Point | circle | 3 s on, 3 s off, on a short mast (IB). An inference |
| Cattle Point, Bush Point, Gig Harbor | circle | No source names the lens. Assumed from the size and short range |
