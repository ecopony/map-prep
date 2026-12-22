"""The Colorado River ledger: gains and losses from the headwaters to the delta, in million
acre-feet a year, for the Minard map (Water in the West, map 6).

    uv run main.py [--fetch]

Reads Reclamation's use reports and natural flow, and USGS gauges (COLORADO_DIR), and writes
output/ledger.csv (the 2006-2025 average, in river order, with a running total) and
output/ledger_by_year.csv. --fetch downloads the sources that are missing. Needs `pdftotext`
(poppler). Stops if a table does not add up to its printed total.
"""
import argparse
import io
import os
import re
import subprocess
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import dotenv
import pandas as pd

dotenv.load_dotenv(dotenv.find_dotenv())
OUT = Path(__file__).parent / 'output'

YEARS = range(2006, 2026)
REPORTS = ('2006-2010', '2011-2015', '2016-2020', '2021-2025')
DAY_CFS = 86400 / 43560  # acre-feet in one day of one cubic foot per second

LC = 'https://www.usbr.gov/lc/region/g4000'
NWIS = ('https://waterservices.usgs.gov/nwis/dv/?format=rdb&sites={}&parameterCd=00060'
        '&statCd=00003&startDT=2006-01-01&endDT=2025-12-31')
RISE = ('https://data.usbr.gov/rise/api/result/download?type=csv&itemId={}'
        '&after=2005-12-25&before=2026-01-05&order=ASC')

# One table a year for each basin: use by tributary and type.
BY_TRIBUTARY = {f'UC-{n}' for n in range(2, 7)} | {f'LC-{n}' for n in range(4, 9)}

GAUGES = {
    'lees_ferry': '09380000', 'paria': '09382000', 'little_colorado': '09402000',
    'grand_canyon': '09402500', 'virgin': '09415000', 'hoover': '09421500',
    'bill_williams': '09426000', 'gila': '09520500',
}
STORAGE = {'powell': 509, 'mead': 6124, 'flaming_gorge': 337, 'blue_mesa': 76, 'navajo': 613}
# Natural flow of each river, by the gauge at its lower end. `other` is the rest above Lees Ferry.
RIVERS = {'colorado': '09180500', 'green': '09315000', 'san_juan': '09379500'}

# The user tables of 2006-2009 are scanned pictures. Read by eye 2026-12-22, in acre-feet:
# (diversions, returns, printed consumptive use). `mitigation` is Imperial's Salton Sea water.
# In 2006 its 20,000 acre-feet are a charge for water of 2004-2005 (footnote 11), not a diversion.
SCANNED = {
    2006: {'cap': (1427586 + 189127, 0, 1616713), 'mwd': (594544 + 172 + 40842, 3134, 632424),
           'crit': (602910 + 11859, 229864 + 33813, 351092),
           'palo_verde': (851320, 448749 + 47673, 354898),
           'imperial': (2994325, 84645, 2909680), 'mitigation': (0, 0, 0),
           'coachella': (339065, 9743, 329322)},
    2007: {'cap': (1610753, 0, 1610753), 'mwd': (638664 + 4500 + 73125, 2833, 713456),
           'crit': (600890 + 11742, 216035 + 33696, 362901),
           'palo_verde': (917090, 490385 + 51358, 375347),
           'imperial': (2952526, 79772, 2872754), 'mitigation': (23871, 565, 23306),
           'coachella': (321174, 9203, 311971)},
    2008: {'cap': (1561719, 0, 1561719), 'mwd': (821212 + 6013 + 80582, 2957, 904850),
           'crit': (631570 + 11657, 210925 + 35378, 396924),
           'palo_verde': (881220, 456875 + 49350, 374995),
           'imperial': (2919108, 93992, 2825116), 'mitigation': (27173, 1088, 26085),
           'coachella': (310159, 11095, 299064)},
    2009: {'cap': (1659808, 0, 1659808), 'mwd': (967495 + 140188, 2451, 1105232),
           'crit': (638190 + 11390, 212352 + 35727, 401501),
           'palo_verde': (746790, 420005 + 41820, 284965),
           'imperial': (2679356, 112644, 2566713), 'mitigation': (31700, 1542, 30158),
           'coachella': (322730, 14170, 308560)},
}
USERS = {
    'cap': 'CENTRAL ARIZONA (PROJECT|WATER CONSERVATION DISTRICT)', 'mwd': '(THE )?METROPOLITAN WATER DISTRICT',
    'crit': 'COLORADO RIVER INDIAN RES', 'palo_verde': 'PALO VERDE IRRIGATION DISTRICT',
    'imperial': 'IMPERIAL IRRIGATION DISTRICT', 'coachella': 'COACHELLA VALLEY WATER DISTRICT',
}


def sources(base):
    """Every source file, with its address."""
    files = {base / f'cul_system_draft_{r}.pdf':
             f'{LC}/4200Rpts/CULReport/DRAFT%20CUL%20Report%20{r}_2026-12-18.pdf' for r in REPORTS}
    files |= {base / f'decree/{y}.pdf': f'{LC}/4200Rpts/DecreeRpt/{y}/{y}.pdf' for y in YEARS}
    files |= {base / f'rise_{i}.csv': RISE.format(i) for i in STORAGE.values()}
    files[base / 'nwis_gauges_dv.rdb'] = NWIS.format(','.join(GAUGES.values()))
    return files


def fetch(base):
    # The two natural flow workbooks have no stable address; see output/LAYERS.md.
    (base / 'decree').mkdir(parents=True, exist_ok=True)
    missing = [(u, p) for p, u in sources(base).items() if not p.exists()]
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda a: urllib.request.urlretrieve(*a), missing))


def text(pdf):
    return subprocess.run(['pdftotext', '-layout', str(pdf), '-'], check=True,
                          capture_output=True, text=True).stdout.replace('\f', '\n').split('\n')


def numbers(s):
    """The numbers in a table row; one in brackets is negative."""
    found = re.findall(r'(?<!\S)(\(?-?[\d,]*\d(?:\.\d+)?\)?)(?!\S)', s)
    return [float(n.strip('()').replace(',', '')) * (-1 if n[0] == '(' else 1) for n in found]


def close(name, a, b, tolerance):
    if abs(a - b) > tolerance:
        raise SystemExit(f'{name}: {a:,.1f} is not {b:,.1f}')


def use_report(lines):
    """Consumptive use of one five-year report: {(year, item): thousand acre-feet}."""
    out, table, year = {}, None, None
    for line in lines:
        title = re.match(r'\s*((?:C|UC|LC)-\d+)\s.*?(20\d\d)', line)
        if title and '....' not in line:
            table, year = title[1], int(title[2])
            continue
        if table in ('UC-1', 'LC-1'):
            m = re.match(r'\s*(Flaming Gorge|Blue Mesa|Morrow Point|Lake Powell|Mead|Mohave|'
                         r'Havasu|TOTAL)\s+(?=\d)(.*)', line)
            if m:
                values = numbers(m[2])
                close(f'{table} {m[1]} average', sum(values[:5]) / 5, values[5], .15)
                for y, v in enumerate(values[:5], year):  # the title has the first year
                    out[y, f'evap {table} {m[1]}'] = v
        elif table == 'LC-3':
            m = re.match(r'\s*(20\d\d)\s+(Arizona|California|Nevada|TOTAL)\s+(.*)', line)
            if m:
                v = numbers(m[3])
                close(f'LC-3 {m[1]} {m[2]}', sum(v[:5]), v[5], .3)
                out[int(m[1]), f'main {m[2]}'] = v[5]
                out[int(m[1]), f'canals {m[2]}'] = v[3] + v[4]
                if m[2] == 'TOTAL':
                    for name, value in zip(('treaty', 'bypass', 'excess'), v[6:9], strict=True):
                        out[int(m[1]), f'mexico {name}'] = value
        elif table in BY_TRIBUTARY:
            m = re.match(r'\s*(Upper Basin|Lower Basin Tributary)\s+(\S.*?)\s{2,}(.*)', line)
            if m:
                v = numbers(m[3])
                close(f'{table} {year} {m[2]}', sum(v[:8]), v[8], .5)
                for name, value in (('irrigation', v[1]), ('outside', v[6]), ('within', v[7]),
                                    ('total', v[8])):
                    out[year, f'{m[1]} / {m[2]} / {name}'] = value
    return out


def use_by_user(year, lines):
    """Consumptive use of the large Lower Basin users in one year, in acre-feet."""
    if year in SCANNED:
        for user, (diverted, returned, use) in SCANNED[year].items():
            close(f'{year} {user}', diverted - returned, use, 2)
        return {user: v[2] for user, v in SCANNED[year].items()}
    out = {}
    for user, name in USERS.items():
        for i, line in enumerate(lines):
            if user in out or not re.match(rf'\s*{name}', line, re.I) or 'diversion at' in line.lower():
                continue
            rows = []
            for row in lines[i + 1:i + 22]:
                if user == 'imperial' and re.match(rf'\s*{USERS["coachella"]}', row, re.I):
                    break
                if re.search('consumptive use', row, re.I):
                    v = numbers(re.split('consumptive use', row, flags=re.I)[-1])[-13:]
                    if len(v) == 13:
                        close(f'{year} {user} months', sum(v[:12]), v[12], 15)
                        rows.append((bool(re.search('total', row, re.I)), v[12]))
                        if user != 'imperial':
                            break
            if not rows:
                continue
            if user == 'imperial':
                # Direct diversions, then water from Brock Reservoir, then the total of both.
                k = next(k for k, r in enumerate(rows) if r[0])
                out['mitigation'] = sum(r[1] for r in rows[k + 1:])
                out[user] = rows[k][1]
            else:
                out[user] = rows[0][1]
    if set(out) != set(USERS) | {'mitigation'}:
        raise SystemExit(f'{year}: found only {sorted(out)}')
    return out


def gauges(path):
    """Measured flow by year, in thousand acre-feet."""
    rows = [line.split('\t') for line in path.read_text().splitlines() if line.startswith('USGS')]
    d = pd.DataFrame([(r[1], int(r[2][:4]), float(r[3])) for r in rows], columns=['id', 'year', 'cfs'])
    t = d.groupby(['year', 'id']).cfs.agg(['sum', 'count'])
    if t['count'].min() < 365:
        raise SystemExit(f'days are missing: {t[t["count"] < 365]}')
    t = (t['sum'] * DAY_CFS / 1000).unstack()
    return t.rename(columns={v: k for k, v in GAUGES.items()})


def stored(path):
    """Storage on each day, in thousand acre-feet."""
    body = path.read_text().split('"#SERIES DATA#"')[1].split('\n', 1)[1]
    d = pd.read_csv(io.StringIO(body))
    return d.set_index(d['Datetime (UTC)'].str[:10]).Result.astype(float) / 1000


def drawdown(path):
    """Storage lost in each year, in thousand acre-feet."""
    s = stored(path)
    return pd.Series({y: s[f'{y}-01-01'] - s[f'{y + 1}-01-01'] for y in YEARS})


def natural(base):
    """Natural flow at Lees Ferry by year, the long-term mean, and the share of each river."""
    d = pd.read_excel(base / 'natural_flow_estimate_latest.xlsx', engine='calamine',
                      sheet_name='CY_Natural_Flow_Full').set_index('CY')['Natural Flow'] / 1000
    t = pd.read_excel(base / 'natural_flows_1906-2020.xlsx', engine='calamine', header=None,
                      sheet_name='AnnualCYTotalNaturalFlow')
    column = {str(v): c for c, v in t.iloc[2].items()}
    t = t[pd.to_numeric(t[2], errors='coerce').between(2006, 2020)]
    mean = {k: pd.to_numeric(t[column[g]]).mean() for k, g in
            (RIVERS | {'lees_ferry': GAUGES['lees_ferry']}).items()}
    share = {k: mean[k] / mean['lees_ferry'] for k in RIVERS}
    share['other'] = 1 - sum(share.values())
    return d.loc[list(YEARS)], d.loc[1906:2025].mean(), share


def by_year(base):
    use = {}
    with ThreadPoolExecutor() as pool:
        for part in pool.map(lambda r: use_report(text(base / f'cul_system_draft_{r}.pdf')), REPORTS):
            use |= part
        users = dict(zip(YEARS, pool.map(
            lambda y: use_by_user(y, [] if y in SCANNED else text(base / f'decree/{y}.pdf')), YEARS)))
    u = pd.Series(use).unstack().loc[list(YEARS)]
    if u.isna().any().any():
        raise SystemExit(f'years are missing in {list(u.columns[u.isna().any()])}')
    w = pd.DataFrame(users).T / 1000
    g = gauges(base / 'nwis_gauges_dv.rdb')
    s = pd.DataFrame({k: drawdown(base / f'rise_{i}.csv') for k, i in STORAGE.items()})
    flow, long_mean, share = natural(base)

    # The use reports print the canals of each state. They must agree with the user tables.
    canals = w[['mwd', 'imperial', 'mitigation', 'coachella']].sum(axis=1)
    for y in YEARS:
        close(f'{y} Arizona canal', w.cap[y], u.loc[y, 'canals Arizona'], .2)
        close(f'{y} California canals', canals[y], u.loc[y, 'canals California'], .3)
    lower_main = u[['main Arizona', 'main California', 'main Nevada']].sum(axis=1)
    for y in YEARS:
        close(f'{y} three states', lower_main[y], u.loc[y, 'main TOTAL'], .3)

    t = pd.DataFrame(index=pd.Index(YEARS, name='year'))
    trib = {'colorado': 'Upper Main Stem', 'green': 'Green River', 'san_juan': 'San Juan - Colorado Rivers'}
    for river, name in trib.items():
        c = f'Upper Basin / {name} / '
        t[f'natural_{river}'] = flow * share[river]
        t[f'export_{river}'] = -u[c + 'outside']
        t[f'moved_{river}'] = -u[c + 'within']
        t[f'irrigation_{river}'] = -u[c + 'irrigation']
        t[f'other_use_{river}'] = -(u[c + 'total'] - u[c + 'outside'] - u[c + 'within'] - u[c + 'irrigation'])
    t['natural_other'] = flow * share['other']
    t['evap_blue_mesa'] = -(u['evap UC-1 Blue Mesa'] + u['evap UC-1 Morrow Point'])
    t['evap_flaming_gorge'] = -u['evap UC-1 Flaming Gorge']
    t['evap_powell'] = -u['evap UC-1 Lake Powell']
    t['storage_upper'] = s.powell + s.flaming_gorge + s.blue_mesa + s.navajo
    for k in ('paria', 'little_colorado', 'virgin', 'bill_williams', 'gila'):
        t[k] = g[k]
    t['canyon_springs'] = g.grand_canyon - g.lees_ferry - g.paria - g.little_colorado
    t['evap_mead'] = -u['evap LC-1 Mead']
    t['nevada'] = -u['main Nevada']
    t['storage_mead'] = s.mead
    t['evap_mohave'] = -u['evap LC-1 Mohave']
    t['evap_havasu'] = -u['evap LC-1 Havasu']
    t['evap_lower_dams'] = -(u['evap LC-1 TOTAL'] - u[['evap LC-1 Mead', 'evap LC-1 Mohave',
                                                       'evap LC-1 Havasu']].sum(axis=1))
    for k in ('cap', 'mwd', 'crit', 'palo_verde', 'coachella'):
        t[k] = -w[k]
    t['imperial'] = -(w.imperial + w.mitigation)
    t['arizona_other'] = -(u['main Arizona'] - w.cap - w.crit)
    t['california_other'] = -(u['main California'] - w[['mwd', 'palo_verde', 'imperial', 'mitigation',
                                                        'coachella']].sum(axis=1))
    for k in ('treaty', 'bypass', 'excess'):
        t[f'mexico_{k}'] = -u[f'mexico {k}']
    if (t[['arizona_other', 'california_other']] > 0).any().any():
        raise SystemExit('the users are more than their state')
    checks = g[['lees_ferry', 'hoover']].rename(columns=lambda c: f'gauge_{c}')
    gila = 'Lower Basin Tributary / Gila River / '
    context = pd.DataFrame({'gila_use': u[gila + 'total'] - u[gila + 'within'],
                            'natural_lees_ferry': flow})
    return t, checks, context, long_mean


CUL, DECREE = 'Reclamation use report (draft)', 'Reclamation Lower Basin accounting'
FLOW, USGS, RISE_ = 'Reclamation natural flow', 'USGS gauge', 'Reclamation storage'
# Every row in river order: item in ledger_by_year, reach, label, kind, source.
# A `gauge` row is a checkpoint: the difference to the running total becomes an `unexplained` row.
ROWS = [
    ('natural_colorado', 'Upper Colorado', 'Colorado and Gunnison, natural flow', 'gain', FLOW),
    ('export_colorado', 'Upper Colorado', 'Tunnels to the Front Range', 'export', CUL),
    ('irrigation_colorado', 'Upper Colorado', 'Irrigation, upper Colorado', 'use', CUL),
    ('other_use_colorado', 'Upper Colorado', 'Other use, upper Colorado', 'use', CUL),
    ('moved_colorado', 'Upper Colorado', 'Moved to the San Juan basin', 'transfer', CUL),
    ('evap_blue_mesa', 'Upper Colorado', 'Evaporation, Blue Mesa and Morrow Point', 'evaporation', CUL),
    ('natural_green', 'Green', 'Green, natural flow', 'gain', FLOW),
    ('export_green', 'Green', 'Exports from the Green', 'export', CUL),
    ('irrigation_green', 'Green', 'Irrigation, Green', 'use', CUL),
    ('other_use_green', 'Green', 'Other use, Green', 'use', CUL),
    ('moved_green', 'Green', 'Moved inside the basin, Green', 'transfer', CUL),
    ('evap_flaming_gorge', 'Green', 'Evaporation, Flaming Gorge', 'evaporation', CUL),
    ('natural_san_juan', 'San Juan', 'San Juan, natural flow', 'gain', FLOW),
    ('moved_san_juan', 'San Juan', 'Received from the upper Colorado', 'transfer', CUL),
    ('export_san_juan', 'San Juan', 'Exports from the San Juan', 'export', CUL),
    ('irrigation_san_juan', 'San Juan', 'Irrigation, San Juan', 'use', CUL),
    ('other_use_san_juan', 'San Juan', 'Other use, San Juan', 'use', CUL),
    ('natural_other', 'Lake Powell', 'Small rivers above Lees Ferry, natural flow', 'gain', FLOW),
    ('evap_powell', 'Lake Powell', 'Evaporation, Lake Powell', 'evaporation', CUL),
    ('storage_upper', 'Lake Powell', 'Drawn from storage, Powell and upper reservoirs', 'storage', RISE_),
    ('gauge_lees_ferry', 'Lees Ferry', 'Lees Ferry', 'gauge', USGS),
    ('paria', 'Grand Canyon', 'Paria', 'gain', USGS),
    ('little_colorado', 'Grand Canyon', 'Little Colorado', 'gain', USGS),
    ('canyon_springs', 'Grand Canyon', 'Springs and creeks of the Grand Canyon', 'gain', USGS),
    ('virgin', 'Lake Mead', 'Virgin', 'gain', USGS),
    ('evap_mead', 'Lake Mead', 'Evaporation, Lake Mead', 'evaporation', CUL),
    ('nevada', 'Lake Mead', 'Nevada (Las Vegas)', 'use', CUL),
    ('storage_mead', 'Lake Mead', 'Drawn from storage, Lake Mead', 'storage', RISE_),
    ('gauge_hoover', 'Hoover Dam', 'Hoover Dam', 'gauge', USGS),
    ('evap_mohave', 'Lake Mohave', 'Evaporation, Lake Mohave', 'evaporation', CUL),
    ('bill_williams', 'Lake Havasu', 'Bill Williams', 'gain', USGS),
    ('evap_havasu', 'Lake Havasu', 'Evaporation, Lake Havasu', 'evaporation', CUL),
    ('mwd', 'Lake Havasu', 'Colorado River Aqueduct (Metropolitan)', 'export', DECREE),
    ('cap', 'Lake Havasu', 'Central Arizona Project', 'export', DECREE),
    ('crit', 'Headgate Rock Dam', 'Colorado River Indian Reservation, Arizona', 'use', DECREE),
    ('palo_verde', 'Palo Verde Dam', 'Palo Verde Irrigation District', 'use', DECREE),
    ('evap_lower_dams', 'Imperial Dam', 'Evaporation, diversion dams', 'evaporation', CUL),
    ('imperial', 'Imperial Dam', 'Imperial Irrigation District', 'export', DECREE),
    ('coachella', 'Imperial Dam', 'Coachella Valley', 'export', DECREE),
    ('arizona_other', 'Imperial Dam', 'Other Arizona users, mostly Yuma', 'use', CUL),
    ('california_other', 'Imperial Dam', 'Other California users', 'use', CUL),
    ('gila', 'Yuma', 'Gila, what reaches the Colorado', 'gain', USGS),
    ('mexico_treaty', 'Morelos Dam', 'Mexico, under the 1944 treaty', 'delivery', CUL),
    ('mexico_bypass', 'Morelos Dam', 'Salty drain water to the Santa Clara wetland', 'delivery', CUL),
    ('mexico_excess', 'Morelos Dam', 'Mexico, more than the treaty', 'delivery', CUL),
]


def ledger(t, checks):
    rows, running = [], 0.0

    def add(item, reach, label, kind, source, values):
        nonlocal running
        maf = values.mean() / 1000
        running += 0 if kind == 'gauge' else maf
        rows.append({'order': len(rows) + 1, 'reach': reach, 'item': item, 'label': label, 'kind': kind,
                     'maf': maf, 'running_maf': running, 'low_maf': values.min() / 1000,
                     'high_maf': values.max() / 1000, 'source': source})

    done = pd.Series(0.0, index=t.index)
    for item, reach, label, kind, source in ROWS:
        if kind == 'gauge':
            gap = checks[item] - done
            add(f'unexplained_{item[6:]}', reach, f'Not explained, to {label}', 'unexplained',
                'difference', gap)
            done += gap
            add(item, reach, label, kind, source, checks[item])
        else:
            add(item, reach, label, kind, source, t[item])
            done += t[item]
    add('unexplained_border', 'Morelos Dam', 'Not explained, Hoover Dam to the border',
        'unexplained', 'difference', -done)
    if missing := set(t) - {r[0] for r in ROWS}:
        raise SystemExit(f'not in the ledger: {missing}')
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--fetch', action='store_true', help='download the sources that are missing')
    args = ap.parse_args()
    base = Path(os.environ['COLORADO_DIR']).expanduser()
    if args.fetch:
        fetch(base)
    t, checks, context, long_mean = by_year(base)
    table = ledger(t, checks)
    OUT.mkdir(exist_ok=True)
    table.round(3).to_csv(OUT / 'ledger.csv', index=False)
    pd.concat([t, checks, context], axis=1).rename_axis('year').round(1).to_csv(OUT / 'ledger_by_year.csv')
    lakes = pd.DataFrame({k: stored(base / f'rise_{STORAGE[k]}.csv') for k in ('powell', 'mead')})
    firsts = lakes[lakes.index.str.endswith('-01')].loc['2006-01-01':'2026-01-01']
    if len(firsts) != 241 or firsts.isna().any().any():
        raise SystemExit('the storage of Powell and Mead has gaps')
    (firsts / 1000).round(3).rename_axis('date').to_csv(OUT / 'storage.csv')
    print(table[['reach', 'label', 'kind', 'maf', 'running_maf', 'low_maf', 'high_maf']]
          .to_string(index=False, float_format='{:.3f}'.format))
    print('\nby kind:', table[table.kind != 'gauge'].groupby('kind').maf.sum().round(3).to_dict())
    print(f'natural flow at Lees Ferry: {context.natural_lees_ferry.mean() / 1000:.2f}; '
          f'1906-2025: {long_mean / 1000:.2f}; '
          f'Gila use without Colorado water: {context.gila_use.mean() / 1000:.2f}')


if __name__ == '__main__':
    main()
