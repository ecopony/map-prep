"""The sheets: text, classes and palettes, and the geometry the styles share."""
import os
from pathlib import Path

import dotenv
import geopandas as gpd
import numpy as np
import shapely
from shapely.geometry import MultiPolygon

from mapprep.vectorcraft import fill_holes, line_d, page_transform, polygons, rounded

dotenv.load_dotenv(dotenv.find_dotenv())

# Default: the geopackage that projects/rainfall writes.
DATA = Path(os.environ.get('RAINFALL_GPKG') or
            Path(__file__).resolve().parent.parent / 'rainfall/output/rainfall.gpkg')
CRS = 5070
TOLERANCE = 1500  # metres; more than this breaks up the small patches

W, H, M = 1584, 1224, 52  # 22 x 17 in, twice the finished sheet
TOP = 96
PRISM = "PRISM Climate Group, Oregon State University."
CREDIT = "Base map: Natural Earth. Map by Edward Copony."

# One entry per sheet. Colors and text follow the finished map.
# bands: driest to wettest. key: "breaks" puts values under the gaps, "ranges"
# puts a range under each block. light_on: classes that take light labels.
# meridian: (weight, opacity).
RESERVOIR_NOTE = ("Each ring is a reservoir that can hold 100,000 acre-feet\n"
                  "or more. Its area shows how much it can hold when full,\n"
                  "not how much water is in it today.")

MAPS = {
    "water-balance": {
        "layer": "water_balance_classes",
        "breaks": (-40, -20, -10, -5, 0, 5, 10, 20, 40),
        "bands": ["#543005", "#8C510A", "#BF812D", "#DFC27D", "#F9F0DA",
                  "#7FCBBD", "#38A493", "#0D8172", "#03604F", "#003C30"],
        "key": "breaks",
        "key_title": "Annual water balance (inches)",
        "light_on": (0, 1, 8, 9),
        "meridian": (1.8, 100),
        "title": ("WATER SURPLUS AND DEFICIT", "#7E2010"),
        "subtitle": "What the sky gives minus what it takes",
        "callouts": {"Phoenix": "59 inches short per year",
                     "Denver": "33 inches short per year",
                     "St. Louis": "Breaks even",
                     "New Orleans": "17 inches to spare"},
        "notes": (
            (938, "Water balance is a year’s rain and snow minus the water\n"
                  "the air could evaporate. Below zero, the sky takes back\n"
                  "more than it gives."),
            (1024, "72% of the lower 48 runs a deficit. Added up, the country’s\n"
                   "shortfall is about six times its surplus."),
            (1089, "Evaporation is potential, not actual: what a well-watered\n"
                   "surface would lose, estimated from 1991–2020\n"
                   "temperatures by the Hargreaves method.")),
        "credit": f"Precipitation and temperature: {PRISM} {CREDIT}",
    },
    "rainfall": {
        "layer": "rainfall_classes_smooth",
        "breaks": (5, 10, 15, 20, 30, 40, 60, 80, 100),
        # Medians of the finished export: the shading there darkens the class colors.
        "bands": ["#B64D39", "#CD6E26", "#E1A010", "#EAD007", "#B5E900",
                  "#69C819", "#289E39", "#157866", "#14547B", "#0A266A"],
        "key": "ranges",
        "key_title": "Annual precipitation (inches)",
        "light_on": (),
        "meridian": (1.5, 45),
        "title": ("WHERE THE RAIN FALLS", "#0F4C75"),
        "subtitle": "Average annual precipitation, 1991–2020",
        "callouts": {},
        "notes": (
            (938, "Rainfall is shown as annual normals. Totals include snow."),
            (981, "Modeled on a ~4 km grid from weather-station records."),
            (1024, "Bands are smoothed for legibility; actual totals vary\n"
                   "within each band.")),
        "credit": f"Precipitation: {PRISM} {CREDIT}",
    },
    "cadillac": {
        "layer": "rainfall_classes_cadillac",
        "breaks": (7, 20),
        # Medians of the finished export: the shading there darkens the class colors.
        "bands": ["#9E2F1C", "#C29136", "#BDCCB8"],
        "key": "ranges",
        "key_title": "Annual precipitation (inches)",
        "light_on": (),
        "meridian": (1.5, 45),
        "title": ("NO PLACE TO INHABIT AT ALL", "#7A0C0C"),
        "subtitle": "Where rain falls short of a farm — and short of a town — "
                    "by Marc Reisner’s lines",
        "callouts": {},
        "notes": (
            (938, "Under 20 inches a year, Marc Reisner wrote, is “hostile\n"
                  "terrain to a farmer” who depends on the sky alone."),
            (1003, "Seven inches or less is “arguably no place to inhabit at all.”"),
            (1046, "Rainfall is shown as 1991–2020 annual normals, including\n"
                   "snow. Class boundaries are smoothed for legibility."),
            (1111, "Thresholds and quotations: Marc Reisner, Cadillac Desert (1986).")),
        "credit": f"Precipitation: {PRISM} {CREDIT}",
    },
    # No classes: rivers.py draws this sheet. "layer" only gives it the same land.
    "rivers": {
        "layer": "rainfall_classes_cadillac",
        "light_on": (),
        "meridian": (1.5, 45),
        "title": ("RIVERS BY DISCHARGE", "#0F4C75"),
        "subtitle": "Each river drawn as wide as the water it carries",
        "callouts": {},
        "notes": (
            (938, "Line width is in proportion to average flow. A river\n"
                  "twice as wide carries twice the water."),
            (1003, "The Columbia carries about ten times the Colorado’s\n"
                   "water. The lower Mississippi carries more than thirty times."),
            (1068, "Flow is a modeled average for 1971–2000, not a gauge\n"
                   "record. Only large rivers are shown.")),
        "credit": f"River flow: HydroRIVERS, Lehner & Grill (2013), hydrosheds.org. {CREDIT}",
    },
    # No classes: reservoirs.py draws these two sheets. "layer" only gives them the same
    # land. "by" is what blue means: the purpose (map 5), or the owner (an earlier version,
    # kept to compare).
    "reservoirs-owner": {
        "layer": "rainfall_classes_cadillac",
        "by": "owner",
        "light_on": (),
        "meridian": (1.5, 45),
        "title": ("RESERVOIRS", "#0F4C75"),
        "subtitle": "Where the country stores its water, and how much",
        "callouts": {},
        "notes": (
            (938, RESERVOIR_NOTE),
            (1020, "Blue rings are the reservoirs of the Bureau of Reclamation.\n"
                   "The law limits it to the 17 western states. Grey rings are\n"
                   "the reservoirs of all other owners."),
            (1102, "The five largest reservoirs are all west of the 100th\n"
                   "meridian. Together they can hold a quarter of the water\n"
                   "on this map. Lake Mead and Lake Powell can hold more than\n"
                   "three years of the Colorado River.")),
        "credit": "Reclamation reservoirs: Bureau of Reclamation. Other reservoirs and all "
                  f"storage: National Inventory of Dams. Rivers: HydroRIVERS. {CREDIT}",
    },
    "reservoirs": {
        "layer": "rainfall_classes_cadillac",
        "by": "purpose",
        "light_on": (),
        "meridian": (1.5, 45),
        "title": ("RESERVOIRS", "#0F4C75"),
        "subtitle": "Where the country stores its water, and what for",
        "callouts": {},
        "notes": (
            (938, RESERVOIR_NOTE),
            (1020, "Blue rings are reservoirs that store water for irrigation.\n"
                   "Grey rings store it only for other purposes: flood control,\n"
                   "power, navigation and city supply."),
            (1102, "West of the 100th meridian, four-fifths of the storage\n"
                   "is in reservoirs that serve irrigation. East of it,\n"
                   "one-seventh is. The five largest reservoirs are all\n"
                   "west of the meridian.")),
        "credit": "Storage and purposes: National Inventory of Dams. Reclamation "
                  f"reservoirs: Bureau of Reclamation. Rivers: HydroRIVERS. {CREDIT}",
    },
}

# Test versions with a spot drawing (ornaments.py), to compare with the plain sheets.
MAPS["rivers-ornament"] = {**MAPS["rivers"], "ornament": "river"}
MAPS["reservoirs-ornament"] = {**MAPS["reservoirs"], "ornament": "dam"}


def context(to_page, name, frame):
    """Foreign land or lakes on the page, cut to the frame."""
    window = (-150, 5, -45, 68)
    gdf = gpd.read_file(DATA, layer=name, bbox=window)
    g = shapely.intersection(shapely.make_valid(gdf.geometry.values), shapely.box(*window))
    g = gpd.GeoSeries(shapely.segmentize(g, 0.5), crs=gdf.crs).to_crs(CRS).values
    g = shapely.make_valid(shapely.transform(g, to_page))
    return shapely.union_all(g).intersection(frame).simplify(0.4)


def geometry(layer, count, clear=(340, 20, W - 340, 130), bleed=20):
    """Project and generalize one sheet. Lakes that touch the clear box are left out.

    bleed: how far past the top and bottom of the page the neighbors and lakes go.

    sheets[c - 1] holds class c and every wetter one, so no gaps open.
    """
    if not DATA.exists():
        raise SystemExit(f'No {DATA}. Run projects/rainfall or set RAINFALL_GPKG.')
    bands = gpd.read_file(DATA, layer=layer).to_crs(CRS)
    bands = bands.sort_values('class').set_index('class')
    classes = shapely.make_valid(shapely.coverage_simplify(bands.geometry.values, TOLERANCE))
    states = gpd.read_file(DATA, layer='us_states').to_crs(CRS)
    states = shapely.make_valid(shapely.coverage_simplify(states.geometry.values, TOLERANCE))
    places = gpd.read_file(DATA, layer='populated_places').to_crs(CRS)
    to_page = page_transform(shapely.total_bounds(classes), W, M, TOP)
    page = {c: shapely.transform(g, to_page) for c, g in zip(bands.index, classes)}
    cities = {r['name']: to_page(np.array([[r.geometry.x, r.geometry.y]]))[0]
              for _, r in places.iterrows()}

    frame = shapely.box(-20, -bleed, W + 20, H + bleed)
    raw = shapely.union_all(list(page.values()))
    land = raw.buffer(1.6).buffer(-2.6).buffer(1)
    land = MultiPolygon(polygons(land, 10))
    near = context(to_page, 'surrounding_countries', frame)
    lakes = context(to_page, 'lakes', frame)
    clear = shapely.box(*clear)
    lakes = MultiPolygon([g for g in polygons(lakes, 45) if not g.intersects(clear)])
    # Rounding erases islands, spits and filled inlets, so a strip along the
    # coast takes its class from the unrounded bands.
    fringe = land.difference(land.buffer(-4.5))
    inlets = land.difference(raw)
    below = land
    sheets = []
    for c in range(1, count):
        exact = shapely.union_all([page[k] for k in range(c, count)])
        g = MultiPolygon(polygons(fill_holes(rounded(exact, 2.2), 20), 20))
        g = shapely.union_all([g, exact.intersection(fringe),
                               exact.buffer(5).intersection(inlets)])
        below = fill_holes(g, 8).intersection(below)  # close pinholes at inlets
        sheets.append(below)
    return {'page': page, 'states': shapely.transform(states, to_page), 'cities': cities,
            'to_page': to_page, 'land': land, 'near': near, 'lakes': lakes, 'sheets': sheets}


def state_lines(states, land):
    """Shared borders only, so the coast is not drawn twice."""
    edges = shapely.line_merge(shapely.union_all(
        [shapely.intersection(p, q) for i, p in enumerate(states)
         for q in states[i + 1:] if p.intersects(q)]))
    return shapely.MultiLineString(
        [g for g in shapely.get_parts(edges.intersection(land))
         if g.geom_type == 'LineString' and g.length > 3])


def draw_meridian(d, geo, look, top, place=None):
    """look: (weight, opacity). Dashes above `top` would run into the title.

    place: moves the dashes after that test, for a sheet that is not flat.
    """
    weight, opacity = look
    mer = gpd.read_file(DATA, layer='meridian_100_faded')
    dashes = [g for g in shapely.transform(mer.geometry.values, geo['to_page'])
              if g.bounds[1] > top and g.bounds[3] < 1010]
    if place:
        dashes = [place(g) for g in dashes]
    d.props(d.stroke(line_d(shapely.MultiLineString(dashes)), '100th meridian', 'Ink', weight),
            opacity=opacity)


def draw_cities(d, geo, sheet, r, edge, gap, halo, styles, at=None):
    """Dots and labels. A light label gets a halo in the color of the band it sits on.

    at: moves a city after its band is found, for a sheet that is not flat.
    """
    for city, (x, y) in geo['cities'].items():
        here = next((c for c, g in geo['page'].items()
                     if g.intersects(shapely.Point(x + 35, y))), None)
        dark = here in sheet['light_on']
        if at:
            x, y = at(x, y)
        d.dot(x, y, r, f'{city} dot', 'Line', 'Ink', edge)
        color = 'Line' if dark else 'Ink'
        lines = [(y + 5.5, ' '.join(city.split()), 16.5, styles[0])]
        if city in sheet['callouts']:
            lines.append((y + 21, sheet['callouts'][city], 12.5, styles[1]))
        for ty, s, size, style in lines:
            ref = d.label(x + gap, ty, s, size, color, style=style)
            d.outline(ref, f'Band {here}' if dark else 'Line', halo, join='round')
            d.props(ref, name=f'{city} halo')
        for ty, s, size, style in lines:
            d.label(x + gap, ty, s, size, color, style=style)


def ranges(breaks):
    inner = [f'{p}–{q}' for p, q in zip(breaks, breaks[1:])]
    return [f'< {breaks[0]}', *inner, f'> {breaks[-1]}']


KEY_X, KEY_Y = 820, 1042


def draw_key(d, sheet, height, title_style, block, meridian):
    """block(i, box) draws the color block of class i."""
    x0, y0, width, gap = KEY_X, KEY_Y, 57, 5.5
    breaks = sheet['breaks']
    d.label(x0, y0 - 18, sheet['key_title'], 17, style=title_style)
    for i in range(len(breaks) + 1):
        x = x0 + i * (width + gap)
        block(i, shapely.box(x, y0, x + width, y0 + height))
        if sheet['key'] == 'ranges':
            d.label(x + width / 2, y0 + height + 20, ranges(breaks)[i], 15, justify='center')
        elif i:
            d.label(x - gap / 2, y0 + height + 20, str(breaks[i - 1]).replace('-', '−'), 15,
                    justify='center')
    weight, opacity = meridian
    d.props(d.stroke(''.join(f'M{x0 + i * 13} {y0 + 68}h8' for i in range(5)), 'Key meridian',
                     'Ink', weight), opacity=opacity)
    d.label(x0 + 74, y0 + 73, '100th meridian', 15)
