"""Text that the game keeps as pictures, redrawn in English at build time.

Everything is lettered from fonts/dialogue12.txt and tools/brush.py; the pictures themselves come from the player's disc.
Positions are pixels inside a KITCHEN.CVF picture. New pixels only use colours the same picture area already had, so
fades and palette swaps keep working.
"""
import struct
from collections import Counter

from PIL import Image, ImageChops, ImageFilter

import brush
import entry
import font

COMMON, KITCHEN, SAVES, INTRO, TITLE, SUMMIT, RANKS, TOWNMAP, ENDCARD, FOODS = 2, 5, 13, 14, 19, 21, 22, 26, 165, 7
DONBURICOUNT = 18  # program of RMN_OBJE.RPS
WHITE, BLACK = (248, 248, 248), (8, 8, 8)

# town map plates (120x24, two columns) in the order of the picture, and the street signs of each area's file
PLATES = ("Naruto Station East", "Naruto Station West", "Akatsuki Village", "Under the Tracks", "Do-Re-Mi Estates",
          "Fish Market", "Back Streets", "Factory District", "Lookout Hill", "Naruto Hot Springs", "Girls' School Street",
          "Menma Town", "Riverside", "Brick Warehouses", "School Street", "Manpuku Temple", "Friendly Zoo",
          "Station Shopping Street", "Yonaki Town", "City Hall Street")
(EAST, WEST, AKATSUKI, TRACKS, DOREMI, FISH, BACK, FACTORY, HILL, SPRINGS, GIRLS, MENMA, RIVER, BRICK, SCHOOL, TEMPLE,
 ZOO, SHOPS, YONAKI, CITY) = PLATES
SIGNS = {
    33: (EAST, TRACKS, SCHOOL, YONAKI, CITY, "Raimeiken", "Gokuraku Hanten"),
    35: (WEST, BACK, TEMPLE, SHOPS, CITY, "Tada Electronics", "Cafe Guatemala"),
    37: (AKATSUKI, TEMPLE, "Farmhouse"),
    39: (TRACKS, EAST, SHOPS, CITY),
    41: (DOREMI, FACTORY, GIRLS),
    43: (FISH, MENMA, "Dried Goods"),
    45: (BACK, WEST, HILL, RIVER, YONAKI, "Yokotori Realty", "Inoue Diner"),
    47: (FACTORY, DOREMI, BRICK),
    49: (HILL, BACK, SPRINGS),
    51: (SPRINGS, HILL, TEMPLE, "Hillside Pottery", "Tamaya Inn"),
    53: (GIRLS, DOREMI, ZOO),
    55: (MENMA, FISH, SCHOOL, SHOPS, "Yamada Tofu", "Kawada Noodles"),
    57: (RIVER, BACK, ZOO, "Mystery Shack"),
    59: (BRICK, FACTORY, ZOO, YONAKI),
    61: (SCHOOL, EAST, MENMA, YONAKI, "Eel Restaurant"),
    63: (TEMPLE, WEST, AKATSUKI, SPRINGS, "Jidaido"),
    65: (ZOO, GIRLS, RIVER, BRICK, "Baikatei"),
    67: (SHOPS, WEST, TRACKS, MENMA, "Grocery", "Kobayashi Meats", "Yamada Fish", "Kingindo"),
    69: (YONAKI, EAST, BACK, BRICK, SCHOOL, CITY, "Tobacco Shop", "Home"),
    71: (CITY, EAST, WEST, TRACKS, YONAKI, "Koishiya", "Burattei Grill"),
}
# rank words on the kitchen's sign: picture number: (word, place in the kitchen picture)
PREFIXES = {342: ("Novice", (400, 220)), 343: ("Rumored", (384, 172)), 344: ("Popular", (360, 220)),
            345: ("Famous", (360, 232)), 346: ("Japan's Best", (360, 196)), 347: ("Legendary", (384, 160))}
NOUNS = {348: ("Cook", (334, 151)), 349: ("Chef", (400, 232)), 350: ("Expert", (384, 184)), 351: ("Master", (144, 144)),
         352: ("Ironman", (360, 208)), 353: ("Sage", (404, 208))}
RAMEN = {466: ("Ramen", (334, 139))}


class Picture:
    """A TIM file whose pixels can be edited."""

    def __init__(self, data):
        self.data, self.mode = bytearray(data), data[4] & 3
        p = 8 + (struct.unpack_from("<I", data, 8)[0] if data[4] & 8 else 0)
        _, self.x, self.y, w, self.h = struct.unpack_from("<I4H", data, p)
        self.at, self.w = p + 12, w * (4, 2, 1)[self.mode]
        raw = data[self.at:self.at + w * self.h * 2]
        if self.mode == 0:
            self.px = [v for b in raw for v in (b & 15, b >> 4)]
        elif self.mode == 1:
            self.px = list(raw)
        else:
            self.px = list(struct.unpack(f"<{w * self.h}H", raw))

    def get(self, x, y):
        return self.px[y * self.w + x]

    def set(self, x, y, v):
        self.px[y * self.w + x] = v

    def area(self, box):
        x, y, w, h = box
        if x < 0 or y < 0 or x + w > self.w or y + h > self.h:
            raise ValueError(f"{box} is outside a {self.w}x{self.h} picture")
        return [self.get(i, j) for j in range(y, y + h) for i in range(x, x + w)]

    def fill(self, box, value):
        x, y, w, h = box
        for j in range(y, y + h):
            self.px[j * self.w + x:j * self.w + x + w] = [value] * w

    def bytes(self):
        if self.mode == 0:
            raw = bytes(a | b << 4 for a, b in zip(self.px[::2], self.px[1::2]))
        elif self.mode == 1:
            raw = bytes(self.px)
        else:
            raw = struct.pack(f"<{len(self.px)}H", *self.px)
        self.data[self.at:self.at + len(raw)] = raw
        return bytes(self.data)


def rgb(v):
    return (v & 31) << 3, (v >> 5 & 31) << 3, (v >> 10 & 31) << 3


def palette(tim, row, colours):
    """Colours of one row of a palette file."""
    p = Picture(tim)
    line = p.px[row * p.w:row * p.w + colours]
    return {i: rgb(v) for i, v in enumerate(line) if v}


GREYS = {i: (i * 17,) * 3 for i in range(1, 16)}


def nearest(colour, pal, allowed):
    return min(allowed, key=lambda i: sum((a - b) ** 2 for a, b in zip(pal[i], colour)))


def pixel_text(text, glyphs, gap=font.GAP, solid=False):
    """Small lettering as a mask, cropped to its ink; rows 0-10 of the dialogue font."""
    w = sum(glyphs[c][1] - font.GAP + gap if c != " " else font.SPACE for c in text) + 1
    im = Image.new("L", (w, font.HEIGHT))
    x = 0
    for c in text:
        rows, adv = glyphs[c]
        for j, row in enumerate(rows[:font.HEIGHT]):
            for i, v in enumerate(row):
                if v == font.INK or v and not solid:
                    if x + i < w:
                        im.putpixel((x + i, j), max(im.getpixel((x + i, j)), 255 if v == font.INK else 85))
        x += adv - font.GAP + gap if c != " " else font.SPACE
    box = im.getbbox()
    return im.crop((box[0], 0, box[2], font.HEIGHT))


def grow(mask, radius=1):
    """Outline: the mask spread by a pixel in every direction."""
    return mask.filter(ImageFilter.MaxFilter(2 * radius + 1))


def placed(mask, size, at):
    im = Image.new("L", size)
    im.paste(mask, at)
    return im


def centred(mask, size, dy=0):
    if mask.width > size[0] or mask.height > size[1] + 3:
        raise ValueError(f"lettering {mask.size} does not fit {size}")
    return placed(mask, size, ((size[0] - mask.width) // 2, (size[1] - mask.height) // 2 + dy))


def paint(pic, box, layers, pal=None, allowed=None):
    """Lay (mask, colour) layers over a box of the picture."""
    x0, y0, w, h = box
    allowed = [i for i in (allowed or set(pic.area(box))) if pal is None or i in pal]
    seen = {}
    for j in range(h):
        for i in range(w):
            cover = [m.getpixel((i, j)) for m, _ in layers]
            if not any(cover):
                continue
            v = pic.get(x0 + i, y0 + j)
            under = (rgb(v) if pic.mode == 2 else pal.get(v)) if v else None
            for c, (_, colour) in zip(cover, layers):
                if under is None:  # clear so far: a pixel is either there or not
                    under = colour if c >= 96 else None
                elif c:
                    under = tuple((a * (255 - c) + b * c) // 255 for a, b in zip(under, colour))
            if under is None:
                continue
            if pic.mode == 2:
                new = under[0] >> 3 | under[1] >> 3 << 5 | under[2] >> 3 << 10 or 0x8000
            else:
                new = seen.get(under)
                if new is None:
                    new = seen[under] = nearest(under, pal, allowed)
            pic.set(x0 + i, y0 + j, new)


def common(values):
    return Counter(values).most_common(1)[0][0]


def mend(pic, box, bad, pal):
    """Replace the pixels bad(x, y) of a box by a blend of the nearest good ones left, right, above and below."""
    x0, y0, w, h = box
    holes = {(x, y) for y in range(y0, y0 + h) for x in range(x0, x0 + w) if bad(x, y)}
    allowed = [i for i in set(pic.area(box)) if i in pal]
    out = {}
    for x, y in holes:
        total, parts = 0, [0, 0, 0]
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            for n in range(1, 40):
                q = x + dx * n, y + dy * n
                if not (0 <= q[0] < pic.w and 0 <= q[1] < pic.h):
                    break
                if q not in holes:
                    c = pal.get(pic.get(*q))
                    if c and x0 - 2 <= q[0] < x0 + w + 2 and y0 - 2 <= q[1] < y0 + h + 2:
                        total += 1 / n
                        parts = [a + b / n for a, b in zip(parts, c)]
                    break
        if total:
            out[x, y] = nearest(tuple(p / total for p in parts), pal, allowed)
    for (x, y), v in out.items():
        pic.set(x, y, v)


def label(pic, box, text, glyphs, pal, colour, dy=0, gap=font.GAP, tight=False):
    """One-line label on a plain background. tight = centre the ink itself, not the line it stands on."""
    used = set(pic.area(box))
    pic.fill(box, common(pic.area(box)))
    mask = pixel_text(text, glyphs, gap)
    if tight:
        mask = mask.crop(mask.getbbox())
    paint(pic, box, [(centred(mask, box[2:], dy), colour)], pal, used)


def outlined(mask):
    return [(grow(mask), BLACK), (mask, WHITE)]


# ---- the kitchen, its menus and the naming screens

def squares(pic, pal, glyphs, words):
    """Empty places of the recipe: 32x32 squares with a word or a number."""
    for (x, y), word in words.items():
        box = (x + 1, y + 2, 30, 28)
        level = sorted(sum(pal[v]) for v in pic.area(box) if v in pal)
        light = level[len(level) * 3 // 4]
        used = set(pic.area(box))
        dim = {(i, j) for j in range(y + 1, y + 31) for i in range(x + 1, x + 31)
               if sum(pal.get(pic.get(i, j), WHITE)) < light - 42}
        near = {(i + a, j + b) for i, j in dim for a in (-1, 0, 1) for b in (-1, 0, 1)}
        mend(pic, box, lambda i, j: (i, j) in near, pal)
        if word.isdigit():
            mask = pixel_text(word, glyphs, solid=True)
            mask = centred(mask.resize((mask.width * 2, 22), Image.BICUBIC), (30, 28), 1)
        else:
            mask = centred(pixel_text(word, glyphs, gap=1 if len(word) > 5 else 2), (30, 28))
        paint(pic, box, [(mask, (176, 96, 48))], pal, used)


def kitchen(pic, pals, glyphs):
    """pals(row) = colours of palette row 488 + row."""
    text, wood, dark, grey = pals[1], pals[2], pals[3], pals["grey"]
    ink = (24, 16, 16)

    squares(pic, text, glyphs, {(80, 48): "Tare", (112, 48): "Secret", (144, 48): "Bowl", (176, 48): "Noodle", **dict(
        zip(((208, 16), (240, 16), (272, 16), (128, 80), (160, 80), (192, 80)), "123456"))})

    for (x, y, w, h), word in (((226, 84, 14, 34), "Stock"), ((226, 124, 14, 34), "Topping")):
        used = set(pic.area((x, y, w, h)))
        mask = pixel_text(word, glyphs, gap=1).transpose(Image.ROTATE_270)
        pic.fill((x, y + 3, w, h - 4), common(pic.area((x, y + 3, w, h - 4))))
        paint(pic, (x, y, w, h), [(centred(mask, (w, h), 1), ink)], text, used)

    for y, word in enumerate(("Letters", "Katakana", "Hiragana", "Words")):
        label(pic, (320, 10 * y, 52, 10), word, glyphs, text, ink)
    for (x, y, w), word in (((272, 112, 52), "Save"), ((272, 121, 52), "Load"), ((272, 139, 62), "Done"),
                            ((272, 148, 62), "Start Over"), ((272, 166, 72), "Reorder"), ((272, 175, 84), "Rename"),
                            ((272, 184, 84), "Delete")):
        label(pic, (x, y, w, 9), word, glyphs, text, ink)
    for y, word in ((224, "(S)"), (234, "(M)"), (244, "(L)")):
        label(pic, (200, y, 22, 10), word, glyphs, pals[0], WHITE, tight=True)
    red = (200, 24, 40)
    label(pic, (226, 230, 19, 8), "Del", glyphs, text, red, tight=True)
    label(pic, (250, 242, 19, 8), "Ins", glyphs, text, red, tight=True)
    label(pic, (306, 70, 19, 8), "OK", glyphs, text, WHITE, tight=True)

    # titles on the curtain and the words of the shop's rank: white on clear
    used = [i for i in set(pic.area((96, 112, 86, 48))) if i]
    pic.fill((96, 112, 86, 48), 0)
    for y, word, w in ((112, "Command", 86), (128, "Ramen", 86), (144, "Menu", 48)):
        size = min(w - 2, round(brush.width(word) * 0.17) + 4)
        paint(pic, (96, y, w, 16), [(centred(brush.draw(word, (size, 16), bold=1.05, dry=False), (w, 16)), WHITE)],
              grey, used)
    for x, y, w, h in ((384, 160, 60, 12), (384, 172, 48, 12), (384, 184, 52, 12), (360, 196, 76, 48), (334, 139, 46, 12),
                       (334, 151, 26, 12)):
        pic.fill((x, y, w, h), 0)
    for word, (x, y) in (*PREFIXES.values(), *NOUNS.values(), *RAMEN.values()):
        mask = pixel_text(word, glyphs)
        paint(pic, (x, y, mask.width, 11), [(mask, WHITE)], grey, used)
    pic.fill((196, 148, 24, 12), 0)
    paint(pic, (196, 148, 4, 11), [(centred(pixel_text(",", glyphs), (4, 11)), WHITE)], grey, used)
    mask = pixel_text("bowls", glyphs).crop((0, 0, 30, 10))
    paint(pic, (60, 109, mask.width, 10), [(mask, WHITE)], grey, used)

    # pictures of the three commands and the night's rest
    for x, row, word, w in ((984, 4, "Rest", 32), (1058, 5, "Stall", 34), (1132, 6, "Shop", 34), (1206, 7, "Japan's Best", 66)):
        pal, box = pals[row], (x + 3, 195, 68, 18)
        bright = {(i, j) for j in range(195, 213) for i in range(x + 3, x + 71) if min(pal.get(pic.get(i, j), BLACK)) > 200}
        black = {(i, j) for j in range(195, 213) for i in range(x + 3, x + 71) if max(pal.get(pic.get(i, j), WHITE)) < 40}
        around = [(a, b) for a in (-2, -1, 0, 1, 2) for b in (-2, -1, 0, 1, 2)]
        if row == 5:  # snow and lit windows stay
            bright = {(i, j) for i, j in bright if i < x + 34}
            near = bright | {(i, j) for i, j in black if any((i + a, j + b) in bright for a, b in around)}
        else:
            near = {(i + a, j + b) for i, j in bright for a, b in around}
        used = set(pic.area((x + 3, 195, 68, 40)))
        mend(pic, box, lambda i, j: (i, j) in near, pal)
        paint(pic, box, outlined(placed(brush.draw(word, (w, 16), bold=1.1, dry=False), (68, 18), (2, 1))), pal, used)


def common_pieces(pic, glyphs):
    """Loading logo, a spare menu, bowls eaten."""
    for y, word in ((16, "Reorder"), (25, "Rename"), (34, "Delete")):
        label(pic, (57, y, 70, 9), word, glyphs, GREYS, (17, 17, 17))
    logo(pic, (0, 64, 64, 36), GREYS, outline=(51, 51, 51), fill=(238, 238, 238), clear=True)
    for x, strong in ((80, 0.95), (128, 1.35)):
        mask = brush.draw("bowls", (44, 22), bold=strong, dry=False)
        mask = placed(mask, (48, 24), (2, 1))
        paint(pic, (x, 208, 48, 24), [(grow(mask), (17, 17, 17)), (mask, WHITE)], GREYS, range(1, 16))


# ---- the logo

def logo_mask(size, over=1):
    """"Charumera" climbing to the right, in the manner of the Japanese logo."""
    w, h = size
    total = brush.width("Charumera", 9)

    def place(x, y):
        t = (x + 4) / (total + 10)
        tall = 0.60 - 0.36 * min(t / 0.45, 1) * (1 - t * 0.35) + 0.16 * max(0, t - 0.55)
        base = 0.985 - 0.62 * t ** 0.85
        px = (t + 0.10 * (1 - y / 100) * tall) * 0.93 + 0.01
        return px * w, (base - (1 - y / 100) * tall) * h, tall * h / 100
    return brush.draw("Charumera", size, place, bold=1.12, spacing=9, dry=False)


def logo(pic, box, pal, outline=None, fill=WHITE, clear=False, background=None):
    x, y, w, h = box
    used = [i for i in set(pic.area(box)) if i or not clear]
    if clear:
        pic.fill(box, 0)
    elif background is not None:
        pic.fill(box, background)
    mask = logo_mask((w, h))
    paint(pic, box, ([(grow(mask), outline)] if outline else []) + [(mask, fill)], pal, used)


def title(pic, glyphs):
    white = pic.get(150, 100)
    red = Counter(v for v in pic.area((38, 18, 244, 128)) if v != white).most_common(1)[0][0]
    for y in range(18, 146):  # the logo's box, without the musical notes and the roof beside it
        for x in range(36, 284):
            if y < 92 or x < 158:
                pic.set(x, y, white)
    mask = logo_mask((250, 126))
    paint(pic, (34, 16, 250, 126), [(mask, rgb(red))])
    pic.fill((78, 160, 66, 34), white)
    for y, word in ((163, "New Game"), (179, "Continue")):
        paint(pic, (80, y, 62, 11), [(placed(pixel_text(word, glyphs), (62, 11), (0, 0)), BLACK)])
    pic.fill((58, 208, 65, 16), white)
    paint(pic, (58, 210, 65, 11), [(centred(pixel_text("Myojo Foods", glyphs, gap=1), (65, 11)), BLACK)])


def intro(pic, pal, glow=5):
    """The logo over the night street."""
    def is_red(i):
        c = pal.get(i, BLACK)
        return c[0] > 200 and max(c[1:]) < 40

    w, area = 320, (24, 10, 284, 126)
    mask = Image.new("L", (w, pic.h))
    for y in range(area[1], area[1] + area[3]):
        for x in range(area[0], area[0] + area[2]):
            if is_red(pic.get(x, y)) and not (y < 54 and 56 <= x < 108):  # lit windows are red too
                mask.putpixel((x, y), 255)
    mask = grow(mask, 14)
    paper = common(pic.area((0, 100, 20, 40)))
    night = nearest(BLACK, pal, set(pic.area((0, 60, w, 14))) & set(pal))
    for y in range(pic.h):
        for x in range(w):
            if mask.getpixel((x, y)):
                pic.set(x, y, night if y < 76 else pic.get(2, y) if y < 84 else paper)
    letters = placed(logo_mask((260, 122)), (w, pic.h), (30, 12))
    halo = grow(letters, glow).filter(ImageFilter.GaussianBlur(1.5))
    keep = [i for i in set(pic.px) if i in pal]
    paint(pic, (0, 0, w, pic.h), [(halo, WHITE), (letters, (248, 0, 0))], pal, keep)


# ---- the "Japan's best" sequence and the end card

def summit(pic, pal, glyphs):
    """Four frames of a waving banner; comma and "bowls" for the counter."""
    x0 = 640
    text = pixel_text("Congrats!!", glyphs, solid=True)
    for top in (93, 116, 138, 164):
        box = (x0, top - 1, 72, 23)
        cells = {(x, y): pal.get(pic.get(x, y)) for y in range(top - 1, top + 22) for x in range(x0, x0 + 72)}
        middle, shade, cloth = {}, {}, {}
        for x in range(x0, x0 + 72):
            ys = [y for y in range(top - 1, top + 22) if cells[x, y] and cells[x, y][0] > 50]
            red = [y for y in ys if cells[x, y][0] > 2.2 * max(cells[x, y][1:])]
            if len(ys) < 10:
                continue
            middle[x] = (ys[0] + ys[-1]) / 2
            if len(red) > 5:
                shade[x] = max(cells[x, y][0] for y in red) / 200
                cloth[x] = common([pic.get(x, y) for y in red if cells[x, y][0] >= shade[x] * 150])
        for x in middle:
            near = min(cloth, key=lambda q: abs(q - x))
            shade[x], cloth[x] = shade[near], cloth[near]
        for x, y in cells:
            if x in middle and abs(y - middle[x]) < 7.6 and cells[x, y]:
                pic.set(x, y, cloth[x])
        used = [i for i in set(pic.area((x0, 88, 72, 100))) if i]
        left = x0 + (72 - text.width) // 2 + 1
        for i in range(text.width):
            x = left + i
            if x not in middle:
                continue
            level = min(1, 0.45 + 0.6 * min(1, shade[x]))
            for j in range(text.height):
                if text.getpixel((i, j)) > 128:
                    pic.set(x, round(middle[x]) - 5 + j, nearest((248 * level,) * 3, pal, [k for k in used if k in pal]))
    box = (x0 + 48, 240, 46, 12)
    used = [i for i in set(pic.area((x0, 224, 72, 32))) if i]
    pic.fill(box, 0)
    paint(pic, (x0 + 48, 240, 6, 11), [(placed(pixel_text(",", glyphs), (6, 11), (1, 0)), WHITE)], pal, used)
    paint(pic, (x0 + 60, 241, 31, 11), [(placed(pixel_text("bowls", glyphs), (31, 11), (0, 0)), WHITE)], pal, used)


TITLE_PREFIXES = (("N", "o", "v", "i", "ce"), ("Ru", "m", "o", "r", "ed"), ("Po", "p", "u", "l", "ar"),
                  ("F", "a", "m", "o", "us"), ("Ja", "pa", "n's", " Be", "st"), ("Leg", "en", "d", "ar", "y"))
TITLE_NOUNS = ("Cook", "Chef", "Expert", "Master", "Ironman", "Sage")
PAGES = ((0, 128, 128, 141), (128, 384, 0, 142), (384, 640, 0, 143))  # picture columns, first u, texture page


def brush_titles(pic):
    """Letters two inches high for the summit. Returns the layout table for asm/text.asm: 6 ranks of 6 pieces, then
    6 ranks of 2; a piece is u, v, width, height, centre x, centre y, page, 0."""
    pic.px = [0] * len(pic.px)
    scale, pad, gap = 0.42, 6, 12
    ramen = brush.width("Ramen") * scale
    squeeze = {w: min(scale, (300 - ramen - gap) / brush.width(w)) for w in TITLE_NOUNS}
    sizes = {t: scale for t in ("Ramen", *(t for parts in TITLE_PREFIXES for t in parts))} | squeeze

    drawn = {}  # text: (mask cropped to its ink, its offset from the left edge and the baseline)
    for text, sx in sizes.items():
        size = round(brush.width(text) * sx) + 2 * pad, round(140 * scale) + 2 * pad
        mask = brush.draw(text, size, lambda a, b, sx=sx: (a * sx + pad, b * scale + pad, (sx + scale) / 2), bold=1.12)
        box = mask.getbbox()
        drawn[text] = mask.crop(box), box[0] - pad, box[1] - pad - 100 * scale

    shelves, where = [], {}  # shelf: [next x, y, height, column of PAGES]
    free = [0] * len(PAGES)
    for text, (mask, _, _) in sorted(drawn.items(), key=lambda kv: (-kv[1][0].height, -kv[1][0].width)):
        w, h = mask.width + 1, mask.height + 1
        shelf = next((s for s in shelves if s[2] >= h and s[0] + w <= PAGES[s[3]][1]), None)
        if not shelf:
            column = next((c for c, (left, right, _, _) in enumerate(PAGES) if free[c] + h <= 256 and w <= right - left), None)
            if column is None:
                raise ValueError(f"the rank titles do not fit their picture ({text})")
            shelf = [PAGES[column][0], free[column], h, column]
            shelves.append(shelf)
            free[column] += h
        left, _, u, page = PAGES[shelf[3]]
        paint(pic, (shelf[0], shelf[1], *mask.size), [(mask, WHITE)], GREYS, range(1, 16))
        where[text] = u + shelf[0] - left, shelf[1], page
        shelf[0] += w

    def piece(text, x, baseline):
        (mask, dx, dy), (u, v, page) = drawn[text], where[text]
        return (u, v, *mask.size, round(x + dx + mask.width / 2), round(baseline + dy + mask.height / 2), page, 0)

    table = []
    for parts in TITLE_PREFIXES:
        x, row = 160 - brush.width("".join(parts)) * scale / 2, []
        for t in parts:
            row.append(piece(t, x, 116))
            x += brush.width(t) * scale
        table += [(0,) * 8, *reversed(row)]  # the game shows the last piece of its list first
    for word in TITLE_NOUNS:
        x = 160 - (ramen + gap + brush.width(word) * squeeze[word]) / 2
        table += [piece(word, x + ramen + gap, 180), piece("Ramen", x, 180)]
    return b"".join(struct.pack("<8h", *t) for t in table)


def end_card(pic, pal):
    """"The End" twice, thin above and heavy below; each half is a picture of its own."""
    used = [i for i in set(pic.area((640, 0, 128, 192))) if i]
    pic.fill((640, 0, 128, 192), 0)
    for top, bold in ((0, 0.95), (96, 1.5)):
        word = placed(brush.draw("The End", (190, 47), bold=bold, dry=False), (256, 48), (33, 0))
        for half in (0, 1):
            paint(pic, (640, top + 48 * half, 128, 48), [(word.crop((128 * half, 0, 128 * half + 128, 48)), WHITE)], pal, used)


# ---- sprite tables: where each piece of picture is and how pieces make a sprite

def tables(cvf, glyphs):
    """{entry: bytes} for the two pairs of tables the new pieces need."""
    pictures, cells, town = (bytearray(cvf[i]) for i in (3, 4, 28))

    def picture(table, n, x, y, w, h, base, per_word):
        struct.pack_into("<HHBB", table, n * 8, base[0] + x // per_word, base[1] + y, w, h)
        if x % per_word:
            raise ValueError(f"picture {n} starts inside a word")

    def move(n, x=None, dy=0):
        old = struct.unpack_from("<hh", cells, n * 8)
        struct.pack_into("<hh", cells, n * 8, old[0] if x is None else x, old[1] + dy)

    width = {}
    for n, (word, (x, y)) in {**PREFIXES, **NOUNS, **RAMEN}.items():
        width[n] = pixel_text(word, glyphs).width
        picture(pictures, n, x, y, width[n] + width[n] % 2, 11, (384, 0), 2)
    for level, prefix in enumerate(PREFIXES):
        for rank, noun in enumerate(NOUNS):
            row = (prefix, 466, noun)
            x = 87 - (sum(width[n] for n in row) + 12) // 2
            for k, n in enumerate(row):
                move((6694 + 18 * level + 3 * rank & 0x7FF) + k, x)
                x += width[n] + 6
    picture(pictures, 449, 96, 144, 48, 16, (384, 0), 2)
    for n in range(len(cells) // 8):
        if struct.unpack_from("<H", cells, n * 8 + 4)[0] == 449:
            move(n, struct.unpack_from("<h", cells, n * 8)[0] + 19)
    picture(pictures, 477, 196, 148, 4, 11, (384, 0), 2)
    picture(pictures, 478, 60, 109, 30, 10, (384, 0), 2)
    for n, x in ((690, 80), (691, 128)):
        picture(town, n, x, 208, 48, 24, (964, 256), 4)
    n = 334  # the shop's name on the kitchen's sign: 1 to 8 pieces of 24 pixels, side by side as letters run across them
    for count in range(1, 9):
        for k in range(count):
            move(n, 96 - 12 * count + 24 * k)
            n += 1
    return {3: bytes(pictures), 4: bytes(cells), 28: bytes(town)}


# ---- town map, street signs, save plaques

def plate(pic, x, y, w, word, glyphs, pal, blank):
    used = set(pic.area((x, y, w, 24)))
    for j in range(24):
        for i in range(w):
            pic.set(x + i, y + j, blank[j][min(i, w - 1 - i, len(blank[j]) - 1)])
    paint(pic, (x, y, w, 24), outlined(centred(pixel_text(word, glyphs, gap=1 if len(word) > 21 else 2), (w, 24), 1)), pal,
          used | {v for r in blank for v in r})


def town_map(pic, pal, glyphs):
    blank = [[pic.get(320 + i, 72 + j) for i in range(24)] for j in range(24)]  # left end of the "back streets" plate
    for n, word in enumerate(PLATES):
        plate(pic, 320 + n % 2 * 120, n // 2 * 24, 120, word, glyphs, pal, blank)
    plate(pic, 560, 176, 120, "Your Reputation", glyphs, pal, blank)
    label(pic, (584, 133, 98, 11), "Charumera Map", glyphs, pal, (24, 24, 24))
    label(pic, (577, 207, 70, 11), "Reputation", glyphs, pal, (24, 24, 24))


def street_sign(pic, words, glyphs):
    for n, word in enumerate(words):
        word = word.removeprefix("Station ")  # "Station Shopping Street" is wider than a sign
        box = (0, 16 * n, 96, 14)
        used = set(pic.area(box))
        pic.fill((0, 16 * n, 96, 14), common(pic.area(box)))
        gap = 2 if pixel_text(word, glyphs).width <= 94 else 1
        paint(pic, box, outlined(centred(pixel_text(word, glyphs, gap), (96, 14))), GREYS | {0: BLACK}, used)


def plaques(pic, pal, glyphs):
    for x, word in ((0, "Save"), (64, "Load")):
        box = (x + 7, 4, 40, 13)
        used = set(pic.area((x, 0, 56, 21)))
        pic.fill(box, common(pic.area(box)))
        paint(pic, box, outlined(centred(brush.draw(word, (31, 13), bold=1.15, dry=False), (40, 13))), pal, used)


# ---- shop signs in the full-screen pictures of EV_BG.CVF

# picture: ((box to clean, light or dark lettering, English, box to letter, brush or pixel, colour, strength), ...)
SHOPS = {
    61: (((0, 24, 13, 69), "light", "", None, "", None, 0),
         ((28, 38, 200, 52), "light", "Raimeiken", (22, 34, 204, 58), "brush", (232, 208, 184), 0.92)),
    66: (((74, 68, 116, 20), "dark", "Bonito, Kelp, Clams", (72, 69, 120, 18), "pixel", (72, 44, 36), 1),),
    68: (((143, 76, 88, 22), "dark", "Inoue Diner", (143, 77, 88, 20), "pixel", (56, 28, 20), 1),),
    71: (((132, 93, 76, 13), "light", "Yamada Tofu", (128, 92, 90, 14), "pixel", (168, 104, 76), 1),
         ((293, 83, 27, 12), "dark", "Noodles", (292, 82, 43, 14), "pixel", (48, 28, 24), 1)),
    72: (((0, 93, 24, 13), "light", "Yamada Tofu", (-56, 92, 90, 14), "pixel", (168, 104, 76), 1),
         ((109, 83, 41, 12), "dark", "Noodles", (108, 82, 43, 14), "pixel", (48, 28, 24), 1),
         ((227, 92, 47, 13), "dark", "Tampopo", (226, 91, 49, 14), "pixel", (40, 24, 20), 1)),
    73: (((60, 148, 250, 32), "dark", "Mystery Shack", (70, 150, 180, 24), "pixel", BLACK, 1),),
    74: (((42, 19, 240, 58), "light", "Broiled Eel", (44, 20, 234, 56), "brush", (150, 138, 138), 0.92),),
    76: (((0, 27, 234, 49), "dark", "Chinese Soba", (4, 26, 230, 50), "brush", (108, 56, 24), 0.92),),
    82: (((100, 0, 134, 20), "red", "Tobacco", (104, 1, 126, 26), "brush", (184, 8, 0), 1),),
}
SHOPS |= {i: (((60, 148, 250, 32), "dark", "Burattei Grill", (70, 150, 180, 24), "pixel", BLACK, 1),) for i in (84, 86, 87)}


def shop(pic, pal, glyphs, signs):
    every = set(pic.px) & set(pal)
    for box, kind, text, spot, style, colour, strength in signs:
        x, y, w, h = box
        grey = Image.new("L", (w, h))
        grey.putdata([sum(pal.get(v, BLACK)) // 3 for v in pic.area(box)])
        if kind == "red":
            bad = [pal.get(v, BLACK)[0] > 1.6 * max(pal.get(v, BLACK)[1:]) for v in pic.area(box)]
        else:
            near = []  # what the cloth looks like around each pixel: the median of its neighbourhood
            rows = [list(grey.crop((0, j, w, j + 1)).getdata()) for j in range(h)]
            for j in range(h):
                for i in range(w):
                    around = sorted(rows[b][a] for b in range(max(0, j - 14), min(h, j + 15), 3)
                                    for a in range(max(0, i - 14), min(w, i + 15), 3))
                    near.append(around[len(around) // 2])
            sign = 1 if kind == "light" else -1
            bad = [(v - n) * sign > max(7, n * 0.10) for v, n in zip(grey.getdata(), near)]
        holes = Image.new("L", (w, h))
        holes.putdata([255 if b else 0 for b in bad])
        holes = grow(holes)
        mend(pic, box, lambda a, b: holes.getpixel((a - x, b - y)), pal)
        if not text:
            continue
        sx, sy, sw, sh = spot
        if style == "brush":
            tall = min(sh - 4, round((sw - 6) / brush.width(text) * 116))
            mask = brush.draw(text, (sw, tall), bold=1.05, dry=False)
        else:
            mask = pixel_text(text, glyphs, gap=2 if pixel_text(text, glyphs).width <= sw - 2 else 1)
        mask = centred(mask, (sw, sh)).point(lambda v: round(v * strength))
        cut = max(0, -sx), 0, min(sw, pic.w - sx), sh  # some signs run off the picture
        paint(pic, (max(0, sx), sy, cut[2] - cut[0], sh), [(mask.crop(cut), colour)], pal, every)


def build_scenes(cvf, glyphs):
    """{entry of EV_BG.CVF: bytes}"""
    out = {}
    for i, signs in SHOPS.items():
        p = Picture(cvf[i])
        shop(p, clut(cvf[i]), glyphs, signs)
        out[i] = p.bytes()
    return out


def patch(rps):
    """The kitchen's bowl counter: x of six digits, the comma and "bowls"."""
    old, new = (11, 23, 47, 59, 71, 83, 35, 95), (11, 23, 35, 51, 63, 75, 47, 90)
    rps.programs[DONBURICOUNT] = entry.edit(rps.programs[DONBURICOUNT], {
        0x2D0: tuple(struct.pack("<8I", *v) for v in (old, new))})


def build(kitchen_cvf, glyphs):
    """({entry of KITCHEN.CVF: bytes}, layout of the brush titles)"""
    c, out = kitchen_cvf, tables(kitchen_cvf, glyphs)
    common_colours = Picture(c[1]).px
    rows = {i: palette(c[6], i, 256) for i in range(8)}
    rows["grey"] = {i: rgb(v) for i, v in enumerate(common_colours[64:256]) if v}

    p = Picture(c[KITCHEN])
    kitchen(p, rows, glyphs)
    out[KITCHEN] = p.bytes()
    p = Picture(c[FOODS])
    squares(p, palette(c[8], 0, 256), glyphs, {
        (480, 0): "Tare", (512, 0): "Secret", (544, 0): "Bowl", (576, 0): "Noodle",
        (32, 64): "1", (64, 64): "2", (96, 64): "3", (544, 96): "4", (576, 96): "5", (608, 96): "6"})
    red, paper = (184, 24, 24), common(p.area((8, 2, 16, 3)))
    used = set(p.area((0, 0, 31, 31)))
    p.fill((1, 7, 29, 17), paper)
    for y, word in ((6, "Charu"), (15, "mera")):
        paint(p, (1, y, 29, 11), [(centred(pixel_text(word, glyphs, gap=1), (29, 11)), red)], palette(c[8], 0, 256), used)
    out[FOODS] = p.bytes()
    p = Picture(c[COMMON])
    common_pieces(p, glyphs)
    out[COMMON] = p.bytes()
    p = Picture(c[SAVES])
    plaques(p, clut(c[SAVES]), glyphs)
    out[SAVES] = p.bytes()
    p = Picture(c[TITLE])
    title(p, glyphs)
    out[TITLE] = p.bytes()
    p = Picture(c[TOWNMAP])
    town_map(p, palette(c[27], 1, 256), glyphs)
    out[TOWNMAP] = p.bytes()
    p = Picture(c[INTRO])
    intro(p, clut(c[INTRO]))
    out[INTRO] = p.bytes()
    p = Picture(c[SUMMIT])
    summit(p, palette(c[23], 2, 256), glyphs)
    out[SUMMIT] = p.bytes()
    p = Picture(c[RANKS])
    layout = brush_titles(p)
    out[RANKS] = p.bytes()
    p = Picture(c[ENDCARD])
    end_card(p, rows["grey"])
    out[ENDCARD] = p.bytes()
    for i, words in SIGNS.items():
        p = Picture(c[i])
        street_sign(p, words, glyphs)
        out[i] = p.bytes()
    return out, layout


def clut(tim, colours=256):
    return {i: rgb(v) for i, v in enumerate(struct.unpack_from(f"<{colours}H", tim, 20)) if v}
