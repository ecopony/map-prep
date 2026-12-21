"""Pixel art as vector squares: the fruit sprites and a 5 x 7 arcade alphabet."""
import shapely

# One character per pixel; '.' is empty. SPRITE_COLORS gives the swatch of each character.
SPRITE_COLORS = {'R': 'Red', 'W': 'White', 'G': 'Green', 'D': 'Dark green', 'O': 'Orange',
                 'B': 'Stem', 'K': 'Dark red', 'Y': 'Dark orange'}
SPRITES = {
    'Apples': """
......BB....
.....BB.GG..
..RRRB.GG...
.RRRRRRRRRR.
RRWWRRRRRRRR
RRWRRRRRRRRR
RRRRRRRRRRRR
RRRRRRRRRRRK
RRRRRRRRRRRK
.RRRRRRRRRK.
.RRRRRRRRKK.
..RRR..KKK..""",
    'Cherries': """
..........BB
.......BBBB.
.....BB..B..
....B...B...
...B....B...
.RRBR...B...
RRRRRR.RBRR.
RWRRRKRRRRRR
RRWRRKRWRRRK
RRRRKKRRWRRK
.RKKK.RRRRKK
.......RKKK.""",
    'Melons': """
...DDDDDD...
.....DD.....
...GGGGGG...
..GWGGWGGG..
.GGGWGGGWGG.
GWGGGWGGGGWD
GGWGGGWGGGGD
GGGWGGGWGGGD
GGGGWGGGWGDD
.GWGGGWGGGD.
..GGWGGGDD..
...GDDDDD...""",
    'Oranges': """
.....BB.GG..
.....BGGGG..
...OOOOGG...
..OOOOOOOO..
.OOWWOOOOOO.
.OWWOOOOOOO.
OOWOOOOOOOOY
OOOOOOOOOOOY
OOOOOOOOOOOY
.OOOOOOOOOY.
.OOOOOOOOYY.
...OOYYYY...""",
    'Strawberries': """
.....WW.....
..GG.GG.GG..
.GGGGGGGGGG.
.RRGGRRGGRR.
RRRRRGGRRRRR
RWRRWRRRWRRK
RRRRRRWRRRRK
.RRWRRRRRWK.
.RRRRRWRRRK.
..RWRRRRKK..
...RRRWKK...
.....KK.....""",
}

# Each glyph is 5 columns; bit 0 is the top row.
GLYPHS = {
    ' ': '0000000000', ',': '0050300000', '-': '0808080808', '.': '0060600000',
    '0': '3E5149453E', '1': '00427F4000', '2': '4261514946', '3': '2141454B31',
    '4': '1814127F10', '5': '2745454539', '6': '3C4A494930', '7': '0171090503',
    '8': '3649494936', '9': '064949291E',
    'A': '7E1111117E', 'B': '7F49494936', 'C': '3E41414122', 'D': '7F4141221C',
    'E': '7F49494941', 'F': '7F09090901', 'G': '3E4149497A', 'H': '7F0808087F',
    'I': '00417F4100', 'J': '2040413F01', 'K': '7F08142241', 'L': '7F40404040',
    'M': '7F020C027F', 'N': '7F0408107F', 'O': '3E4141413E', 'P': '7F09090906',
    'Q': '3E4151215E', 'R': '7F09192946', 'S': '4649494931', 'T': '01017F0101',
    'U': '3F4040403F', 'V': '1F2040201F', 'W': '3F4038403F', 'X': '6314081463',
    'Y': '0708700807', 'Z': '6151494543',
}


def squares(cells, px):
    """Merge pixels into polygons, so no seams show between squares."""
    # The overlap joins pixels that touch only at a corner.
    return shapely.union_all([shapely.box(x - .02 * px, y - .02 * px, x + 1.02 * px, y + 1.02 * px)
                              for x, y in cells])


def sprite(name, cx, cy, px):
    """Yield (swatch, polygon) for one fruit, centered on cx, cy."""
    rows = SPRITES[name].split()
    x0, y0 = cx - len(rows[0]) * px / 2, cy - len(rows) * px / 2
    for key, color in SPRITE_COLORS.items():
        cells = [(x0 + i * px, y0 + j * px) for j, row in enumerate(rows)
                 for i, c in enumerate(row) if c == key]
        if cells:
            yield color, squares(cells, px)


def text_width(s, px):
    return (6 * len(s) - 1) * px


def text(s, x, y, px, justify='left'):
    """Polygon of a line of capitals. y is the top of the letters."""
    x -= {'left': 0, 'center': .5, 'right': 1}[justify] * text_width(s, px)
    cells = []
    for i, ch in enumerate(s):
        for j, column in enumerate(bytes.fromhex(GLYPHS[ch])):
            cells += [(x + (6 * i + j) * px, y + k * px) for k in range(7) if column >> k & 1]
    return squares(cells, px)
