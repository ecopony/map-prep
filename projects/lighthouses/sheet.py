"""The sheets: Washington, or the coast from Washington to California.

Every script reads `S`, the sheet that the command line names: --sheet washington (default)
or --sheet coast. Distances are km unless a name says points (page) or pixels.
"""
import sys
from types import SimpleNamespace

SHEETS = {
    'washington': SimpleNamespace(
        crs='EPSG:26910', page=(864, 1152),        # 12 x 16 in, 24 km to the inch
        width=288.0, height=384.0, west=326.0, south=5044.0, apron=12.0,
        cells=(range(45, 50), range(121, 127)),    # degrees north, degrees west
        full=(0.1, (3600, 4800)), draft=(0.3, (1080, 1440)),    # grid step, pixels
        exaggeration=3.2, lamp_height=1.6, glow=1.0, beam=11.0, lamps=1.0, moon=1.0,
        seed=259,
        pond=3, channel=0.35, imagery=8,           # km2, km, one pixel of 10 m in 8
        cache='.', picture='washington-night', file='lighthouses-of-washington'),
    'coast': SimpleNamespace(
        # UTM has its center line at 123 W and leans at San Diego. This one is upright.
        crs='+proj=tmerc +lon_0=-121 +lat_0=0 +k=1 +datum=NAD83 +units=m',
        page=(864, 1728),                          # 12 x 24 in, 86 km to the inch
        width=1035.0, height=2070.0, west=-566.0, south=3388.0, apron=18.0,
        cells=(range(30, 50), range(114, 130)),
        full=(0.4, (3600, 7200)), draft=(0.6, (900, 1800)),
        exaggeration=5.0, lamp_height=2.5, glow=2.2, beam=14.0, lamps=1.35, moon=0.72,
        seed=492,
        pond=14, channel=1.0, imagery=16,
        cache='coast', picture='coast-night', file='west-coast-lighthouses'),
}
NAME = sys.argv[sys.argv.index('--sheet') + 1] if '--sheet' in sys.argv else 'washington'
S = SHEETS[NAME]
