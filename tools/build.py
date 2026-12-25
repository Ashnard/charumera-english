"""Build the patched disc image.

    python -X utf8 tools/build.py --identity   rebuild with no edits; must equal the original byte for byte
    python -X utf8 tools/build.py --marker     Japanese replaced by numbered full-width lines, for testing
    python -X utf8 tools/build.py --english    the translation in script/*.tsv

Needs mkpsxiso 2.30 in tools/mkpsxiso/ and, for --english, armips 0.11 in tools/armips/. Output goes to build/.
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import entry  # noqa: E402
import font  # noqa: E402
import gfx  # noqa: E402
import movie  # noqa: E402
import pack  # noqa: E402
import script  # noqa: E402
import streets  # noqa: E402
from extract import ROOT, SHA1, check_image, containers, find_image, japanese, rows  # noqa: E402
from formats import DATA_LEN, Cvf, Disc, put_items  # noqa: E402

BUILD = ROOT / "build"
OPENING = "RAHMEN/OP15S37P.STR"
MAIN_LIMIT, EVENT_LIMIT = 0x50000, 0xE000  # the game's fixed load buffers


def tool(name):
    found = sorted((ROOT / "tools" / "mkpsxiso").rglob(name + ".exe")) or [shutil.which(name)]
    if not found[0]:
        sys.exit(f"{name} not found: unpack mkpsxiso 2.30 into tools/mkpsxiso/")
    return str(found[0])


def run(*cmd):
    r = subprocess.run(cmd, cwd=BUILD, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        sys.exit(f"{cmd[0]} failed:\n{r.stdout[-2000:]}{r.stderr[-2000:]}")


def unpack(image):
    """Fresh tree every time, so a build never starts from an earlier build's files."""
    BUILD.mkdir(exist_ok=True)
    if (BUILD / "tree").exists():
        shutil.rmtree(BUILD / "tree")
    # relative -x: the path is written into layout.xml
    run(tool("dumpsxiso"), "-x", "tree", "-s", "layout.xml", str(Path(image).resolve()))


def script_files(disc, changes, glyphs=None):
    """{disc path: bytes} for {container: {program: {offset: bytes}}}, checked against the load buffers."""
    out, events = {}, {}
    for name, rps in containers(disc).items():
        if glyphs and name == "MAIN":
            data = rps.programs[entry.DATA].strings()
            changes = changes | {"MAIN": changes["MAIN"] | {entry.DATA: entry.strings(glyphs, data)}}
            entry.patch(rps, glyphs)
            gfx.patch(rps)
        new = rps.build(changes.get(name, {}))
        limit = MAIN_LIMIT if name == "MAIN" else EVENT_LIMIT
        size = -(-len(new) // DATA_LEN) * DATA_LEN
        if size > limit:
            sys.exit(f"{name}: {size} bytes, the game's buffer holds {limit}")
        if name == "MAIN":
            out["RAHMEN/RMN_OBJE.RPS"] = new
        elif changes.get(name):
            events[int(name[2:])] = new
    out["RAHMEN/EVT_DATA.CVF"] = Cvf(disc.read("RAHMEN/EVT_DATA.CVF")).build(events)
    return out


def patch_exe(exe, glyphs, pieces, signs, titles):
    """The game's executable with the English text code from asm/text.asm."""
    armips = ROOT / "tools" / "armips" / "armips.exe"
    armips = str(armips) if armips.exists() else shutil.which("armips") or sys.exit("armips 0.11 not found in tools/armips/")
    (BUILD / "slps.in").write_bytes(exe)
    (BUILD / "widths.bin").write_bytes(font.advances(glyphs))
    (BUILD / "dict.bin").write_bytes(pack.table(pieces))
    for name, data in zip(("signs.bin", "names.bin"), entry.tables(glyphs, signs)):
        (BUILD / name).write_bytes(data)
    (BUILD / "titles.bin").write_bytes(titles)
    (BUILD / "slps.out").unlink(missing_ok=True)
    run(armips, "-root", str(BUILD), "-erroronwarning", str(ROOT / "asm" / "text.asm"))
    return (BUILD / "slps.out").read_bytes()


def english_files(disc):
    glyphs = font.load()
    kitchen = Cvf(disc.read("RAHMEN/KITCHEN.CVF"))
    changes, pieces = script.changes(glyphs, {r["id"]: r["jp"] for f in rows(disc).values() for r in f})
    out = script_files(disc, changes, glyphs)
    signs = Cvf(disc.read("RAHMEN/FC_24_16.CVF"))
    blocks, widths = entry.sign_font(signs)
    out["RAHMEN/FC_24_16.CVF"] = signs.build(blocks)
    pictures, titles = gfx.build(kitchen, glyphs)
    out["RAHMEN/KITCHEN.CVF"] = kitchen.build({0: font.patch(kitchen[0], glyphs)} | pictures)
    scenes = Cvf(disc.read("RAHMEN/EV_BG.CVF"))
    pictures = gfx.build_scenes(scenes, glyphs)
    streets.shops(scenes, pictures, glyphs)
    out["RAHMEN/EV_BG.CVF"] = scenes.build(pictures)
    town = Cvf(disc.read("RAHMEN/TOWN_DAT.CVF"))
    out["RAHMEN/TOWN_DAT.CVF"] = town.build(streets.build(town, glyphs))
    out["RAHMEN/SLPS_024.15"] = patch_exe(put_items(disc.read("RAHMEN/SLPS_024.15"), changes.get("ITEM", {})), glyphs, pieces, widths,
                                          titles)
    return out


def markers(disc):
    """Every event line becomes its own id in full-width letters, plus a full-width ruler where the file has room."""
    changes = {}
    for name, rps in containers(disc).items():
        if name == "MAIN":
            continue
        for k, p in enumerate(rps.programs):
            for off, s in p.strings().items():
                if japanese(s):
                    t = f"{name} {k:02d} {off:04X}".translate({i: i + 0xFEE0 for i in range(0x21, 0x7F)} | {32: "\u3000"})
                    text = t if name == "EV25" else f"{t}\r\nＡＢＣＤＥＦＧＨＩＪＫＬＭＮＯＰＱＲ"
                    changes.setdefault(name, {}).setdefault(k, {})[off] = text.encode("cp932")
    return changes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--image")
    mode = ap.add_mutually_exclusive_group(required=True)
    for m in ("identity", "marker", "english"):
        mode.add_argument(f"--{m}", dest="mode", action="store_const", const=m)
    a = ap.parse_args()
    image = find_image(a.image)
    check_image(image)
    disc = Disc(image)
    unpack(image)
    if a.mode == "english":
        files = english_files(disc)
    else:
        files = script_files(disc, markers(disc) if a.mode == "marker" else {})
    for path, data in files.items():
        (BUILD / "tree" / path).write_bytes(data)
    if a.mode == "english":
        opening = BUILD / "tree" / OPENING
        opening.write_bytes(movie.title(opening.read_bytes(), gfx.logo_mask))
    run(tool("mkpsxiso"), "-y", "-o", f"{a.mode}.bin", "-c", f"{a.mode}.cue", "layout.xml")
    if a.mode == "identity":
        check_image(BUILD / "identity.bin")
        print("identical to the original:", SHA1)
    print(BUILD / f"{a.mode}.bin")


if __name__ == "__main__":
    main()
