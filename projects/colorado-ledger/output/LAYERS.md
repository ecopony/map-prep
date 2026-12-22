# colorado-ledger — layer documentation

**Map**: Water in the American West, Act II, map 6: The River That Doesn't Reach the Sea, a Minard band of the Colorado River. The band width is `running_maf`.
**Script**: `main.py` (branch `colorado-ledger`, 2026-12-22)
**Overview**: One table of the gains and losses of the Colorado River from the headwaters to the delta, as the average of 2006–2025 in million acre-feet (MAF) a year. The two CSV files are tracked, because they are the data of the map. `band.py` turns the ledger into shapes and `basemap.py` cuts the context layers; RustGIS draws the base map and VectorCraft the band. All shapes use the page in `page.py`: 17 x 22 in at 1:2,900,000, EPSG:26912.

## ledger.csv
- **Role**: The spine of the map. One row for each gain or loss in river order. The band has the width `running_maf` after the row.
- **Source**: All in `$COLORADO_DIR`; U.S. Government works.
  - Use in the two basins, evaporation, and water to Mexico: Reclamation, Colorado River System Consumptive Uses and Losses, four **draft** reports of 2026-12-18 (2006–2010 to 2021–2025), tables UC-1 to UC-6 and LC-1, LC-3 and LC-4 to LC-8.
  - Large Lower Basin users: Reclamation, Colorado River Accounting and Water Use Report, one for each year.
  - Natural flow: Reclamation, `natural_flow_estimate_latest.xlsx` (Lees Ferry; preliminary from 2021) and `natural_flows_1906-2020.xlsx` (by gauge), from the pages at `usbr.gov/lc/region/g4000/NaturalFlow/`. `--fetch` does not get these two; download them from there.
  - Measured flow: USGS daily values for 8 gauges. Storage: Reclamation RISE daily values for Powell, Mead, Flaming Gorge, Blue Mesa and Navajo.
- **Processing**: `main.py`. `by_year` makes one column for each item; `ledger` averages and adds them in the order of `ROWS`. Natural flow of each river is the Lees Ferry flow of the year times the share of the river in 2006–2020 (Cisco, Green River and Bluff gauges), because flow by river stops in 2020. "Springs and creeks of the Grand Canyon" is the Grand Canyon gauge less Lees Ferry, Paria and Little Colorado. "Drawn from storage" is the storage on 1 January less the storage one year later. The other users of a state are the state total less its large users. A `gauge` row does not change the total; the row before it sets the total to the measured flow.
- **Kinds**: `gain`, `use`, `export` (leaves the river valley by canal or tunnel; the Central Arizona Project stays inside the basin), `transfer` (between two Upper Basin rivers), `evaporation` (reservoirs only), `storage`, `delivery` (Mexico), `unexplained`, `gauge`.
- **Rationale**: Made 2026-12-22.
  - *Period*: the brief wanted an average since 2000. 2006–2025 is the longest period for which one report series counts the two basins in the same way. The draft report for 2001–2005 was not on the server.
  - *Storage*: the brief had no such item. Without it the ledger does not close: use and evaporation together were larger than what the rivers brought, and the reservoirs paid the difference (0.62 MAF a year).
  - *Gila*: only the water that reaches the Colorado is in the total. The use in the Gila basin is in `ledger_by_year.csv`. Much of it is groundwater, so it is not a loss from the river.
  - *Salton Sea water of Imperial* (`mitigation`) is in the Imperial row, because it uses the same canal.
- **Checks**: The script stops if a row does not add up to its printed total, if the 12 months of a user do not make its year, if the canals of Arizona and California do not agree with the use report in each year, or if a gauge has a day without data. The user tables of 2006–2009 are pictures; the values were read by eye and are in `SCANNED`. The canal check covers them, but not Palo Verde and the Colorado River Indian Reservation, which have only the check of diversions less returns.
- **Limits**:
  - The use reports are drafts. Make the ledger again when Reclamation publishes them.
  - Not explained: +0.06 to Lees Ferry, +0.09 to Hoover Dam, −0.30 from there to the border. The last is probably water that river plants and the ground take; the reports do not count it. No source for that number was looked for.
  - Lees Ferry is not a fully independent check: Reclamation calculates natural flow from that gauge plus use. Hoover Dam is a better one.
  - The averages hide a change. Imperial, 2006–2010 to 2021–2025: 2.78 to 2.41. Central Arizona Project: 1.62 to 0.98.
  - "Other Arizona users, mostly Yuma" also has small users above Imperial Dam.
  - The ledger stops at Morelos Dam. It does not say how much water reaches the sea.
- **Facts** *(measured 2026-12-22 with pandas)*: 48 rows, fields `order`, `reach`, `item`, `label`, `kind`, `maf`, `running_maf`, `low_maf`, `high_maf`, `source` (`low_maf` and `high_maf` are the lowest and highest year). Gains 13.35, storage 0.62, exports 6.01, other use 4.94, evaporation 1.25, Mexico 1.62. Natural flow at Lees Ferry 12.72 (1906–2025: 14.59).

## ledger_by_year.csv
- **Role**: The same items for each year, in thousand acre-feet; losses are negative. For the lower panel, or for a different period.
- **Source**, **Processing**: As `ledger.csv`. Also the two gauges, `gila_use` (use in the Gila basin without Colorado River water) and `natural_lees_ferry`.
- **Rationale**: Made 2026-12-22, so that a change of period needs no new work.
- **Facts** *(measured 2026-12-22 with pandas)*: 20 rows, 48 columns.

## storage.csv
- **Role**: Water in Lake Powell and Lake Mead, for the lower panel of map 6.
- **Source**: Reclamation RISE, daily storage, items 509 and 6124 (`$COLORADO_DIR/rise_*.csv`).
- **Processing**: `main.py` keeps the value of the first day of each month and stops if a month is missing.
- **Rationale**: Made 2026-12-22. The user chose the storage of the two lakes for the panel.
- **Facts** *(measured 2026-12-22)*: 241 rows, 2006-01-01 to 2026-01-01, million acre-feet (`powell`, `mead`). Together 26.7 at the start and 15.1 at the end; highest 30.9 (2012-01), lowest 12.8 (2023-04).

## band.gpkg
- **Role**: The Minard band as exact shapes for the VectorCraft finish. In RustGIS it is only a guide.
- **Source**: `ledger.csv`; the course of the rivers from HydroRIVERS (`$HYDROSHEDS_DIR`).
- **Processing**: `band.py`. 1 MAF a year is 10 km of width. The course is rounded (55 km), because the true bends are tighter than the band. An offtake leaves on one bank and the other bank stays. The band takes each gain or loss in about 30 km, so it has no steps, and then returns to the river in about 90 km. Evaporation is only a line (`air`): the finish makes the drops. Natural flow grows evenly along each headwater river. Offtakes are near their true places, set by hand; the uses of the Upper Basin have no single place. The small gains and losses near Yuma, 0.02 MAF together, have no ribbon. The script stops if the band does not end at zero or does not agree with a gauge.
- **Rationale**: Made 2026-12-22. Period 2006–2025, Upper Basin use by river and the form are decisions of the user, from a matplotlib draft (`band-draft.png`, in the history of the branch). The user did not want matplotlib in the final version: "i want a rust step for all of the basemap/context data. then we'll use vectorcraft to get the minard action on it". Not EPSG:5070, which tilts the basin. No ghost band: 16.5 MAF is water before use, but the band has the Upper Basin use taken out, so the two do not compare.
- **Facts** *(measured 2026-12-22 with geopandas)*: EPSG:26912. `band` 4 polygons (`name`, `kind`, `maf`); `ribbons` 23 polygons (`kind`: use, storage, unexplained); `air` 4 lines (`name`, `maf`); `gauges` 2 lines (Lees Ferry 8.70, Hoover Dam 8.96); `labels` 34 points (`text`, `maf`, `ha`, `va`, `tone`). The widths of all ribbons agree with `maf`; the gains on the labels add up to the ledger (14.07).

## basemap.gpkg
- **Role**: Context for the RustGIS base map: `ocean`, `states`, `mexico`, `border`, `lakes`, `rivers`, `cities`.
- **Source**: Natural Earth 10m (cities 50m) (`$NATURAL_EARTH_DIR`, public domain); HydroRIVERS.
- **Processing**: `basemap.py`. Cut to the page and 60 km more. `rivers` has a basin of 4,000 km2 or more; `colorado` is true for the Colorado system. `border` is where the states and Mexico touch, without the coast.
- **Rationale**: Made 2026-12-22, so that RustGIS has small layers in the projection of the page.
- **Facts** *(measured 2026-12-22 with geopandas)*: EPSG:26912; ocean 1, states 13, mexico 3, border 1, lakes 29, rivers 6,674 (2,603 in the Colorado system), cities 9 (Los Angeles is past the edge of the page).

## elevation.tif
- **Role**: Elevation, from which RustGIS makes the relief of the base map.
- **Source**: Copernicus DEM GLO-90 at 12 arc-seconds, `cop90_12arcsec.tif` (`$COP90_DIR`).
- **Processing**: `basemap.py`. Cubic to EPSG:26912, 300 m cells (about 245 pixels an inch on the page). Bilinear leaves the grid of the source visible in a hillshade.
- **Rationale**: Made 2026-12-22. It replaces a finished hillshade: the user wanted "a little more 'john nelson'", with a link to their article "Generating layers for ambient occlusion with Python" (2024; see [ambient-occlusion](../../ambient-occlusion/output/LAYERS.md)).
- **Facts** *(measured 2026-12-22 with rasterio)*: 5801 x 4574 cells, float32, 1 band, 66 MB, -91 to 4,321 m.

## Base map in RustGIS (not in this directory)
- **Files**: project `~/geospatial-projects/WaterInTheWestColorado.rgis`. It reads copies in `~/geospatial-resources/water-in-the-west/output/`: `colorado_basemap.gpkg`, `colorado_elevation.tif`, `colorado_band.gpkg` (hidden guide). Copy the files again after a new run, then use `layer.reloadData`. Exports there: `colorado_basemap_rustgis.svg` and `.png`, 300 dpi.
- **Relief**: `elevation.tif` 3 times as grey Shaded Relief, balanced, multiply, sun 315/45, `sky` 0.9, `ambient` 0.35, sun `#FFFAF0`, shadow `#88A5C6`. The user found the first version (detail not generalized, shadow `#989CB0`) too rough and too purple on the finished sheet. A purer blue (`#8DB0C4`) turns green on the tan land, because the layers multiply. The user then found it "still a little distracting" and chose about half the strength from 3 versions. This replaces the 12 files of the article: its windows of 10, 20 and 50 cells are a Gaussian of window / sqrt(12), which gave the first settings; the present ones are smoother.

| Layer | `generalize` | `zFactor` | `shadow` | Transparency |
|---|---|---|---|---|
| Relief detail | 900 m | 4 | 0.15 | 65 |
| Relief middle | 2,400 m | 6 | 0.1 | 55 |
| Relief broad | 6,000 m | 8 | 0 | 55 |

- **State lines**: `#A08558`, width 1.6. The cream lines of the other sheets were too weak on this relief.
- **Page**: layout "Colorado base map", 431.8 x 558.8 mm portrait, one frame on the full page. The frame has the scale 2,897,510, not the 2,900,000 of `page.py`: RustGIS drew the page 0.086% too small at 2,900,000.
- **Traps**: a six-digit color keeps a polygon partly transparent; give eight digits (`#CBDAD6FF`). RustGIS calculates the sky light in the background; export only when `view_map` gives no notice about it.
- **Checked** *(2026-12-22)*: 8 cities in the PNG are at the positions of `page.to_points`; VectorCraft opens the SVG without warnings.
