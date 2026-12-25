"""List the scene numbers that tools/debug/scene.lua takes: number, event file, program index and name.

    python -X utf8 tools/debug/scenes.py [TEXT]    only lines containing TEXT, such as EV07 or sc100
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from extract import containers, find_image  # noqa: E402
from formats import Disc  # noqa: E402


ENDS, NAMES = 0x280, 0x2F0  # tables in eventexec: where each event file's scene numbers end, every scene's name


def scenes(boxes):
    """[(event file, program index, name)] in scene number order, from the game's own tables."""
    d = next(p.data for p in boxes["MAIN"].programs if p.name == "eventexec")
    out = []
    for f, end in enumerate(struct.unpack_from("<28I", d, ENDS)):
        names = [p.name for p in boxes[f"EV{f:02}"].programs]
        while len(out) < end:
            at = struct.unpack_from("<I", d, NAMES + 4 * len(out))[0] * 2
            name = d[at:d.index(b"\0", at)].decode("ascii")
            out.append((f"EV{f:02}", names.index(name), name))
    return out


if __name__ == "__main__":
    for n, (name, k, prog) in enumerate(scenes(containers(Disc(find_image())))):
        line = f"{n:3} {name}.{k:02} {prog}"
        if len(sys.argv) < 2 or sys.argv[1] in line:
            print(line)
