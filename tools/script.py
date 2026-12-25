"""The English script: script/*.tsv, one line per string, "id<TAB>English".

The id is FILE.PROGRAM.OFFSET as written by tools/extract.py. "\\n" in the English is a forced line break; other breaks
are added here from the real glyph widths. "@?" starts a choice. Lines starting with "# " are comments.
"""
from pathlib import Path

import font

SCRIPT = Path(__file__).resolve().parent.parent / "script"
BOX, ROWS, CHOICE = 228, 6, 228 - 24  # balloon width and rows in the game; width left for a choice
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


def wrap(text, glyphs, limit):
    out = []
    for para in text.split("\n"):
        line = ""
        for word in para.split(" "):
            longer = f"{line} {word}" if line else word
            if line and font.width(longer, glyphs) > limit:
                out.append(line)
                line = word
            else:
                line = longer
        out.append(line)
    return out


def balloon(key, text, glyphs):
    """Wrapped text for one balloon; raises when the game's balloon can't hold it."""
    prompt, *choices = text.split("@?")
    parts = [wrap(prompt, glyphs, BOX)] + [wrap(c, glyphs, CHOICE) for c in choices]
    rows = sum(map(len, parts))
    wide = [r for i, p in enumerate(parts) for r in p if font.width(r, glyphs) > (CHOICE if i else BOX)]
    drawn = sum(len(r.replace(" ", "")) for p in parts for r in p)
    if wide or rows > ROWS or drawn > GLYPHS or len(choices) > 3:
        raise ValueError(f"{key}: {rows} rows, {drawn} glyphs, {len(choices)} choices, too wide: {wide}")
    return "@?".join("\n".join(p) for p in parts)


def changes(glyphs, folder=SCRIPT):
    """{container: {program: {offset: bytes}}} for tools/build.py."""
    out = {}
    for key, text in read(folder).items():
        name, prog, off = key.split(".")
        data = font.encode(balloon(key, text, glyphs))
        out.setdefault(name, {}).setdefault(int(prog), {})[int(off, 16)] = data
    return out
