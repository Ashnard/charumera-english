"""Build the patched disc image.

    python -X utf8 tools/build.py --identity   rebuild with no edits; must equal the original byte for byte
    python -X utf8 tools/build.py --marker     Japanese replaced by numbered full-width lines, for testing

Needs mkpsxiso 2.30 in tools/mkpsxiso/. Output goes to build/.
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract import ROOT, SHA1, check_image, containers, find_image, japanese  # noqa: E402
from formats import DATA_LEN, Cvf, Disc  # noqa: E402

BUILD = ROOT / "build"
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


def script_files(disc, changes):
    """{disc path: bytes} for {container: {program: {offset: bytes}}}, checked against the load buffers."""
    out, events = {}, {}
    for name, rps in containers(disc).items():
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
    ap.add_argument("--identity", action="store_true")
    ap.add_argument("--marker", action="store_true")
    a = ap.parse_args()
    if a.identity == a.marker:
        ap.error("choose --identity or --marker (the English script does not exist yet)")
    image = find_image(a.image)
    check_image(image)
    disc = Disc(image)
    unpack(image)
    for path, data in script_files(disc, markers(disc) if a.marker else {}).items():
        (BUILD / "tree" / path).write_bytes(data)
    name = "identity" if a.identity else "marker"
    run(tool("mkpsxiso"), "-y", "-o", f"{name}.bin", "-c", f"{name}.cue", "layout.xml")
    if a.identity:
        check_image(BUILD / "identity.bin")
        print("identical to the original:", SHA1)
    print(BUILD / f"{name}.bin")


if __name__ == "__main__":
    main()
