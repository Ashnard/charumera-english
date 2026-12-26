"""English lettering for the shop signs in the street scenery (TOWN_DAT.CVF).

Each street has 17 entries: two tables, three layouts, nine palettes and three pictures of 1280x256 texels that share one
arrangement. Picture 0 goes with palettes 0-3, 1 with 4-6 and 2 with 7-8 (the hours of the evening). A sign is cleaned and
lettered with the board's own colours; every new texel takes the colour number that is right in all the palettes at once.
"""
import struct

import numpy as np
from PIL import Image

import brush
from gfx import Picture, clut, pixel_text

ENTRIES, STREETS, WIDE, TALL = 17, 21, 1280, 256
PALETTES = ((0, 1, 2, 3), (4, 5, 6), (7, 8))

# capitals of 3x5 pixels for boards too small for the dialogue font
TINY = {c: rows.split() for c, rows in {
    "A": ".#. #.# ### #.# #.#", "B": "##. #.# ##. #.# ##.", "C": ".## #.. #.. #.. .##", "D": "##. #.# #.# #.# ##.",
    "E": "### #.. ##. #.. ###", "F": "### #.. ##. #.. #..", "G": ".## #.. #.# #.# .##", "H": "#.# #.# ### #.# #.#",
    "I": "# # # # #", "J": "..# ..# ..# #.# .#.", "K": "#.# #.# ##. #.# #.#", "L": "#.. #.. #.. #.. ###",
    "M": "#...# ##.## #.#.# #...# #...#", "N": "#..# ##.# #.## #..# #..#", "O": "### #.# #.# #.# ###",
    "P": "### #.# ### #.. #..", "Q": "### #.# #.# ### ..#", "R": "##. #.# ##. #.# #.#", "S": ".## #.. .#. ..# ##.",
    "T": "### .#. .#. .#. .#.", "U": "#.# #.# #.# #.# ###", "V": "#.# #.# #.# #.# .#.", "W": "#...# #...# #.#.# ##.## #...#",
    "X": "#.# #.# .#. #.# #.#", "Y": "#.# #.# .#. .#. .#.", "Z": "### ..# .#. #.. ###", " ": ".. .. .. .. ..",
    "1": "# # # # #", "2": "##. ..# .#. #.. ###", "5": "### #.. ##. ..# ##.", "!": "# # # . #", "'": "# # . . .", "&": ".#. #.# .#. #.# .##"}.items()}

# street: (x, y, width, height of the lettering to clean, "d"ark or "l"ight letters, English, style, box to letter if other).
# Style: B brush, P dialogue font, T capitals of 3x5; r = turned to read downwards, / = next line.
SIGNS = {
    0: ((346, 97, 18, 51, "l", "Food Fair", "Pr"), (375, 97, 18, 51, "l", "Sale 5F", "Pr"),
        (435, 97, 18, 58, "d", "On Now!", "Pr"),
        (523, 167, 60, 20, "d", "Distant Pier", "P"), (523, 193, 66, 14, "d", "Grand Cinema", "P"),
        (598, 205, 35, 7, "l", "ROADSHOW", "T"),
        *((x, y, 8, 17, "l", "SALE", "Tr") for x, y in ((319, 224), (378, 222), (498, 224))),
        (856, 2, 80, 11, "l", "Tateyama Bowl", "P"),
        (857, 19, 8, 10, "d", "DE", "T"), (869, 19, 9, 10, "d", "NT", "T"), (881, 19, 8, 10, "d", "AL", "T"),
        (873, 33, 38, 20, "d", "Color TV/Marutomo", "P"), (914, 33, 6, 20, "d", "BUY", "Tr"),
        (929, 19, 34, 17, "l", "PICTURES/KINZANDO", "T"), (857, 58, 34, 20, "l", "Camera/Suzuki", "P"),
        (810, 65, 17, 14, "d", "YOMO/DDS", "T"), (833, 65, 15, 13, "d", "2ND/SITE", "T"),
        (717, 172, 69, 16, "l", "Gokuraku", "B", (717, 172, 65, 16)), (888, 193, 43, 11, "l", "Colombia", "P")),
    1: ((8, 42, 105, 17, "d", "Tozai Taxi Co.", "B"), (179, 64, 22, 20, "l", "Sake", "P"),
        (345, 75, 56, 12, "l", "Brazil Cakes", "P"), (427, 21, 11, 48, "l", "Brazil", "Pr"),
        (126, 172, 48, 10, "d", "Dentist", "P"), (123, 192, 68, 13, "l", "Swan Cakes", "P"),
        *((x, y, 15, 15, "d", c, "B") for c, (x, y) in zip("NARUTOST", (
            (245, 143), (266, 143), (287, 143), (243, 198), (264, 198), (285, 198), (242, 232), (263, 232)))),
        (450, 180, 47, 10, "d", "Mahjong", "P"), (463, 200, 47, 13, "l", "Guatemala", "P"),
        (655, 20, 8, 33, "d", "KOKONDO", "Tr"), (681, 165, 6, 31, "l", "CAFE", "Tr"), (737, 177, 7, 27, "l", "SOBA", "Tr"),
        (776, 10, 9, 36, "d", "YASUDA", "Tr"), (801, 41, 48, 11, "d", "Clock Shop", "P"),
        (805, 169, 67, 17, "d", "Bungakudo", "B"), (926, 175, 60, 14, "d", "Tada Electric", "P"),
        (921, 206, 84, 7, "l", "TADA ELECTRIC", "T"), (1061, 41, 36, 8, "d", "POLICE", "T"),
        (1042, 162, 100, 20, "d", "Pachinko", "B"), (1052, 221, 7, 24, "d", "OPEN", "Tr"), (1119, 217, 7, 23, "d", "OPEN", "Tr"),
        (1194, 189, 62, 9, "d", "TOZAI TAXI CO", "T")),
    3: ((137, 91, 7, 13, "l", "FIRE", "Tr"), (536, 24, 68, 13, "d", "Memory Lane", "P"), (250, 185, 64, 14, "l", "Snack Koiji", "P"),
        (387, 156, 15, 15, "d", "SU", "T"), (418, 156, 14, 15, "d", "SHI", "T"), (447, 155, 18, 16, "d", "YA/MA", "T"),
        (700, 98, 24, 14, "l", "ABACUS", "T"), (689, 87, 6, 24, "d", "SCHOOL", "Tr")),
    5: ((832, 165, 60, 17, "d", "Fishing Gear", "B"), (966, 159, 116, 18, "d", "Bonito, Kelp, Clams", "P"),
        (1119, 137, 8, 32, "d", "DINER", "Tr"), (1168, 200, 57, 14, "l", "Uokichi", "P", (1186, 200, 40, 14)),
        (994, 229, 14, 21, "d", "DRIED/SQUID", "Tr")),
    6: ((246, 169, 77, 19, "d", "Yokotori Realty", "B"), (262, 233, 7, 20, "d", "SALE", "Tr"),
        (446, 190, 50, 11, "l", "Tamura Rice", "P", (440, 190, 62, 11)), (465, 212, 18, 14, "l", "Rice", "P"),
        (614, 144, 7, 31, "d", "DINER", "Tr"), (646, 171, 88, 22, "d", "Inoue Diner", "B"),
        *((x, 204, 14, 16, "d", c, "B") for c, x in zip("FOOD", (658, 676, 693, 711))),
        (785, 175, 56, 18, "d", "Itaya Clinic", "P"), (926, 187, 82, 14, "l", "Photo Studio", "P"),
        (1196, 178, 52, 10, "d", "Post Office", "P")),
    7: ((802, 190, 92, 13, "d", "Naruto Industries", "P"),),
    9: ((206, 86, 33, 13, "l", "TEA SHOP", "T"), (144, 93, 10, 12, "d", "TEA", "Tr"),
        (722, 157, 45, 21, "l", "Souvenirs/Sasaki", "P"), (931, 171, 31, 15, "d", "Inn", "B"), (985, 171, 39, 15, "d", "Tamaya", "B")),
    10: ((852, 6, 35, 8, "l", "BISTRO", "T"), (1176, 73, 9, 38, "d", "GIRLS HS", "Tr"), (1202, 72, 8, 22, "l", "FAIR", "Tr", (1203, 73, 6, 19)),
         (1217, 64, 20, 5, "d", "MARIA", "T"), (1273, 74, 7, 25, "d", "CLINIC", "Tr"), (1249, 73, 20, 15, "d", "NEWS", "T")),
    11: ((458, 193, 72, 11, "l", "Yamada Tofu", "P"), (494, 204, 45, 13, "l", "Tofu", "B"),
         (627, 188, 48, 13, "d", "Tampopo", "P"), (934, 182, 44, 12, "d", "Noodles", "P"),
         (978, 213, 8, 30, "d", "KAWADA", "Tr"), (468, 80, 8, 27, "d", "NO FIRE", "Tr")),
    13: ((82, 55, 80, 14, "d", "Nishikawa Metal", "P"), (40, 146, 24, 13, "l", "ABACUS", "T"),
         (24, 146, 7, 25, "d", "SCHOOL", "Tr"), (1174, 15, 19, 12, "l", "FIRE", "T")),
    14: ((1228, 43, 7, 13, "l", "FIRE", "Tr"), (381, 101, 77, 10, "d", "Naruto Univ. Dorm", "P"), (24, 74, 23, 11, "l", "ABACUS", "T"),
         (48, 74, 7, 24, "d", "SCHOOL", "Tr"), (380, 121, 7, 25, "d", "YAMATO", "Tr"),
         (665, 114, 64, 15, "d", "Tanaka Lumber", "P"), (774, 189, 51, 12, "d", "Stationery", "P"),
         (833, 200, 7, 27, "d", "KAWASE", "Tr"), (907, 139, 7, 52, "d", "BROILED EEL", "Tr"),
         (922, 184, 44, 20, "d", "Eel", "B"), (971, 211, 48, 14, "l", "Broiled Eel", "P"),
         (1084, 104, 11, 24, "l", "Bath", "Pr"), (1149, 179, 34, 11, "d", "Asahi", "P")),
    15: ((348, 15, 54, 12, "d", "Manpuku", "P"), (155, 95, 32, 13, "d", "ANTIQUES", "T"), (191, 95, 39, 13, "d", "Jidaido", "P"),
         (485, 180, 66, 14, "d", "Kikuno Drugs", "B"), (472, 231, 10, 20, "l", "DRUGS", "Tr"),
         (1184, 195, 18, 46, "d", "Manpuku", "Pr")),
    16: ((4, 133, 8, 38, "l", "NOODLES", "Tr"), (43, 162, 18, 15, "d", "Bai", "P"), (71, 162, 17, 15, "d", "ka", "P"),
         (97, 162, 17, 15, "d", "tei", "P"), (51, 200, 62, 14, "d", "Chinese Soba", "P"),
         (197, 211, 28, 9, "l", "SALON", "T"), (204, 220, 16, 8, "l", "RURI", "T"),
         (958, 26, 100, 14, "d", "Friendly Zoo", "P")),
    17: ((279, 59, 17, 18, "d", "Tea", "P"), (294, 105, 8, 25, "d", "TEA", "Tr"),
         (343, 63, 29, 19, "d", "WATCHES/JEWELRY", "T"), (373, 64, 52, 18, "l", "Kibido", "B"),
         (349, 108, 9, 32, "l", "KIBIDO", "Tr"), (467, 66, 54, 13, "d", "Yamada Fish", "P"),
         (571, 52, 67, 16, "d", "Kobayashi Meats", "B"), (556, 97, 8, 22, "d", "BEEF", "Tr"), (564, 101, 7, 22, "d", "PORK", "Tr"),
         (309, 146, 56, 15, "d", "Grocery", "B"), (416, 146, 54, 14, "d", "Kingindo", "B"),
         (518, 185, 82, 15, "l", "Yamataka Hats", "B"), (736, 50, 48, 14, "d", "Sweets", "B"),
         (737, 94, 41, 14, "l", "Shiruko", "P"), (841, 82, 88, 17, "l", "Tailor Tsutaya", "P"),
         (838, 118, 11, 30, "d", "TSUTAYA", "Tr"), (954, 66, 80, 15, "d", "Pachinko", "B"), (983, 123, 9, 14, "l", "WIN", "Tr"),
         (1104, 188, 52, 9, "l", "FRESH BREAD", "T"), (1155, 192, 40, 12, "l", "Flower", "P"),
         (1131, 212, 44, 27, "l", "Fresh/Bread", "P")),
    18: ((42, 77, 46, 12, "l", "Ramen", "P"), (1168, 196, 48, 13, "l", "Ramen", "P"), (1096, 190, 30, 10, "d", "TOBACCO", "T"),
         (943, 8, 9, 27, "d", "NO FIRE", "Tr")),
    19: ((54, 3, 54, 14, "l", "Cafe Bonanza", "P"), (52, 139, 62, 12, "l", "Cafe Tomoshibi", "P"),
         (264, 1, 17, 13, "d", "YOMO/DDS", "T"), (281, 1, 15, 13, "d", "2ND/SITE", "T"),
         (299, 2, 33, 17, "l", "PICTURES/KINZANDO", "T"), (497, 1, 78, 10, "l", "Tateyama Bowl", "P"),
         (603, 45, 25, 11, "d", "OKADA", "T"), (353, 152, 56, 18, "d", "Soba", "B"), (360, 200, 42, 13, "l", "Koishiya", "P"),
         (341, 205, 10, 32, "l", "SOBA", "Tr"), (481, 152, 62, 24, "l", "Sake & Miso/Kubota", "P"),
         (461, 193, 49, 10, "l", "Kubota Sake", "P", (459, 193, 62, 10)), (503, 208, 23, 20, "l", "Sake", "P"),
         (616, 205, 24, 9, "l", "GRILL", "T"), (613, 214, 30, 8, "l", "BURATTEI", "T"), (671, 25, 24, 10, "l", "ABACUS", "T"),
         (1136, 2, 30, 7, "d", "NARUTO", "T"), (1131, 58, 38, 7, "d", "TIDY TOWN", "T"),
         (993, 99, 46, 12, "d", "Donburako", "P"), (1088, 127, 25, 9, "l", "SNACK", "T"), (1091, 214, 34, 10, "l", "Sudaratei", "P", (1091, 214, 42, 10)),
         (1219, 84, 25, 10, "l", "Kuchibue", "P", (1219, 83, 42, 12)), (1193, 227, 30, 8, "d", "AT WORK", "T")),
    20: ((42, 77, 46, 12, "l", "Ramen", "P"), (53, 212, 47, 13, "l", "Ramen", "P"), (1096, 190, 30, 10, "d", "TOBACCO", "T"),
         (943, 8, 9, 27, "d", "NO FIRE", "Tr")),
}

# Pictures 1 and 2 have some boards a little further on: (street, x, y): (dx, dy)
MOVED = {
    (1, 450, 180): (0, -8), (1, 463, 200): (0, -8), (1, 737, 177): (-1, 0), (1, 776, 10): (0, 1), (1, 1061, 41): (0, 4),
    (3, 137, 91): (-4, -1), (3, 536, 24): (5, 0), (3, 250, 185): (5, 0), (3, 700, 98): (1, 0), (6, 246, 169): (0, 5), (7, 802, 190): (38, 0), (10, 852, 6): (0, 2),
    (11, 934, 182): (0, -1), (11, 978, 213): (0, -1), (13, 24, 146): (0, -1), (14, 774, 189): (2, 0), (14, 833, 200): (2, 0),
    (15, 485, 180): (0, 3), (19, 52, 139): (1, 0), (19, 299, 2): (1, -1), (19, 497, 1): (1, 0), (19, 671, 25): (1, 0),
    (19, 1219, 84): (0, 2)}
# Signs taken in when the shop closes: (street, x, y): first picture without it
CLOSED = {
    (1, 179, 64): 2, (5, 994, 229): 2, (6, 262, 233): 1, (6, 465, 212): 2, (6, 658, 204): 2, (6, 676, 204): 2,
    (6, 693, 204): 2, (6, 711, 204): 2, (9, 206, 86): 2, (9, 144, 93): 2, (15, 472, 231): 1, (16, 51, 200): 2,
    (16, 197, 211): 2, (16, 204, 220): 2, (17, 294, 105): 2, (17, 737, 94): 2, (17, 838, 118): 2, (17, 983, 123): 2,
    (17, 1131, 212): 2, (18, 1096, 190): 2, (19, 503, 208): 2, (20, 1096, 190): 2}

# the same for shop pictures (entries of EV_BG.CVF), added to the ones in gfx.SHOPS
MENU = ("COD ROE", "JAPANESE", "OIL&CHILI", "NAPOLITAN", "MEATSAUCE", "CARBONARA", "EBI PILAF", "CURRY RICE", "KATSU")
SHOPS = {
    61: ((59, 41, 19, 10, "l", " ", "T"),),  # strokes left of the old name
    63: ((118, 150, 24, 35, "d", "ONE IN/EVERY/HOME!", "Tr"), (124, 193, 12, 33, "d", "BIG SALE", "Tr")),
    64: tuple((275, y, 37, 9, "d", dish, "T") for y, dish in zip((9, 21, 33, 46, 59, 73, 86, 98, 111), MENU)),
    66: ((233, 47, 7, 32, "d", "DINER", "Tr"), (103, 141, 14, 21, "d", "DRIED/SQUID", "Tr")),
    68: ((111, 47, 9, 34, "d", "DINER", "Tr"),
         *((x, 110, 14, 14, "d", c, "B") for c, x in zip("FOOD", (157, 175, 192, 209)))),
    71: ((169, 104, 44, 12, "l", "Tofu", "B"),),
    72: ((1, 104, 27, 12, "l", "fu", "B"), (152, 112, 8, 25, "d", "KAWADA", "Tr")),
    85: ((145, 102, 34, 8, "l", "BISTRO", "T"),),
}


def tiny_text(text):
    rows = ["".join(TINY[c][j] + "." for c in text)[:-1] for j in range(5)]
    im = Image.new("L", (len(rows[0]), 5))
    im.putdata([255 if v == "#" else 0 for r in rows for v in r])
    return im


def lettering(text, style, size, glyphs):
    """Mask of the given size with the text in its middle."""
    w, h = size[::-1] if "r" in style else size
    lines, masks = text.split("/"), []
    for line in lines:
        if style[0] == "B":
            tall = min(h - 1, round((w - 2) / brush.width(line) * 116))
            m = brush.draw(line, (w, tall), bold=1.05, dry=False)
        elif style[0] == "T":
            m = tiny_text(line)
        else:
            m = next((m for m in (pixel_text(line, glyphs, gap=g) for g in (2, 1, 0)) if m.getbbox()[2] - m.getbbox()[0] <= w), m0(line, glyphs))
        masks.append(m.crop(m.getbbox()))
    out, gap = Image.new("L", (w, h)), 1 if style[0] != "T" else 2
    total = sum(m.height for m in masks) + gap * (len(masks) - 1)
    if total > h or max(m.width for m in masks) > w:
        raise ValueError(f"sign {text!r}: lettering {max(m.width for m in masks)}x{total} does not fit {w}x{h}")
    y = (h - total) // 2
    for m in masks:
        out.paste(m, ((w - m.width) // 2, y))
        y += m.height + gap
    return out.transpose(Image.Transpose.ROTATE_270) if "r" in style else out


def m0(line, glyphs):
    return pixel_text(line, glyphs, gap=0)


def rows_used(pictures, cells):
    """Palette row of every texel, -1 where no 8-bit piece shows it."""
    rows = np.full((TALL, WIDE), -1, np.int16)
    for at in range(0, len(cells) - 7, 8):
        _, _, n, look = struct.unpack_from("<hhHH", cells, at)
        if 0 < n < len(pictures) // 8 and look >> 8 & 3 == 1:
            x, y, w, h = struct.unpack_from("<HHBB", pictures, n * 8)
            if x >= 384 and w:
                rows[y:y + h, (x - 384) * 2:(x - 384) * 2 + w] = look & 31
    return rows


def letter(px, rows, colours, sign, glyphs):
    """Clean and letter one sign in px. colours[row, number] = its colour in each palette, one after another."""
    x, y, w, h, kind, text, style, *spot = sign
    area = np.s_[y:y + h, x:x + w]
    r, v = rows[area], px[area]
    look = colours[np.maximum(r, 0), v].astype(float)  # h, w, 3 for each palette
    solid = (r >= 0) & (look.max(-1) > 0)
    if not solid.any():
        return
    grey = look[..., :3].mean(-1)
    ground = np.zeros((h, w))
    for j in range(h):
        for i in range(w):
            box = np.s_[max(0, j - 9):j + 10, max(0, i - 9):i + 10]
            near = grey[box][solid[box]]
            ground[j, i] = np.percentile(near, 75 if kind == "d" else 25) if near.size else 0
    depth = (ground - grey) * (1 if kind == "d" else -1)
    bad = solid & (depth > np.maximum(6, ground * 0.10))
    if not bad.any():
        raise ValueError(f"no lettering found under {text!r}")
    strong = bad & (depth >= np.percentile(depth[bad], 75))
    ink = look[strong].mean(0)
    wide = bad.copy()  # the letters' soft edges go too
    wide[1:] |= bad[:-1]; wide[:-1] |= bad[1:]; wide[:, 1:] |= bad[:, :-1]; wide[:, :-1] |= bad[:, 1:]
    bad = wide & solid
    good = solid & ~bad
    plain = look[good].mean(0) if good.any() else ink
    out = look.copy()
    for j, i in zip(*np.nonzero(bad)):
        total, mix = 0, 0
        for dj, di in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            for n in range(1, 24):
                b, a = j + dj * n, i + di * n
                if not (0 <= b < h and 0 <= a < w):
                    break
                if good[b, a]:
                    total, mix = total + 1 / n, mix + look[b, a] / n
                    break
        out[j, i] = mix / total if total else plain
    allowed = {row: np.unique(v[(r == row) & solid]) for row in np.unique(r[solid])}

    def put(at, target):
        row = rows[at]
        choice = allowed.get(row)
        if choice is None:
            return
        px[at] = choice[((colours[row, choice] - target) ** 2).sum(-1).argmin()]

    for j, i in zip(*np.nonzero(bad)):
        put((y + j, x + i), out[j, i])
    sx, sy, sw, sh = spot[0] if spot else (x, y, w, h)
    mask = np.asarray(lettering(text, style, (sw, sh), glyphs)) / 255
    for j, i in zip(*np.nonzero(mask > 0.08)):
        at = sy + j, sx + i
        if rows[at] < 0 or not colours[rows[at], px[at]].any():
            continue
        inside = 0 <= at[0] - y < h and 0 <= at[1] - x < w
        under = out[at[0] - y, at[1] - x] if inside else colours[rows[at], px[at]]
        put(at, under * (1 - mask[j, i]) + ink * mask[j, i])


def at_hour(street, k):
    """The signs of a street in its picture k."""
    for x, y, *rest in SIGNS[street]:
        key = street, x, y
        if k < CLOSED.get(key, 3):
            dx, dy = MOVED.get(key, (0, 0)) if k else (0, 0)
            yield (x + dx, y + dy, *rest[:5], *((a + dx, b + dy, w, h) for a, b, w, h in rest[5:]))


def build(cvf, glyphs):
    """{entry of TOWN_DAT.CVF: bytes}"""
    out = {}
    for street in SIGNS:
        first = street * ENTRIES
        rows = rows_used(cvf[first], cvf[first + 1]) - 1  # the palettes go to VRAM row 481, row 1 of the cells
        for k, numbers in enumerate(PALETTES):
            tables = []
            for n in numbers:
                p = Picture(cvf[first + 5 + n])
                words = np.array(p.px).reshape(p.h, p.w)
                tables.append(np.stack([(words >> s & 31) << 3 for s in (0, 5, 10)], -1))
            colours = np.concatenate(tables, -1).astype(np.int32)
            pic = Picture(cvf[first + 14 + k])
            px = np.array(pic.px, np.uint8).reshape(TALL, WIDE)
            shown = np.where(rows < len(colours), rows, -1)  # some boards are only there later in the evening
            for sign in at_hour(street, k):
                letter(px, shown, colours, sign, glyphs)
            pic.px = px.ravel().tolist()
            out[first + 14 + k] = pic.bytes()
    return out


# the girls' school street as seen behind the stall's curtain, at three hours: 220x56 pictures without a palette
CURTAIN = 30, 31, 32
SCHOOL = ((65, 2, 8, 22, "l", "FAIR", "Tr", (66, 3, 6, 19)), (86, 0, 8, 20, "l", "FAIR", "Tr", (87, 0, 6, 19)),
          (113, 0, 8, 29, "d", "GIRLS", "Tr"))


def shops(cvf, done, glyphs):
    """Letter more signs in the shop pictures. done = {entry: bytes} from gfx.build_scenes, changed in place."""
    for n, signs in SHOPS.items():
        pic, colours = Picture(done.get(n, cvf[n])), np.zeros((1, 256, 3), np.int32)
        for i, colour in clut(cvf[n]).items():
            colours[0, i] = colour
        px = np.array(pic.px, np.uint8).reshape(pic.h, pic.w)
        rows = np.zeros(px.shape, np.int16)
        for sign in signs:
            letter(px, rows, colours, sign, glyphs)
        pic.px = px.ravel().tolist()
        done[n] = pic.bytes()
    for n in CURTAIN:
        pic = Picture(cvf[n])
        used, px = np.unique(np.array(pic.px).reshape(pic.h, pic.w), return_inverse=True)
        px = px.reshape(pic.h, pic.w)
        colours = np.stack([(used >> s & 31) << 3 for s in (0, 5, 10)], -1)[None].astype(np.int32)
        for sign in SCHOOL:
            letter(px, np.zeros(px.shape, np.int16), colours, sign, glyphs)
        pic.px = used[px].ravel().tolist()
        done[n] = pic.bytes()
