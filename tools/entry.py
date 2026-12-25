"""The screens where the player names the shop and each ramen, and the names the game starts with.

Names stay two bytes per letter, 8 for the shop and 12 for a ramen. The letter sheet shows full-width letters on the
game's grid; asm/text.asm turns the chosen ones into narrow letters. The word sheet uses narrow letters directly.
"""
import struct

import font
from formats import Program

SHOP, RAMEN, CARD = "Atariya", "Novice Ramen", "Charumera"
CURSOR = 0x176B30  # x and y of each letter place, kept up to date by asm/text.asm
# 20 codes a row; the last one lies under the command column
LETTERS = (
    "ＡＢＣＤＥＦＧＨＩＪＫＬＭ　１２３４５　"
    "ＮＯＰＱＲＳＴＵＶＷＸＹＺ　６７８９０　"
    "ａｂｃｄｅｆｇｈｉｊｋｌｍ　！？＆’－　"
    "ｎｏｐｑｒｓｔｕｖｗｘｙｚ　．，：（）　"
    "★☆●○◆◇♪∞～＋＝×／％＃＊＠”；　"
)
RAMEN_WORDS = (
    ("Ramen", "Noodle", "Soup", "Bowl", "House", "No. 1"),
    ("Miso", "Soy", "Salt", "Pork", "Beef", "Chicken"),
    ("Shrimp", "Veggie", "Garlic", "Leek", "Butter", "Curry"),
    ("Spicy", "Rich", "Light", "Hot", "Extra", "Large"),
    ("Special", "Deluxe", "Super", "Classic", "Golden", "Naruto"),
)
SHOP_WORDS = (
    ("Ramen", "Noodle", "House", "Shop", "Stall", "No. 1"),
    ("Miso", "Soy", "Salt", "Pork", "Soup", "Bowl"),
    ("Lucky", "Happy", "Golden", "Tasty", "Best", "Super"),
    ("King", "Master", "Uncle", "Papa", "Mama", "Star"),
    ("Dragon", "Tiger", "Moon", "Night", "Street", "Naruto"),
)
COLUMNS, STEP, SLOT = 6, 44, 9  # words in a row, pixels and codes for each
SYMBOLS = "!\"#%&'()*+,-./:;=?@"  # with a full-width twin on the letter sheet

NAMEENTRY, DATA, ENTERSHOPNAME = 24, 25, 38  # programs of RMN_OBJE.RPS


def wide(ch):
    """The full-width twin of an ASCII character, as the entry sheet spells it."""
    return {"'": "’", '"': "”", "-": "－"}.get(ch, chr(ord(ch) + 0xFEE0))


def narrow(text):
    """Two-byte narrow letters, the only kind the name code can hold."""
    return b"".join(struct.pack(">H", font.code(c)) for c in text)


def words(rows, glyphs):
    """(sheet bytes, lengths). Every word fills SLOT codes and exactly STEP pixels, so one table of places does."""
    out, lengths = b"", []
    for row in rows:
        for w in row:
            left, blanks = STEP - font.width(w, glyphs), SLOT - len(w)
            if left < 1 or blanks < 1 or left > blanks * font.FILLERS:
                raise ValueError(f"entry word {w!r} does not fit its place")
            out += narrow(w)
            for i in range(blanks):
                n = left * (i + 1) // blanks - left * i // blanks
                out += struct.pack(">H", font.filler(n))
            lengths.append(len(w))
        out += b"\r\n"
        lengths.append(0)  # the command column
    return out[:-2], lengths


def strings(glyphs, original):
    """{string offset in nameentrydata: bytes}: letters, katakana (unchanged), hiragana, words."""
    letters = LETTERS.encode("cp932")
    assert len(letters) == 200
    return {0x1238: letters, 0x13CC: original[0x1238], 0x1496: words(RAMEN_WORDS, glyphs)[0],
            0x2FC4: words(SHOP_WORDS, glyphs)[0]}


def edit(program, changes, unlink=()):
    """Program with {offset: (old, new)} bytes changed; unlink = pointers that become plain numbers."""
    d = bytearray(program.data)
    for at, (old, new) in changes.items():
        if d[at:at + len(old)] != old or len(old) != len(new):
            raise ValueError(f"{program.name} {at:x}: unexpected bytes {d[at:at + len(old)].hex()}")
        d[at:at + len(old)] = new
    if unlink:
        if not set(unlink) <= set(program.relocs):
            raise ValueError(f"{program.name}: not a pointer")
        room = program.off[1] - program.off[8]
        keep = b"".join(struct.pack("<H", r // 2) for r in program.relocs if r not in unlink)
        d[program.off[8]:program.off[1]] = keep.ljust(room, b"\0")
    return Program(bytes(d))


def patch(rps, glyphs):
    """Edit the entry programs of RMN_OBJE.RPS in place."""
    def table(program, at, values):
        old = program.data[at:at + 4 * len(values)]
        return {at: (old, struct.pack(f"<{len(values)}I", *values))}

    h = lambda *v: struct.pack(f"<{len(v)}H", *v)
    zero = 0x0400  # "push 0" in place of "push constant n"
    name, data, shop = (rps.programs[i] for i in (NAMEENTRY, DATA, ENTERSHOPNAME))
    ramen_len, shop_len = words(RAMEN_WORDS, glyphs)[1], words(SHOP_WORDS, glyphs)[1]
    # the kanji frame and the old word grid are not drawn; changing sheets looks up its column in what was kanji_page
    rps.programs[NAMEENTRY] = edit(name, {
        0x94: (h(0x0600, 0xE431), h(zero, 0xE431)), 0xBC: (h(0x0601, 0xE431), h(zero, 0xE431)),
        0x9DE: (h(0x0600), h(zero)),
        0xA5A: (h(0x0F01, 7), h(0x0F01, 2)), 0xAAE: (h(0x0F01, 7), h(0x0F01, 2)),
        **table(name, 0xD38, ramen_len),
        **table(name, 0xE84, [CURSOR + 8 * i for i in range(12)]),
    }, range(0xE84, 0xEB4, 4))
    at = [i for i in range(0x9A0, 0xA20, 2) if shop.data[i:i + 4] == h(0x0F01, 7)]
    if len(at) != 2:
        raise ValueError("entershopname: sheet change not found")
    rps.programs[ENTERSHOPNAME] = edit(shop, {
        0x96: (h(0x0601, 0xE431), h(zero, 0xE431)), 0xBE: (h(0x0602, 0xE431), h(zero, 0xE431)),
        0x93E: (h(0x0601), h(zero)),
        **{i: (h(0x0F01, 7), h(0x0F01, 2)) for i in at},
        **table(shop, 0xCB8, shop_len),
        **table(shop, 0xDC4, [CURSOR + 8 * i for i in range(8)]),
    }, range(0xDC4, 0xDE4, 4))
    column = [min(19, round(STEP * c / 14)) for c in range(COLUMNS)] + [19]
    start = [r * (COLUMNS * SLOT + 1) + min(c, COLUMNS - 1) * SLOT for r in range(5) for c in range(COLUMNS + 1)]
    frames = {}
    for i in range(35):  # x, y, width, height of the frame around each word
        if i % 7 < COLUMNS:
            rect = struct.unpack_from("<I", data.data, 0x10D0 + i * 4)[0] * 2
            frames.update(table(data, rect, [14 + STEP * (i % 7), 154 + 14 * (i // 7), STEP - 2, 12]))
    rps.programs[DATA] = edit(data, {
        **table(data, 0x12C, [0] * 100),  # no kanji
        **table(data, 0x2BC, column + [0] * 93),
        **table(data, 0x115C, start),
        **table(data, 0x11E8, [min(COLUMNS - 1, c * 14 // STEP) for c in range(19)] + [COLUMNS]),
        **frames,
    })


def tables(glyphs, sign_widths):
    """(signs.bin, names.bin) for asm/text.asm."""
    pairs = b"".join(bytes([wide(c).encode("cp932")[1], font.code(c) & 255]) for c in SYMBOLS)
    if any(wide(c).encode("cp932")[0] != 0x81 for c in SYMBOLS):
        raise ValueError("a symbol is not in row 81")
    names = narrow(SHOP).ljust(18, b"\0") + narrow(RAMEN).ljust(26, b"\0")
    card = "".join(map(wide, CARD)).encode("cp932").ljust(64, b"\0")
    if len(names) != 44 or len(card) != 64:
        raise ValueError("a starting name is too long")
    return bytes(sign_widths) + pairs + b"\0", names + card


def sign_font(cvf):
    """({entry of FC_24_16.CVF: bytes}, widths): the game's own full-width letters, cut to their width.

    A block holds ten 24x24 glyphs. Narrow letters go to the empty row 85, each stored as wide as it is drawn."""
    out, widths = {}, []
    for n in range(95):
        ch = chr(0x20 + n)
        i = font.cell_index(font.code(ch))
        if ch == " ":
            widths.append(8)
            continue
        src = font.cell_index(int.from_bytes(wide(ch).encode("cp932"), "big"))
        cell = cvf[src // 10][src % 10 * 288:][:288]
        rows = [[v for b in cell[y * 12:y * 12 + 12] for v in (b >> 4, b & 15)] for y in range(23)]
        ink = [x for x in range(24) if any(r[x] for r in rows)]
        if not ink:
            widths.append(8)
            continue
        size = ink[-1] - ink[0] + 1
        w = min(24, -(-(size + 1) // 4) * 4)
        left = (w - size) // 2
        rows = [[0] * left + r[ink[0]:ink[-1] + 1] + [0] * (w - left - size) for r in rows]
        block = out.setdefault(i // 10, bytearray(cvf[i // 10]))
        at = i % 10 * 288
        if any(block[at:at + 288]):
            raise ValueError(f"sign glyph {ch!r} is not empty")
        packed = bytes(r[x] << 4 | r[x + 1] for r in rows for x in range(0, w, 2))
        block[at:at + len(packed)] = packed
        widths.append(w)
    return {k: bytes(v) for k, v in out.items()}, widths
