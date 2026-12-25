# Charumera English translation

Work in progress: an English fan translation of *Charumera* (チャルメラ), a ramen stall game for the PlayStation
(Victor Interactive Software, 1999, SLPS-02415). There is no playable patch yet.

This repository contains no game data. You need your own disc image, `Charumera (Japan).bin`:
sha1 `dd9dc5cb453ae5f4336e9fcc7977feed55dae552`.

## Working on it

1. Put the image in a folder named `Charumera (Japan)` here.
2. Unpack [mkpsxiso 2.30](https://github.com/Lameguy64/mkpsxiso/releases/tag/v2.30) into `tools/mkpsxiso/` and
   [armips 0.11](https://github.com/Kingcom/armips) into `tools/armips/`.
3. Install Pillow (`pip install pillow`), which redraws the pictures. Run the tools with Python 3.10 or later:

| Command | Does |
|---|---|
| `python -X utf8 tools/test_formats.py` | checks the format code against your disc |
| `python -X utf8 tools/test_english.py` | checks the font, line wrapping and code patch |
| `python -X utf8 tools/extract.py` | writes the Japanese script to `work/jp/` |
| `python -X utf8 tools/build.py --identity` | rebuilds the disc and compares it with the original |
| `python -X utf8 tools/build.py --marker` | builds a test disc with numbered event lines |
| `python -X utf8 tools/build.py --english` | builds the disc with the English lines from `script/` |
| `python -X utf8 tools/debug/scenes.py` | lists the scene numbers for testing |

`tools/debug/scene.lua` makes New Game open any of the 498 scenes or a critic's visit in PCSX-Redux, without changing the
disc; `tools/debug/limits.lua` logs how close a run comes to the game's memory limits.

Disc formats are described in [docs/format.md](docs/format.md).
