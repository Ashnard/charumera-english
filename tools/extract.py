"""Extract the Japanese script from your own disc image into work/jp/ (never committed).

    python -X utf8 tools/extract.py [IMAGE.bin]
"""
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from formats import EXE_HEADER, EXE_LOAD, Cvf, Disc, Rps, decode, items  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SHA1 = "dd9dc5cb453ae5f4336e9fcc7977feed55dae552"


# other text in the EXE: address and byte length
EXE_TEXT = {0x150508: 32, 0x19E094: 18}


def find_image(arg=None):
    if arg:
        return Path(arg)
    usual = ROOT / "Charumera (Japan)" / "Charumera (Japan).bin"
    if usual.exists():
        return usual
    found = [p for p in ROOT.glob("*/Charumera (Japan).bin") if p.parent.name != "build"]
    if not found:
        sys.exit("Put 'Charumera (Japan).bin' in a folder beside tools/, or pass its path.")
    return found[0]


def check_image(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    if h.hexdigest() != SHA1:
        sys.exit(f"{path}: sha1 {h.hexdigest()}, expected {SHA1}")


def containers(disc):
    """{name: Rps} for the main script and the 28 event files."""
    out = {"MAIN": Rps(disc.read("RAHMEN/RMN_OBJE.RPS"))}
    cvf = Cvf(disc.read("RAHMEN/EVT_DATA.CVF"))
    out.update({f"EV{i:02d}": Rps(cvf[i]) for i in range(len(cvf))})
    return out


def japanese(b):
    return any(c >= 0x81 for c in b)


def rows(disc):
    """{file: [row]}; ids are FILE.PROGRAM.OFFSET, stable because they come from the original disc."""
    out = {}
    for name, rps in containers(disc).items():
        r = out[name] = []
        for k, p in enumerate(rps.programs):
            refs = p.pointers()
            for off, s in p.strings().items():
                if japanese(s):
                    r.append({"id": f"{name}.{k:02d}.{off:04x}", "prog": p.name, "refs": len(refs[off]),
                              "jp": decode(s).replace("\r\n", "\n")})
    exe = disc.read("RAHMEN/SLPS_024.15")
    out["ITEMS"] = []
    for a, n, d in items(exe):
        out["ITEMS"].append({"id": f"ITEM.{a:06x}.name", "jp": decode(n)})
        out["ITEMS"].append({"id": f"ITEM.{a:06x}.desc", "jp": decode(d)})
    out["EXE"] = [{"id": f"EXE.{a:06x}", "jp": decode(exe[a - EXE_LOAD + EXE_HEADER:][:n])} for a, n in EXE_TEXT.items()]
    return out


def main():
    image = find_image(sys.argv[1] if len(sys.argv) > 1 else None)
    check_image(image)
    dest = ROOT / "work" / "jp"
    dest.mkdir(parents=True, exist_ok=True)
    total = chars = 0
    for name, r in rows(Disc(image)).items():
        (dest / f"{name}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        total += len(r)
        chars += sum(len(x["jp"].replace("\n", "")) for x in r)
    print(f"{total} strings, {chars} characters -> {dest}")


if __name__ == "__main__":
    main()
