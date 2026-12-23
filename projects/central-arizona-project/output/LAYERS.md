# central-arizona-project — layer documentation

**Map**: Water in the American West, Act II, map 8: the Central Arizona Project. The sheet draws the profile as a wall that stands on an oblique map, seen toward 68° (brief: `brain/projects/mapmaking/projects/west-water-central-arizona-project/brief.md`).
**Script**: `main.py`, with the delivery tables in `deliveries.py`; `page.py` is the oblique page and `relief.py` its relief (branch `worktree-central-arizona-project`, 2026-12-23)
**Overview**: The main stem of the aqueduct as one line in flow order, its pumping plants, the water level at each mile, and the water that is left after each plant (2018). `profile.csv` has all that the wall needs: x, y, mile and level. The three CSV files are tracked, because they are the data of the map. Plants are numbered 1–13 on the main stem. Snyder Hill is not on it.

## central_arizona_project.gpkg
### route
- **Role**: The aqueduct on the map: the foot of the wall.
- **Source**: Reclamation asset registry, `ReclamationConveyanceLines` (`$USBR_DIR`, downloaded by `projects/reclamation`), project code 0344. U.S. Government work.
- **Processing**: `main.py` `join`. Takes the names in `MAIN` and joins them from Lake Havasu, always to the nearest free end; it stops at a gap of 1 km or if the length is not near 336 miles.
- **Rationale**: Made 2026-12-23. `canals_main` in `reclamation.gpkg` has only names of 25 miles or longer, so it misses tunnels, siphons and pump pipes and the canal has holes. Decommissioned siphons are out. The pump pipes of plants 2–4 are out, because the canal line goes through those plants.
- **Facts** *(measured 2026-12-23)*: EPSG:26912, 77 LineString features, 336.4 miles, fields `name`, `kind` (Canal, Pipe, Tunnel), `mile_start`, `mile_end`.

### branches
- **Role**: Short branches: the Waddell Canal to Lake Pleasant, and the Tucson Pipeline and Tucson Tunnel to the city.
- **Source**, **Processing**: As `route`, with the names in `BRANCH`; not joined.
- **Rationale**: Made 2026-12-23, so that the sheet can show the 2 places where the main stem divides.

### plants
- **Role**: The 14 pumping plants, with the columns of `plants.csv`.
- **Source**: CAP open data, `Pumping_Plants` (`$CAP_DIR/cap-open-data/`; `--fetch`). CAP says that the data can change and that parts can be wrong. The Waddell pump/generating plant is in the source and is not used.
- **Facts** *(measured 2026-12-23)*: EPSG:26912, 14 Point features, each less than 600 m from the route.

## plants.csv
- **Role**: One row for each plant: mile, lift, level before and after, and the water that it lifts.
- **Source**: Lift of each plant: bar chart in a CAP presentation (2015), read by eye. Sums by aqueduct: CAWCD Annual Comprehensive Financial Report 2025, table P (1,251 + 86 + 1,569 = 2,906 feet).
- **Processing**: The readings are scaled so that each aqueduct has its printed sum; the largest change is 2.6 feet. `levels` then finds how much height the canal loses between plants, with a fit to the ground beside open canal.
- **Rationale**: Made 2026-12-23.
  - *13 lifts, not 14*: "In Tucson, the CAP splits into two systems": Snyder Hill sends treated water through the mountains to the city's reservoir, and Black Mountain sends the rest south (Reclamation, Green Valley Area Water Supply Study, draft, appendix I, p. I-2). So 2,906 is the sum of all plants, and the most that any water gets on the main stem is 2,628.
  - *Level from lifts and not from the elevation raster*: the ground is not the water level at a tunnel, a siphon or a cut.
- **Checks**: `ground_ft` is the median ground beside the open canal of the reach, and `fit_error_ft` is the calculated level less that ground. The largest error is 10.8 feet.
- **Limits**: A lift is good to about 5 feet; other CAP texts give 810 for Mark Wilmer, 77 for Twin Peaks, 75 for Sandario and Salt-Gila. Print rounded numbers. A loss of 0.0 is a result of the fit, not a flat canal. Lake Havasu is set to 448 feet, from general knowledge and not from a source. The ground comes from a raster of 300 m.

## profile.csv
- **Role**: The wall: one row for each vertex of the route.
- **Processing**: The level goes down in a straight line in each reach. Rows between two plants have the number of the plant behind them; the step up is at the change of number.
- **Facts** *(measured 2026-12-23)*: fields `mile`, `x`, `y` (EPSG:26912), `level_ft`, `plant_number`. From 1,275 feet after the first plant to 2,784 at the end.

## deliveries.csv
- **Role**: Where the water leaves, for the width of the line.
- **Source**: 2018 (the default): CAP, "Monthly Deliveries, Calendar Year 2018" (run 2019-02-21), copied to `water_2018.csv`, one line for each row of the report. 2025 (`--year 2025`): CAP, "Deliveries by Rate 2025" and "Deliveries by Recharge Facilities 2025" (both run 2026-01-29).
- **Processing**: `deliveries.py`. Water stored at a recharge site is counted at the site, and only the rest at its user. The script stops if a table does not have its printed total.
- **Rationale**: Made 2026-12-23, first with 2025. Changed the same day to 2018, because the user asked "why show a shortage year?": the sheet is about the machine at normal work, and the shortage is the subject of map 10. 2018 is before the first cuts and near the 1.5 million acre-feet of the design. The recharge sites matter: Phoenix and Tucson store water far from the city.
- **Limits**: CAP does not publish deliveries by turnout, so the reach of each place is our reading (`PLACE`). The least certain are Mesa and Gilbert (before or after Salt-Gila), and the order of the recharge sites between Red Rock and San Xavier. One 2018 row (560 acre-feet) has lost its site and is put at RWCD; 806 acre-feet of temporary uses have no place and are put at Phoenix. Losses to air and ground, and water into or out of Lake Pleasant, are not counted.
- **Facts** *(measured 2026-12-23)*: 2018: 1,479,230 acre-feet. Past Phoenix (at Salt-Gila) 1,010,774 (68%), at Brady 605,794, at Picacho 232,075, at the last plant 42,095 (2.8%). 2025: 871,797; 520,368 (60%); 285,785; 196,007; 39,349 (4.5%). The largest change is the farms of Pinal County, between Brady and Picacho: 373,719 against 89,778.

## relief.png
- **Role**: The gray relief below the sheet, already in the oblique view of `page.py`. Middle gray is flat ground. Not in git (large; `relief.py` makes it in about 1 minute).
- **Source**: Copernicus GLO-90, tiles in `$COP90_DIR/tiles` (`--fetch`; public archive at `copernicus-dem-90m.s3.amazonaws.com`). The license asks for its notice word for word on adapted data; it is on the sheet.
- **Processing**: `relief.py`. Mosaic to EPSG:26912 at 90 m. Three blurs of the elevation (320 m, 1.2 km, 4.5 km), each with one light from the upper left of the page and weak light from 3 other sides. Then each pixel of the page takes its value from the ground.
- **Rationale**: Made 2026-12-23. The user did not like the hillshade of the first drafts (one light, 300 m data). At 300 ppi one pixel is 96 m across, so GLO-30 would add nothing. The first version (90 m, 700 m, 3.5 km) was too rough for the user, so the blurs are wider. They follow the relief of map 6, but in Python, because the view is oblique.
- **Check**: the file holds the page that it was made for. `uphill.py` stops if `page.py` has changed.
- **Facts** *(measured 2026-12-23)*: 5100 x 6600 px, 8-bit gray.

## model.npz
- **Role**: The land as a grid, and the canal with its water level, in page points for the Blender scene of map 8. Not in git; `model.py` makes it in about 15 seconds.
- **Source**: Copernicus GLO-90 (as `relief.png`) and `profile.csv`.
- **Processing**: `model.py`. Blur of 750 m, minus a blur of 60 km, times 7. The canal is height 0.
