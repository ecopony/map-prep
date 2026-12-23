# owens-aqueduct — layer documentation

**Map**: Water in the American West, Act II, map 9: Owens Valley to Los Angeles. The sheet draws the aqueduct as a wall that falls to the city, seen toward 324°, with Owens Lake enlarged as a cut block (brief: `brain/projects/mapmaking/projects/west-water-owens-aqueduct/brief.md`).
**Script**: `main.py`, then `block.py` and `relief.py`; `page.py` is the oblique page (branch `worktree-map-9-owens-aqueduct`, 2026-12-23). `OWENS_DIR` has the source files, `COP90_DIR` the elevation tiles.
**Overview**: The aqueduct as one line in flow order with an estimated water level, the shores of the lake at 3 dates, and the block of land for Blender. EPSG:26911.

## owens_aqueduct.gpkg
### aqueduct
- **Role**: The foot of the wall.
- **Source**: California Department of Water Resources, `i12_Canals_and_Aqueducts_local`, OBJECTID 201 (CC BY, from NHD), `dwr_los_angeles_aqueduct.geojson`.
- **Processing**: The source has 147 parts in no order. `route` joins them from the intake, always to the nearest free end, and stops at a gap of 80 m.
- **Facts** *(measured 2026-12-23)*: 235.5 miles; LADWP gives 233.
- **Limits**: One line. The second aqueduct (1970) is not separate, and tunnels and siphons are not marked.

### shores, lake_1913
- **Role**: Owens Lake in 1872 (3,597 ft), 1905 (3,567 ft) and 1913 (3,577 ft).
- **Source**: Levels from USGS Bulletin 580-L, p. 254 (`usgs_bulletin_580l.pdf`); ground from Copernicus GLO-90.
- **Processing**: The ground at or below each level that is connected to the middle of the bed; river arms are cut off and the edge is made smooth.
- **Facts** *(measured 2026-12-23)*: 113.5, 78.1 and 98.4 square miles. The survey of February 1913 has 97.2, and the script stops if the difference is more than 3.
- **Limits**: The ground is of 2011–2015, not of 1913, and the bed has dust-control ponds. The old and new height systems differ by a few feet. Only the 1913 shore has a check.

## profile.csv
- **Role**: The wall: one row for each 400 m, with mile, x, y, ground and water level.
- **Processing**: The ground on the line, a median of 31 rows, then the nearest line that never rises. At the end of the line `with_plants` puts in known levels: 3,033 ft at Fairmont Reservoir (spill level, LADWP daily report), a drop of 935 ft at San Francisquito plant 1 (planned head, Los Angeles Public Library, DWP photos) and 540 ft at plant 2 (head as rebuilt, CSUN Water Works; the plan has 570). The level is flat between the plants, which leaves out small losses.
- **Rationale**: Made 2026-12-23. The water runs by gravity, so ground above the line is a tunnel and ground below it is a siphon.
- **Checks** *(2026-12-23)*: 3,755 ft at North Haiwee; LADWP measured 3,757 that day, and the spill level is 3,760. After plant 1 the level is 2,098 ft and the canyon floor is 2,102. After plant 2 it is 1,558 and the floor 1,560. The first version had a slope in place of the 2 drops and was up to about 430 ft too high.
- **Limits**: **An estimate, not a survey.** At South Haiwee the line is 23 to 39 ft lower than the reservoir. The heads are from search results for the 2 collections, not from the documents. The end, 1,456 ft, has no second source. Print rounded numbers.

## lake_dem.tif
- **Role**: Ground around the lake, 60 m cells, metres. Copernicus GLO-90.

## block.npz
- **Role**: The cut block for `owens_scene.py`: ground, bed and aqueduct in page points of `page.LAKE`.
- **Processing**: `block.py`. The basin is about 150 times too deep, the same factor as the wall. The ponds on the bed are smoothed away. Heights above the lake are pressed, at most 2,300 m x page scale.
- **Rationale**: Made 2026-12-23 for the inset that the user asked for: a cut block with an empty basin.
- **Limits**: 28 feet at the deepest place; the survey has 29.6. The mountains on the block have no true height scale. Not in git.

## relief.png
- **Role**: The gray relief in the view of the page. `relief.py`, a copy of the script of map 8. Not in git.
