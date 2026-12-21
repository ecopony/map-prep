# reclamation — layer documentation

**Map**: Water in the American West, Act II, map 5: Reservoirs (first planned as "Reclamation dams and canals"). The sheet draws the two reservoir layers; the canal layers are for the regional maps of Act II. RustGIS project `WaterInTheWestAct2.rgis`; VectorCraft finish in [west-water-finish](../../west-water-finish/output/LAYERS.md).
**Script**: `main.py` (branch `reclamation-dams-canals`, 2026-12-20)
**Overview**: The works of the Bureau of Reclamation: its storage reservoirs as points with storage, and its canals in two classes. Also the large reservoirs of all other owners, so that a national map does not show an empty East. Canals of other owners are not here. The file is not tracked; run the script to make it.

## reclamation.gpkg
### reservoirs
- **Role**: One point for each Reclamation dam that holds 10,000 acre-feet or more. Draw a circle with its area in proportion to `storage_maf`.
- **Source**: Dams: Reclamation asset registry, feature service `ReclamationDams` (577 points; `services1.arcgis.com/ixD30sld6F8MQ7V5`, catalog item 72727 at data.usbr.gov; U.S. Government work, standard disclaimer), pages in `$USBR_DIR/ReclamationDams/`. Storage: National Inventory of Dams, U.S. Army Corps of Engineers (`nid.sec.usace.army.mil/api/nation/csv`, data of 2026-12-17), at `$NID_DIR/nation/nation.csv`. `--fetch` downloads the two.
- **Processing**: `main.py` `reservoirs`. A dam gets the nearest inventory record of the same name within 8 km; the name key drops "dam", "reservoir", "no" and "number". `storage_af` is the normal storage, or the NID storage if there is no normal storage. Dikes, saddle dams and auxiliary dams get no storage, and of the structures on one inventory record only the highest keeps it. Keeps `storage_af >= 10000`.
- **Rationale**: Made 2026-12-20. The Reclamation layer has no storage, so it comes from the inventory. Without the dike rule a dike had the storage of its main dam, and Lake Mead was counted two times. 10,000 acre-feet is the floor because smaller rings are noise at national scale; the map itself uses 100,000 (100 reservoirs, 126 of the 130 million acre-feet). Diversion dams have no match and no storage, which is correct. Storage is normal storage, not water in the reservoir today. Not compared with Reclamation's own storage numbers.
- **Facts** *(measured 2026-12-20 with geopandas)*: EPSG:4326, 190 Point features, bounds (-123.20, 28.48, -95.87, 48.83), fields `dam`, `dam_type`, `project`, `year`, `nid_id`, `height_ft`, `purpose` (primary purpose in the inventory), `purposes` (all purposes, `;` between them), `irrigation` (true if Irrigation is in `purposes`; 161 of 190), `storage_af` (10,000–28,255,000; sum 129.5 million), `storage_maf`. Largest: Hoover 28.26, Glen Canyon 25.03, Grand Coulee 9.56, Shasta 4.55.

### other_reservoirs
- **Role**: One point for each reservoir of 100,000 acre-feet or more that is not Reclamation's. Draw as grey rings on the same scale as `reservoirs`.
- **Source**: National Inventory of Dams, as above.
- **Processing**: `main.py` `other_reservoirs`. Lower 48 window (24–50° N, 125–66° W). Normal storage of 100,000 acre-feet or more. Drops records with Reclamation as an owner and records already in `reservoirs`. One record for each inventory id (the highest structure; on a tie the shortest name). Records with the same storage within 60 km are one reservoir. Drops a structure lower than 45 ft with 250,000 acre-feet or more: the outlet of a natural lake.
- **Rationale**: Made 2026-12-20. The user asked if a map with only Reclamation dams deceives ("did we leave out dams in the east? if so, that's deceiving") and chose "full country with all large dams, reclamation in blue". The inventory repeats the storage of a reservoir on each dike, so without the two duplicate rules Lake Okeechobee had 7 records and Hartwell 5. The natural lake rule removes Lake Superior (277 million acre-feet at the Soo Locks), Okeechobee, Devils Lake, Lake George, Moosehead and similar lakes; it can also remove a true reservoir with a low dam. Normal storage only: flood pools are not counted, so a dry flood dam such as Painted Rock is out. Not checked against owner records.
- **Facts** *(measured 2026-12-20 with geopandas)*: EPSG:4326, 427 Point features, 269.0 million acre-feet, bounds (-123.29, 26.56, -67.43, 48.73); 114 west of 100° W (112.3 million acre-feet) and 313 east (156.7); fields `dam`, `lake`, `state`, `owner_type` (Federal 204, Public Utility 64, Private 62, Local Government 56, State 36), `purpose`, `purposes`, `irrigation` (true if Irrigation is in `purposes`; 70 of 427), `nid_id`, `height_ft`, `storage_af`, `storage_maf`. Largest: Oahe 19.3, Garrison 18.5, Fort Peck 15.4, Kentucky 6.13.

### canals_main
- **Role**: The named canals, pipelines and tunnels that are 25 miles or longer in total. Draw as the strong canal lines.
- **Source**: Reclamation asset registry, feature service `ReclamationConveyanceLines` (20,663 lines; catalog item 72731), pages in `$USBR_DIR/ReclamationConveyanceLines/`.
- **Processing**: `main.py` `canals`. `canal` is the asset name without " Reach/Section/Segment/Pool ...". `total_miles` is the sum of `lengthmiles` for one `canal` in one `project`. Main: not a lateral, drain or wasteway, not a generic name (empty, "unnamed", "Turnout", a code), and `total_miles >= 25`.
- **Rationale**: Made 2026-12-20. A canal is in many pieces and the Central Arizona Project is named by reach, so length by piece found no main canals. Generic names are out because "Turnout" in one project summed to more than 25 miles.
- **Facts** *(measured 2026-12-20 with geopandas)*: EPSG:4326, 1,539 MultiLineString features, 89 canals, 4,494 miles, fields `canal`, `kind` (Canal, Pipe, Tunnel, Flume), `project`, `miles`, `total_miles`.

### canals_minor
- **Role**: All other conveyance lines: laterals, drains, wasteways and short canals. Too fine to draw as lines at national scale. A draft of the national sheet buffered them 1.9 pt and rounded them into "irrigated district" patches, which read well; the sheet later lost its canals.
- **Source**, **Processing**: As `canals_main`; the lines that are not main.
- **Rationale**: Made 2026-12-20. In RustGIS these lines were a faint texture that the user did not like ("they don't look great in the gis version"), so the layer is kept apart for a different treatment.
- **Facts** *(measured 2026-12-20 with geopandas)*: EPSG:4326, 19,124 MultiLineString features, 13,168 miles, same fields.
