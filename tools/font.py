"""English glyphs for the game's 12x12 dialogue font (KITCHEN.CVF entry 0).

The font has one 72-byte cell (12x12, 4bpp, left pixel in the high half) per Shift-JIS code from 8140 to 9872.
English letters go into the unused row 85xx: ASCII c is code 0x8540 + (c - 0x20), skipping 0x857F.
"""
from pathlib import Path

CELL = 72
HEIGHT = 11  # rows the game draws; the cell has 12
INK, EDGE, GAP, SPACE = 15, 5, 2, 4
EXTRA = "é—"  # after ASCII; written in strings as their two-byte codes
FONT = Path(__file__).resolve().parent.parent / "fonts" / "dialogue12.txt"


def low_byte(n):
    """Second byte of the n-th code in a Shift-JIS row (0x7F is never used)."""
    return 0x40 + n + (n >= 0x3F)


def code(ch):
    n = ord(ch) - 0x20 if " " <= ch <= "~" else 95 + EXTRA.index(ch)
    return 0x8500 | low_byte(n)


def cell_index(sjis):
    hi, lo = sjis >> 8, sjis & 255
    return (hi - 0x81) * 188 + lo - (0x40 if lo < 0x7F else 0x41)


def load(path=FONT):
    """{char: (12 rows of 12 levels, advance)}"""
    out = {" ": ([[0] * 12 for _ in range(12)], SPACE)}
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line or line.startswith("; ") and not line[2].isdigit():
            continue
        ch, top, *rows = line.split(" ")
        width = len(rows[0])
        if any(len(r) != width or set(r) - set("#.") for r in rows) or int(top) + len(rows) > HEIGHT or width > 11:
            raise ValueError(f"{path.name} line {n}: bad glyph {ch!r}")
        if ch in out:
            raise ValueError(f"{path.name} line {n}: {ch!r} is drawn twice")
        px = [[0] * 12 for _ in range(12)]
        for y, r in enumerate(rows, int(top)):
            for x, c in enumerate(r):
                if c == "#":
                    px[y][x] = INK
                    if r[x + 1:x + 2] != "#":
                        px[y][x + 1] = EDGE
        out[ch] = (px, width + GAP)
    missing = {chr(c) for c in range(0x20, 0x7F)} | set(EXTRA)
    missing -= set(out)
    if missing:
        raise ValueError(f"glyphs missing: {sorted(missing)}")
    return out


def patch(data, glyphs):
    """The font file with the English cells filled in. Refuses to overwrite a used cell."""
    out = bytearray(data)
    for ch, (px, _) in glyphs.items():
        p = cell_index(code(ch)) * CELL
        if any(data[p:p + CELL]):
            raise ValueError(f"cell for {ch!r} is not empty")
        out[p:p + CELL] = bytes(r[x] << 4 | r[x + 1] for r in px for x in range(0, 12, 2))
    return bytes(out)


def advances(glyphs):
    """188 advance widths for row 85xx, indexed by cell; unused cells keep the full 12."""
    w = bytearray([12] * 188)
    for ch, (_, adv) in glyphs.items():
        w[cell_index(code(ch)) - cell_index(0x8540)] = adv
    return bytes(w)


def encode(text):
    """Patch encoding of one string: ASCII as single bytes, everything else as two-byte codes."""
    from formats import encode as sjis
    out = bytearray()
    for ch in text.replace("\n", "\r\n"):
        out += code(ch).to_bytes(2, "big") if ch in EXTRA else sjis(ch)
    return bytes(out)


def width(line, glyphs):
    return sum(glyphs[c][1] if c in glyphs else 12 for c in line)
