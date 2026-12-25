"""The standing lighthouses of Washington.

Position, color and nominal range are from the USCG Light List, Volume VI, 2025
(1/2/2025 edition of the data). Nominal range is how far the light can be seen, in
nautical miles, when the visibility is 10 nautical miles. The two dark towers are not in
the Light List; their positions are from OpenStreetMap.

Not here: Smith Island, Slip Point, Ediz Hook, Semiahmoo and Willapa Bay, where the
lighthouse is gone, and Skunk Bay, a private memorial with no Light List entry.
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


# Compass directions, from the light, in which it cannot be seen: start and end, clockwise.
# The Light List gives bearings from the sea to the light, so these are 180 degrees away.
# For North Head it says "obscured eastward of 181", which is the land side.
HIDDEN = {
    'North Head': (1, 180),
    'Turn Point': (80.5, 177),
    'Browns Point': (37, 182),
    'Gig Harbor': (342, 93),
}


# The lights with a turning lens or beacon, from sources read on 2026-12-24. All others
# send their flash in all directions at once. Evidence and conflicts: output/LAYERS.md.
TURNS = {'Lime Kiln', 'New Dungeness', 'Point Wilson', 'Point No Point', 'West Point',
         'Alki Point', 'Grays Harbor', 'North Head', 'Cape Disappointment'}

# Directions from the light in which Patos Island shows red, and the red range in
# nautical miles (OpenStreetMap). The Light List gives the sectors as bearings to it.
PATOS_RED, PATOS_RED_RANGE = [(191.5, 239.5), (277, 294)], 6


def degrees(dms):
    d, m, s = (float(v) for v in dms.split('-'))
    return d + m / 60 + s / 3600


def washington():
    """[(name, longitude, latitude, range in metres or None, colors)]"""
    return [(name, -degrees(lon), degrees(lat), nm and nm * 1852.0, colors)
            for name, (lat, lon, nm, colors) in WASHINGTON.items()]
