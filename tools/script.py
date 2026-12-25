"""The English script: script/*.tsv, one line per string, "id<TAB>English".

The id is FILE.PROGRAM.OFFSET as written by tools/extract.py. "\\n" in the English is a forced line break; other breaks
are added here from the real glyph widths. "@?" starts a choice. Lines starting with "# " are comments.
"""
from pathlib import Path

import font
import pack

SCRIPT = Path(__file__).resolve().parent.parent / "script"
BOX, ROWS, CHOICE = 228, 6, 228 - 24  # balloon width and rows in the game; width left for a choice
NAME, BOARD, CHALK = 126, 118, 104  # kitchen blackboard: name row, description rows, third row
TOPPINGS, TAGGED = 0x198A24, 96  # from this item on, a size tag is drawn at the right of the name row
ON_BOARD = "ITEM.", "MAIN.21."  # program 21 is iteminformation
SAVING, WINDOW = ("MAIN.34.", "MAIN.35."), 192  # loaddata and savedata: 192 pixels by 4 rows
CREDITS, PAGE = "MAIN.76.", 252  # staffroll: rows are laid out by hand
GLYPHS = 256  # entries in the balloon's glyph array (asm/text.asm)


def read(folder=SCRIPT):
    out = {}
    for path in sorted(folder.glob("*.tsv")):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line or line.startswith("# "):
                continue
            key, tab, text = line.partition("\t")
            if not tab or not text or "\t" in text:
                raise ValueError(f"{path.name} line {n}: expected id<TAB>English")
            if key in out:
                raise ValueError(f"{path.name} line {n}: {key} appears twice")
            out[key] = text.replace("\\n", "\n")
    return out


def fill(text, glyphs, limit):
    """Rows filled word by word."""
    return rows_of(measured(text, glyphs), glyphs[" "][1], limit)


def measured(text, glyphs):
    """[[(word, width)]] for each paragraph."""
    return [[(w, font.width(w, glyphs)) for w in para.split(" ")] for para in text.split("\n")]


def rows_of(paragraphs, space, limit, widths=None):
    """widths, if given, receives the width of each row."""
    out = []
    for para in paragraphs:
        line, size = para[0]
        for word, w in para[1:]:
            if line and size + space + w > limit:
                out.append(line)
                if widths is not None:
                    widths.append(size)
                line, size = word, w
            elif line:
                line, size = f"{line} {word}", size + space + w
            else:
                line, size = word, w
        out.append(line)
        if widths is not None:
            widths.append(size)
    return out


def wrap(text, glyphs, limit):
    """Rows no wider than limit: as few as possible, then as even as possible, so no word is left alone on a row."""
    words, space, sizes = measured(text, glyphs), glyphs[" "][1], []
    rows = rows_of(words, space, limit, sizes)
    narrower = min(limit, max(sizes)) - 1  # any limit down to the widest row gives the same rows
    while narrower > 0:
        sizes = []
        closer = rows_of(words, space, narrower, sizes)
        if len(closer) > len(rows) or max(sizes) > narrower:
            break
        rows, narrower = closer, max(sizes) - 1
    return rows


def balloon(key, text, glyphs):
    """Wrapped text for one balloon; raises when the game's balloon can't hold it."""
    prompt, *choices = text.split("@?")
    parts = [wrap(prompt, glyphs, BOX)] + [wrap(c, glyphs, CHOICE) for c in choices]
    rows = sum(map(len, parts))
    wide = [r for i, p in enumerate(parts) for r in p if font.width(r, glyphs) > (CHOICE if i else BOX)]
    drawn = sum(len(r.replace(" ", "")) for p in parts for r in p)
    long_prompt = choices and len(parts[0]) > 1  # such a balloon moves below the speaker, its tail across the text
    if wide or rows > ROWS or drawn > GLYPHS or len(choices) > 3 or long_prompt:
        raise ValueError(f"{key}: {rows} rows, {drawn} glyphs, {len(choices)} choices, too wide: {wide}")
    return "@?".join("\n".join(p) for p in parts)


def board(key, text, glyphs):
    """Wrapped text for the kitchen blackboard: a name on one row, or three rows, the last beside the drawn chalk."""
    name = key.endswith(".name")
    limit = BOARD if not name else TAGGED if int(key.split(".")[1], 16) >= TOPPINGS else NAME
    rows = wrap(text, glyphs, limit)
    wide = [font.width(r, glyphs) for r in rows]
    if len(rows) > (1 if name else 3) or max(wide) > limit or wide[2:] and wide[2] > CHALK:
        raise ValueError(f"{key}: does not fit the blackboard: {rows} {wide}")
    return "\n".join(rows)


def fixed(key, text, glyphs):
    """A save window message or a page of credits. Rows that start with spaces keep them."""
    limit, most = (PAGE, 14) if key.startswith(CREDITS) else (WINDOW, 4)
    rows = [r for p in text.split("\n") for r in ([p] if key.startswith(CREDITS) or p.startswith(" ") else wrap(p, glyphs, limit))]
    if len(rows) > most or max(font.width(r, glyphs) for r in rows) > limit or len(text.replace(" ", "")) > GLYPHS - 64 * (limit == WINDOW):
        raise ValueError(f"{key}: does not fit: {rows}")
    return "\n".join(rows)


def fit(key, text, glyphs):
    kind = board if key.startswith(ON_BOARD) else fixed if key.startswith(SAVING + (CREDITS,)) else balloon
    return kind(key, text, glyphs)


def changes(glyphs, japanese, folder=SCRIPT):
    """({container: {program: {offset: bytes}}}, dictionary) for tools/build.py. japanese is {id: original text}.

    Item text comes back as container "ITEM", {address: {"name" or "desc": bytes}}."""
    lines = {key: fit(key, text, glyphs) for key, text in read(folder).items()}
    for key, text in lines.items():
        if key not in japanese:
            raise ValueError(f"{key}: no such string in the game")
        if text.count("@?") != japanese[key].count("@?"):  # an unexpected choice makes the scene lose its next line
            raise ValueError(f"{key}: the Japanese has {japanese[key].count('@?')} choices")
    pieces, out = pack.choose(lines.values()), {}
    for key, text in lines.items():
        name, a, b = key.split(".")
        a, b = (int(a, 16), b) if name == "ITEM" else (int(a), int(b, 16))
        out.setdefault(name, {}).setdefault(a, {})[b] = pack.encode(text, pieces)
    return out, pieces
