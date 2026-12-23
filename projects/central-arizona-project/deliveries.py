"""Water delivered by the Central Arizona Project in 2018 or 2025, by user and by place.

Typed from two CAP reports, in acre-feet: "Deliveries by Rate 2025" (USERS) and "Deliveries by
Recharge Facilities 2025" (RECHARGE), both run 2026-01-29. `by_reach` stops if a table does not
add up to its printed total. The reach of a recharge site or a city is our reading (PLACE):
CAP does not publish deliveries by turnout.

2018 (water_2018.csv) is the "Monthly Deliveries" report: each row is a user, or "user @ site".
It is the year of the sheet, because Arizona had no cuts then; 2025 was a shortage year.
"""
import csv
from pathlib import Path

FEDERAL_TOTAL, CITY_TOTAL, WHEELING_TOTAL, TOTAL = 323497, 546317, 1983, 871797

FEDERAL = {
    'Ak-Chin': 70595, 'APS': 222, 'CAGRD': 28639, 'Chandler': 22309, 'Del Webb': 5959,
    'Freeport': 10000, 'Freeport-Morenci': 25980, 'Gilbert': 17590, 'Goodyear': 7000,
    'GRIC': 34351, 'Mesa': 13415, 'Pascua Yaqui': 2205, 'Phoenix': 4317, 'Scottsdale': 25155,
    'Tempe': 172, 'Tohono Oodham ST': 14163, 'Tohono Oodham SX': 40425, 'WUCFD': 1000}
CITY = {
    'Avondale': 5416, 'AZ State Land': 23, 'AZWC Casa Grande': 8546, 'AZWC Coolidge': 2000,
    'AZWC Superstition': 5913, 'AZWC White Tank': 968, 'Belmont': 64, 'Buckeye': 1720,
    'CAGRD': 20065, 'Carefree': 914, 'Cave Creek': 2494, 'Chandler': 2214 + 8654,
    'Chaparral City': 7864, 'Copper World': 843, 'El Mirage': 1497, 'Eloy': 2119,
    'EPCOR AF': 11093, 'EPCOR PV': 3231, 'EPCOR SC': 4136, 'EPCOR SCW': 2372, 'EPCOR ST': 2404,
    'Florence': 2048, 'Freeport': 4259, 'Freeport-Miami': 2906, 'FWID': 2800, 'Gilbert': 7774,
    'Glendale': 16373, 'Goodyear': 10740, 'Marana': 2722, 'Maricopa Parks': 511, 'Mesa': 39743,
    'Metro DWID': 8460, 'Oro Valley': 10305, 'Peoria': 26826, 'Phoenix': 125619,
    'Queen Creek': 3617, 'Resolution': 1679, 'Rio Verde': 812, 'Scottsdale': 1000 + 47237,
    'Spanish Trail': 637, 'SRP': 1593, 'Surprise': 10249, 'Tempe': 4315, 'Tonto Hills': 65,
    'Tucson': 114191, 'Vail': 1857, 'WUCFD': 3429}
WHEELING = {'Queen Creek': 943 + 1040}

# Site: (printed total, {user: acre-feet}).
RECHARGE = {
    'NMIDD': (40171, {'AZWC Superstition': 790, 'CAGRD': 100, 'Chaparral City': 3600,
                      'Del Webb': 840, 'Eloy': 2070, 'EPCOR PV': 1911, 'EPCOR SC': 4039,
                      'EPCOR SCW': 2372, 'EPCOR ST': 2328, 'Florence': 2048, 'Resolution': 1679,
                      'Tohono Oodham SX': 17694, 'WUCFD': 700}),
    'QCID': (11155, {'AZWC Superstition': 850, 'CAGRD': 2500, 'Queen Creek': 5105,
                     'Tohono Oodham SX': 2700}),
    'Roosevelt ID': (5804, {'Goodyear': 5804}),
    'RWCD': (25373, {'AZWC Superstition': 1500, 'Freeport': 3494, 'Freeport-Miami': 2906,
                     'Freeport-Morenci': 14500, 'Gilbert': 2200, 'Tonto Hills': 28,
                     'WUCFD': 745}),
    'SRP': (23500, {'Avondale': 816, 'Chandler': 8200, 'Freeport': 6165, 'Gilbert': 819,
                    'Goodyear': 5000, 'Scottsdale': 2500}),
    'TID': (8334, {'Belmont': 64, 'Buckeye': 1525, 'CAGRD': 6745}),
    'CAIDD': (3855, {'AZWC Casa Grande': 1875, 'Freeport-Morenci': 1980}),
    'HIDD': (13718, {'AZWC Casa Grande': 735, 'AZWC Coolidge': 1600, 'GRIC': 10000,
                     'SRP': 1383}),
    'MSIDD': (2157, {'AZWC Casa Grande': 2157}),
    'ASARCO': (6397, {'Tohono Oodham SX': 6397}),
    'BKW': (13882, {'Marana': 2680, 'Metro DWID': 500, 'Tucson': 10702}),
    'BKW-Milewide': (588, {'Tucson': 588}),
    'CMID': (12097, {'Metro DWID': 7460, 'Spanish Trail': 637, 'Tucson': 4000}),
    'FICO': (9785, {'Freeport': 4600, 'Tucson': 5185}),
    'Kai-Red Rock': (6303, {'Metro DWID': 500, 'Oro Valley': 4000, 'Tucson': 1446, 'Vail': 357}),
    'AFRP': (7915 + 9868, {'Avondale': 1040 + 860, 'AZWC White Tank': 118, 'CAGRD': 1760 + 2605,
                           'Cave Creek': 806, 'Goodyear': 745, 'Peoria': 1594 + 2815,
                           'Tohono Oodham SX': 1852 + 3588}),
    'GRUSP': (2558, {'Chandler': 1370, 'Mesa': 300, 'Scottsdale': 818, 'Tempe': 70}),
    'HMRP': (26419, {'AZWC Superstition': 35, 'CAGRD': 5600, 'El Mirage': 1497,
                     'Surprise': 10249, 'Tohono Oodham ST': 3363, 'Tohono Oodham SX': 5675}),
    'SMRP': (15996, {'AZWC Superstition': 210, 'CAGRD': 12500, 'Gilbert': 1424, 'Goodyear': 862,
                     'Scottsdale': 1000}),
    'MAR 1B': (7734, {'GRIC': 7734}),
    'MAR 5': (19967, {'CAGRD': 13639, 'GRIC': 6328}),
    'MAR 6B': (9463, {'GRIC': 9463}),
    'MAR 8B': (826, {'GRIC': 826}),
    'PVRRF': (1857, {'AZWC Casa Grande': 1457, 'AZWC Coolidge': 400}),
    'AVRP': (7200, {'Phoenix': 7200}),
    'CAVSARP': (51967, {'Oro Valley': 3500, 'Tucson': 48467}),
    'LSCRP': (7747, {'CAGRD': 255, 'Copper World': 843, 'FWID': 2800, 'Oro Valley': 2805,
                     'Tohono Oodham SX': 1044}),
    'PMRRP': (21001, {'CAGRD': 3000, 'Tucson': 18001}),
    'SAVSARP': (56874, {'Gilbert': 1000, 'Marana': 42, 'Pascua Yaqui': 1514, 'Peoria': 2000,
                        'Phoenix': 20016, 'Scottsdale': 5000, 'Tucson': 25802, 'Vail': 1500}),
}

# The reach that serves a place. A reach has the name of the plant at its start.
PLACE = {
    'Little Harquahala': ['TID', 'HVID'],
    'Hassayampa': [
        'Roosevelt ID', 'SRP', 'AFRP', 'GRUSP', 'HMRP', 'MWD', 'Wetlands', 'CAGRD',
        'APS', 'Avondale', 'AZ State Land', 'AZWC White Tank', 'Buckeye', 'Carefree',
        'Cave Creek', 'Chandler', 'Chaparral City', 'Del Webb', 'EPCOR AF', 'EPCOR PV',
        'EPCOR SC', 'EPCOR ST', 'Glendale', 'Goodyear', 'Maricopa Parks', 'Peoria', 'Phoenix',
        'Rio Verde', 'Scottsdale', 'SRP direct', 'Tempe'],
    'Salt-Gila': [
        'NMIDD', 'QCID', 'RWCD', 'SMRP', 'HIDD', 'PVRRF', 'MAR 1B', 'MAR 5', 'MAR 6B', 'MAR 8B',
        'AZWC Superstition', 'Freeport-Morenci', 'Gilbert', 'GRIC', 'Mesa', 'Queen Creek',
        'Tonto Hills', 'WUCFD', 'SCIDD', 'Freeport-Miami'],
    'Brady': ['MSIDD', 'CAIDD', 'Ak-Chin', 'AZWC Casa Grande', 'Eloy', 'Tohono Oodham ST'],
    'Picacho': ['Kai-Red Rock'],
    'Red Rock': ['CMID', 'LSCRP', 'AVRP'],
    'Twin Peaks': ['BKW'],
    'Sandario': ['CAVSARP', 'BKW-Milewide'],
    'Brawley': ['SAVSARP'],
    'Black Mountain': ['PMRRP', 'FICO', 'ASARCO', 'Pascua Yaqui', 'Tohono Oodham SX', 'Vail',
                       'Tucson'],
}


TOTAL_2018 = 1479230
SMALL_2018 = {'Temporary Uses'}      # 806 acre-feet with no place


def by_reach_2018():
    reach = {place: name for name, places in PLACE.items() for place in places}
    water = {}
    with open(Path(__file__).parent / 'water_2018.csv') as f:
        for row in csv.DictReader(f):
            name = row['row'].split('] ')[-1]
            user, at, site = name.partition(' @')
            if at:
                # One row has lost its site in the report; the user's other water is at RWCD.
                place = site.strip() or 'RWCD'
                place = 'Wetlands' if place.startswith('Wetlands') else place
            else:
                place = (user.replace(',', '').replace("O'odham - ", 'Oodham ')
                         .replace('WUCFD Apache Junction', 'WUCFD').replace(' DWID', '')
                         .replace(' WC', '').replace('Maricopa Cty P&R', 'Maricopa Parks')
                         .replace(' Utilities', ''))
            place = 'small uses' if place in SMALL_2018 else place
            water[place] = water.get(place, 0) + int(row['acre_feet'])
    assert abs(sum(water.values()) - TOTAL_2018) <= 5, sum(water.values())
    return [(reach.get(place, 'Hassayampa') if place == 'small uses' else reach[place],
             place, amount) for place, amount in water.items()]


def by_reach(year):
    return {2018: by_reach_2018, 2025: by_reach_2025}[year]()


def by_reach_2025():
    """[(reach, place, acre-feet)], each acre-foot one time."""
    for table, total in ((FEDERAL, FEDERAL_TOTAL), (CITY, CITY_TOTAL), (WHEELING, WHEELING_TOTAL)):
        assert sum(table.values()) == total, (sum(table.values()), total)
    left = {}
    for table in (FEDERAL, CITY, WHEELING):
        for user, water in table.items():
            left[user] = left.get(user, 0) + water
    assert sum(left.values()) == TOTAL
    water = {}
    for site, (total, users) in RECHARGE.items():
        assert abs(sum(users.values()) - total) <= 1, (site, sum(users.values()), total)
        water[site] = sum(users.values())
        for user, part in users.items():
            left[user] -= part
    for user, rest in left.items():
        assert rest >= -400, (user, rest)      # the two reports differ a little for some users
        if rest:
            water['SRP direct' if user == 'SRP' else user] = rest
    reach = {place: name for name, places in PLACE.items() for place in places}
    rows, small = [], 0
    for place, amount in water.items():
        if place not in reach:
            assert abs(amount) < 100, (place, amount)
            small += amount
            continue
        rows.append((reach[place], place, amount))
    if small:
        rows.append(('Hassayampa', 'small differences', small))
    assert sum(r[2] for r in rows) == TOTAL
    return rows

