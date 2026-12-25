# Charumera English translation

An unofficial English fan translation of *Charumera* (チャルメラ), a ramen stall game for the PlayStation (Victor Interactive
Software, 1999, SLPS-02415). It comes as a patch for your own disc image. No game data and no pre-patched image is offered here.

Version 0.9: everything is translated, but nobody has yet played it from beginning to end.

## Patching

You need an image of the original Japanese disc as one 2352-byte-per-sector track. If yours is a CHD, extract it first.

| | Original `Charumera (Japan).bin` | Patched v0.9 |
|---|---|---|
| Size | 168,866,544 bytes | 168,866,544 bytes |
| CRC32 | `268086db` | `75697c53` |
| MD5 | `5fd00dac5b1d64274e99ddf036589cbf` | `1fa5ff91c4337a5dd11989d04617eb95` |
| SHA-1 | `dd9dc5cb453ae5f4336e9fcc7977feed55dae552` | `a1393615e6689f008bd5350708ee341cd6a8afc7` |

1. Apply `charumera-en-v0.9.bps` to the `.bin` with a BPS patcher such as Flips or Rom Patcher JS. The patcher refuses an
   image that does not match.
2. Name the result `Charumera (English).bin` and save this next to it as `Charumera (English).cue`:

   ```
   FILE "Charumera (English).bin" BINARY
     TRACK 01 MODE2/2352
       INDEX 01 00:00:00
   ```

3. Open the `.cue` in your emulator and start the game from the beginning. Save states made with the Japanese disc bring the
   Japanese text and code back, so do not use them. Memory card saves do work; a stall named in Japanese keeps its name.

## What is translated

| Part | State |
|---|---|
| Story, customers, critics | English |
| Menus, ingredients, recipes, map, name entry, memory card screens | English |
| Pictures with lettering: logo, plaques, ranks, end card, shop pictures | redrawn |
| Street signs | redrawn, apart from the small print below |
| Opening movie | English title at the end |
| Staff credits | English |

People keep their Japanese names, family name first where both are given.

### Known issues

- Still Japanese: small print on wall posters and notices, a torn danger notice, a few tiny shop signs in the opening movie,
  and single characters used as emblems.
- There are no subtitles, as no spoken lines were found. All 159 sound samples and both music tracks were checked by their
  spectrograms, not by ear. The street background has faint voices in it, too blurred to read as words.
- Some names in the staff credits are guesses, because the characters can be read in more than one way.
- Six scenes that nothing in the game seems to lead to stop when forced open, and a seventh stops after it has ended. The
  original disc does the same.

### Testing

Tested only in PCSX-Redux with OpenBIOS, not on a real console or in other emulators. The remaining 492 of the 498 scenes were
opened directly and looked at, and scripted random play ran for many in-game days, with saving and loading. That is not the
same as a person playing the story through, so reports are welcome.

## How it was made

The translation, the redrawn pictures and the tools were made with an AI assistant (Claude), directed by Ashnard. The script was
reviewed twice beside the Japanese by the same assistant; no fluent speaker has checked it.

*Charumera* belongs to its rights holders, who have nothing to do with this project. The tools and other original work here are
under the [MIT licence](LICENSE); that covers no part of the game itself.

## Building it yourself

1. Put your image in a folder named `Charumera (Japan)` here.
2. Unpack [mkpsxiso 2.30](https://github.com/Lameguy64/mkpsxiso/releases/tag/v2.30) into `tools/mkpsxiso/` and
   [armips 0.11](https://github.com/Kingcom/armips) into `tools/armips/`.
3. Install Pillow and NumPy (`pip install pillow numpy`). Run the tools with Python 3.10 or later:

| Command | Does |
|---|---|
| `python -X utf8 tools/build.py --english` | builds the disc with the English lines from `script/` |
| `python -X utf8 tools/patch.py make ORIGINAL BUILT OUT.bps` | makes the patch and checks it |
| `python -X utf8 tools/patch.py apply ORIGINAL PATCH OUT` | applies a patch |
| `python -X utf8 tools/test_formats.py` | checks the format code against your disc |
| `python -X utf8 tools/test_english.py` | checks the font, line wrapping and code patch |
| `python -X utf8 tools/extract.py` | writes the Japanese script to `work/jp/` |
| `python -X utf8 tools/build.py --identity` | rebuilds the disc and compares it with the original |
| `python -X utf8 tools/build.py --marker` | builds a test disc with numbered event lines |
| `python -X utf8 tools/debug/scenes.py` | lists the scene numbers for testing |

`tools/debug/scene.lua` makes New Game open any of the 498 scenes or a critic's visit in PCSX-Redux, without changing the
disc; `tools/debug/limits.lua` logs how close a run comes to the game's memory limits.

Disc formats are described in [docs/format.md](docs/format.md), names and terms in [docs/glossary.md](docs/glossary.md).
