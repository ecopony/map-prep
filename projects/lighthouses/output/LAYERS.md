# lighthouses — layer documentation

**Map**: Lighthouses of Washington and West Coast Lighthouses (briefs: `lighthouses-washington` and `lighthouses-west-coast` in `mapmaking/projects/`)
**Script**: `main.py`, `scene.py`, `lights.py`, `sheet.py`, `finish.py` (branch `lighthouses`, 2026-12-24). Two looks: glow (default) and `--look beams`. Two sheets: Washington (default) and `--sheet coast`.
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
| Point No Point | beam | "Rotating beacon" 2006 (WP); VRB-25 (IB). The range is 14, as for the LED lamps of California, but since 2010 or before |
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

## The coast sheet
`west-coast-lighthouses-beams.png`, 12 x 24 in, 1:3,380,000 (86 km to the inch), 1035 x 2070 km. Settings are in `sheet.py`.

- **Projection**: transverse Mercator on 121 W (no EPSG code). Conformal, so a circle of light stays a circle. UTM zone 10N has its center line at 123 W and leans at San Diego.
- **Changed for the small scale**: heights 5 times, lamps 2.5 km above the ground, glow 2.2 times and beams 28 degrees wide (Washington: 3.2, 1.6 km, 1 and 22). The lamps are 1.35 times as bright and the moon is 0.72 times, because dry land inland is bright. The length of a beam is still the nominal range.
- **Imagery and water**: 160 m imagery; water under 14 km2 is left out.
- **Lights**: 65 towers (56 lit, 9 dark; 16 lamps turn) with the lighthouse, or part of it, still in its place. `lights.py` lists what is left out. Old Point Loma stands 1 km from Point Loma and cannot be a separate point here.
- **Temporary outages are not shown.** Heceta Head was reported out in the Coast Guard notices of December 2026 (weeks 49 to 51). The lamp of Pigeon Point is away during the restoration, which is planned to end in spring 2027. Both are in the Light List and are drawn lit.
- **Ranges not in the 2025 list**: see `lights.py`. St. George Reef has no source, so the sheet prints "?".

### Which lamps turn, Oregon and California
The Light Lists of 2003, 2010, 2015 and 2025 are the main evidence. At each California lamp with a confirmed LED on the coast (Point Arena, Point Vicente, Point Conception, Point Loma, East Brother) the range is now 14 miles, down from 17 to 26. "LED, by range" below means the same fall with no source that names the new lamp. It is an inference.

| Light | Drawn | Evidence |
|---|---|---|
| Yaquina Head | circle | Fixed first-order lens, LED since 2019 (WP) |
| Yaquina Bay | circle | Fixed white light (LF) |
| Heceta Head | beam | Lens with 8 panels revolves (LF, IB) |
| Umpqua River | 3 beams | Lens turns; 2 white flashes, then 1 red (LF, IB) |
| Cape Blanco | beam | Revolving lens with 8 bull's-eyes (LF, IB) |
| Pelican Bay | circle | Acrylic lens (IB). Assumed |
| St. George Reef | circle | LED, 2026 (Los Angeles Times). Assumed not to turn |
| Battery Point | circle | 375 mm lens (LF, WP). Assumed: a drum lens |
| Trinidad Head | circle | LED since 2013 (LF); the light is on most of the time |
| Point Cabrillo | beam | Lens turns again since 2023-10-02 (LF) |
| Point Arena | circle | VLB-44 LED since 2015 (the station). WP says DCB-224 |
| Point Reyes | circle | LED, by range: 24 to 14 |
| Farallon Island | circle | LED, by range: 22 to 14. WP says VRB-25 |
| Mile Rocks | circle | LED, by range: 16 to 14. IB says rotating aerobeacon |
| Point Bonita, Yerba Buena, Point Pinos | circle | Fixed lens; the light goes out for 1 s in 4 (LF, IB) |
| Alcatraz | beam | DCB-24 (IB, WP); range is still 20 |
| East Brother | circle | LED since 2012 (LF) |
| Point Montara | circle | LED, by range: 16 to 14. LF says rotating aerobeacon |
| Pigeon Point | circle | LED before the restoration, and a new LED after it (State Parks) |
| Santa Cruz | beam | Rotating LED since September 2026 (IB) |
| Santa Cruz Harbor | circle | Green, on most of the time |
| Point Sur | circle | LED, by range: 25 to 14. WP says DCB-224 |
| Piedras Blancas | beam | VRB-25 since 2002 (BLM, LF). The range fell from 21 to 13, so an LED is possible |
| Point San Luis | circle | LED, by range: 20 to 14 |
| Point Conception | circle | LED (LF) |
| Santa Barbara | circle | LED, by range: 25 to 14 |
| Point Hueneme | circle | LED (WP) |
| Anacapa Island | circle | LED, by range: 20 to 14. WP says DCB-24 |
| Point Vicente | circle | LED since February 2019 (city press release) |
| Point Fermin | circle | On a pole; no source names the lamp. Assumed |
| Los Angeles | circle | LED, by range: 19 to 14. IB and WP say DCB-24 |
| Long Beach | circle | LED, by range: 20 to 14 |
| Point Loma | circle | VLB-44 LED, 2013 (IB, WP) |
