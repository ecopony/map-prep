"""The standing lighthouses of Washington, and of the coast of Oregon and California.

Position, color and nominal range are from the USCG Light List, Volume VI, 2025
(1/2/2025 edition of the data). Nominal range is how far the light can be seen, in
nautical miles, when the visibility is 10 nautical miles. The two dark towers are not in
the Light List; their positions are from OpenStreetMap.

Not here: Smith Island, Slip Point, Ediz Hook, Semiahmoo and Willapa Bay, where the
lighthouse is gone, and Skunk Bay, a private memorial with no Light List entry. In Oregon
and California: Point Arguello, Ballast Point, Point Blunt, Lime Point and Ano Nuevo, where
no tower stands; Old Point Loma, 1 km from the new light and one point with it here; Cape Mendocino and Table Bluff, whose towers were moved to other towns;
Warrior Rock and other lights on rivers and bays above the sea; and decorative or replica
towers.
"""

# name: (latitude, longitude, range in nautical miles or None if dark, colors)
WASHINGTON = {
    'Patos Island': ('48-47-20.413', '122-58-16.902', 9, 'W'),
    'Turn Point': ('48-41-19.646', '123-14-14.700', 8, 'W'),
    'Lime Kiln': ('48-30-57.136', '123-09-09.097', 17, 'W'),
    'Burrows Island': ('48-28-40.599', '122-42-48.829', 7, 'W'),
    'Cattle Point': ('48-27-02.325', '122-57-48.074', 7, 'W'),
    # The lamp is on a skeleton tower next to the lighthouse of 1857.
    'Cape Flattery': ('48-23-31.183', '124-44-13.015', 14, 'W'),
    'New Dungeness': ('48-10-54.298', '123-06-37.001', 18, 'W'),
    'Admiralty Head': ('48-09-39.003', '122-40-51.815', None, ''),
    'Point Wilson': ('48-08-38.984', '122-45-17.261', 15, 'WR'),
    'Marrowstone Point': ('48-06-05.813', '122-41-16.546', 7, 'W'),
    'Bush Point': ('48-01-51.105', '122-36-25.426', 7, 'W'),
    'Mukilteo': ('47-56-55.499', '122-18-22.534', 12, 'W'),
    'Point No Point': ('47-54-43.800', '122-31-36.592', 14, 'W'),
    'Destruction Island': ('47-40-27.792', '124-29-12.859', None, ''),
    'West Point': ('47-39-43.096', '122-26-08.593', 17, 'WR'),
    'Alki Point': ('47-34-34.597', '122-25-14.045', 16, 'W'),
    'Point Robinson': ('47-23-17.293', '122-22-27.710', 9, 'W'),
    # The Light List gives no range. 3 is from OpenStreetMap.
    'Gig Harbor': ('47-19-42.000', '122-34-24.000', 3, 'R'),
    'Browns Point': ('47-18-21.292', '122-26-39.413', 14, 'W'),
    'Dofflemyer Point': ('47-08-25.884', '122-54-26.233', 7, 'W'),
    'Grays Harbor': ('46-53-17.597', '124-07-00.949', 20, 'WR'),
    'North Head': ('46-17-56.078', '124-04-40.795', 18, 'W'),
    'Cape Disappointment': ('46-16-32.844', '124-03-07.831', 27, 'WR'),
}


# The Light List of 2025 gives no range for the next lights. Umpqua River: 21 white, 20 red,
# lists of 2003 to 2010. Yaquina Bay: 6 miles, lighthousefriends.com. Battery Point: 14, list
# of 2003. Santa Cruz: 16, list of 2010, before the new beacon of 2026. St. George Reef: no
# source; 14 is an assumption, as for the other LED lamps, and the sheet prints a "?".
ASSUMED = {'St. George Reef'}

OREGON = {
    'Tillamook Rock': ('45-56-15', '124-01-08', None, ''),
    'Cape Meares': ('45-29-11', '123-58-42', None, ''),
    'Yaquina Head': ('44-40-36.321', '124-04-46.054', 18, 'W'),
    'Yaquina Bay': ('44-37-27', '124-03-47', 6, 'W'),
    'Cleft of the Rock': ('44-17-27', '124-06-39', None, ''),
    'Heceta Head': ('44-08-14.715', '124-07-41.582', 25, 'W'),
    'Umpqua River': ('43-39-44.258', '124-11-54.719', 21, 'WWR'),
    'Cape Arago': ('43-20-28', '124-22-31', None, ''),
    'Coquille River': ('43-07-26', '124-25-27', None, ''),
    'Cape Blanco': ('42-50-13.301', '124-33-49.207', 26, 'W'),
    'Pelican Bay': ('42-02-30', '124-15-45', 11, 'W'),
}

CALIFORNIA = {
    'St. George Reef': ('41-50-14', '124-22-32', 14, 'W'),
    'Battery Point': ('41-44-39', '124-12-11', 14, 'W'),
    'Trinidad Head': ('41-03-06.869', '124-09-05.242', 14, 'W'),
    'Punta Gorda': ('40-14-58', '124-21-01', None, ''),
    'Point Cabrillo': ('39-20-54.905', '123-49-33.828', 22, 'W'),
    'Point Arena': ('38-57-17.139', '123-44-26.214', 14, 'W'),
    'Point Reyes': ('37-59-44.205', '123-01-23.413', 14, 'W'),
    'East Brother': ('37-57-47.543', '122-26-00.657', 14, 'W'),
    'Alcatraz': ('37-49-34.424', '122-25-19.710', 20, 'W'),
    'Point Bonita': ('37-48-56.132', '122-31-46.321', 18, 'W'),
    'Fort Point': ('37-48-38', '122-28-38', None, ''),
    'Yerba Buena': ('37-48-26.287', '122-21-43.932', 14, 'W'),
    'Mile Rocks': ('37-47-34.171', '122-30-37.405', 14, 'W'),
    'Farallon Island': ('37-41-57.105', '123-00-06.615', 14, 'W'),
    'Point Montara': ('37-32-11.324', '122-31-09.447', 14, 'W'),
    'Pigeon Point': ('37-10-54.281', '122-23-38.253', 14, 'W'),
    'Santa Cruz': ('36-57-05.340', '122-01-36.360', 16, 'W'),
    'Santa Cruz Harbor': ('36-57-38.544', '122-00-07.920', 8, 'G'),
    'Point Pinos': ('36-38-00.165', '121-56-01.432', 17, 'W'),
    'Point Sur': ('36-18-22.513', '121-54-05.621', 14, 'W'),
    'Piedras Blancas': ('35-39-56.250', '121-17-03.639', 13, 'W'),
    'Point San Luis': ('35-09-36.840', '120-45-37.822', 14, 'W'),
    'Point Conception': ('34-26-55.063', '120-28-14.574', 14, 'W'),
    'Santa Barbara': ('34-23-47.004', '119-43-21.539', 14, 'W'),
    'Point Hueneme': ('34-08-42.624', '119-12-35.919', 14, 'W'),
    'Anacapa Island': ('34-00-57.028', '119-21-34.460', 14, 'W'),
    'Point Vicente': ('33-44-31.072', '118-24-38.314', 14, 'W'),
    'Long Beach': ('33-43-23.497', '118-11-12.590', 14, 'W'),
    'Los Angeles': ('33-42-30.810', '118-15-05.984', 14, 'G'),
    'Point Fermin': ('33-42-17.310', '118-17-38.408', 13, 'W'),
    'Point Loma': ('32-39-54.258', '117-14-33.601', 14, 'W'),
}


# Compass directions, from the light, in which it cannot be seen: start and end, clockwise.
# The Light List gives bearings from the sea to the light, so these are 180 degrees away.
# For North Head it says "obscured eastward of 181", which is the land side.
HIDDEN = {
    'North Head': (1, 180),
    'Turn Point': (80.5, 177),
    'Browns Point': (37, 182),
    'Gig Harbor': (342, 93),
    'Trinidad Head': (320, 140),                   # "obscured northward of 140"
    'Santa Cruz': (265, 40),
    'Santa Barbara': (270, 95),
    # The list says 296 to 155. As bearings to the light that would hide the open sea, so
    # these are directions from the light.
    'Point Hueneme': (296, 155),
}


# The lights with a turning lens or beacon, from sources read on 2026-12-24. All others
# send their flash in all directions at once. Evidence and conflicts: output/LAYERS.md.
TURNS = {'Lime Kiln', 'New Dungeness', 'Point Wilson', 'Point No Point', 'West Point',
         'Alki Point', 'Grays Harbor', 'North Head', 'Cape Disappointment',
         'Heceta Head', 'Umpqua River', 'Cape Blanco', 'Point Cabrillo', 'Alcatraz',
         'Santa Cruz', 'Piedras Blancas'}

# Directions from the light in which Patos Island shows red, and the red range in
# nautical miles (OpenStreetMap). The Light List gives the sectors as bearings to it.
PATOS_RED, PATOS_RED_RANGE = [(191.5, 239.5), (277, 294)], 6


def degrees(dms):
    d, m, s = (float(v) for v in dms.split('-'))
    return d + m / 60 + s / 3600


def on(sheet):
    """[(name, longitude, latitude, range in metres or None, colors)]"""
    towers = WASHINGTON if sheet == 'washington' else WASHINGTON | OREGON | CALIFORNIA
    return [(name, -degrees(lon), degrees(lat), nm and nm * 1852.0, colors)
            for name, (lat, lon, nm, colors) in towers.items()]
