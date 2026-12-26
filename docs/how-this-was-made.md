# How this was made

The patch was built on 24 and 25 December 2026 by Claude, an AI assistant from Anthropic, working in Claude Code. Ashnard
directed it: they set the goals, approved the tone from screenshots of the first event before the rest was translated, and
decided what to work on next. This page describes the process and its limits. The technical details are in
[format.md](format.md).

## 1. Reading the disc

The game keeps its script in its own bytecode programs, 584 of them. The first job was to learn how those programs point to
their text, so that a line could move and grow. As a test, the disc was taken apart and rebuilt without changes, and the result
had to match the original byte for byte. It did, and that is still one of the tests.

## 2. Making room for English

- **Letters.** The game draws every character 12 pixels wide. A small code patch ([text.asm](../asm/text.asm)) adds one-byte
  English letters, each with its own width. The [font](../fonts/dialogue12.txt) was drawn for this patch.
- **Memory.** The script has to fit buffers that cannot grow, so frequent pieces of text are stored as single bytes and
  unpacked while drawing.
- **Names.** The screens for naming the shop and the ramen were changed to take English letters.

A test build with a number in place of each event line showed that the text reached the screen. A debug script that opens any
scene directly made the later checks possible without playing up to each one.

## 3. Translating

About 8,900 lines were translated from the Japanese in story order: the events, the critics, the customers, the ingredients, the
menus and the credits. A [glossary](glossary.md) fixes the names, terms and way of speaking of each character. The build stops
if a line does not fit its box.

There were two full reviews. The first read the English in story order, for continuity and voice. The second read it beside the
Japanese, for errors. Both were done by the same AI that translated it.

## 4. Redrawing the pictures

The logo, menus, ranks, map labels, shop pictures, street signs and the end of the opening movie have English lettering. It is
drawn by code, with the pixel font or with brush strokes defined in [brush.py](../tools/brush.py), on the pictures from the
player's own disc. No image generator was used. In the movie, only the blocks under the title were encoded again.

## 5. Testing

All testing was automatic, in a test build of the PCSX-Redux emulator running without a window. The scripts that drive it come
from the fan-translation playbook by [mtlgames](https://github.com/mtlgames). The AI judged the results from screenshots and logs:

- All 498 scenes were opened directly. Six stop, and one more stops after it has ended. The original disc does the same.
- The save screens were compared with the Japanese ones. Saving, loading and playing on work, also from a Japanese save.
- Scripted random play ran for about 8.5 hours of game time without a crash.
- The sounds were checked for speech by their spectrograms, as the AI cannot listen. No spoken lines were found.
- For version 0.9.2, separate AI reviewers read the whole script beside the Japanese and looked through 2,176 screenshots from
  every scene, and four AI playtesters played with the controller, turn by turn: a new game, the menus and saving, and the
  start of every chapter. Their reports led to about 200 corrected lines and more signs in English. Logging of the lines drawn
  on screen confirmed about 97% of the story text in the scene tour.
- The patch was applied to a clean copy of the disc. The result was identical to the build and started normally. A check for
  original game data stored in the patch found none.

## What has not been done

- Nobody has played the patched game from beginning to end.
- No fluent speaker has checked the translation. Jokes, dialects and rare names are the likeliest places for mistakes.
- It has not been tried on a real console or in other emulators.

## Building it yourself

You need Python 3.10 or later on Windows, and your own disc image.

1. Put `Charumera (Japan).bin` in a folder named `Charumera (Japan)` in this repository.
2. Unpack [mkpsxiso 2.30](https://github.com/Lameguy64/mkpsxiso/releases/tag/v2.30) into `tools/mkpsxiso/` and
   [armips 0.11](https://github.com/Kingcom/armips) into `tools/armips/`.
3. Run `pip install pillow numpy`.

If the build stops because memory is short, set the environment variable `JOBS` to 2; it limits the work done at once on the movie.

| Command | Does |
|---|---|
| `python -X utf8 tools/build.py --english` | builds the English disc into `build/` |
| `python -X utf8 tools/build.py --identity` | rebuilds the disc and compares it with the original |
| `python -X utf8 tools/build.py --marker` | builds a test disc with numbered event lines |
| `python -X utf8 tools/patch.py make ORIGINAL BUILT OUT.bps` | makes the patch and checks it |
| `python -X utf8 tools/patch.py apply ORIGINAL PATCH OUT` | applies a patch |
| `python -X utf8 tools/test_formats.py` | checks the format code against your disc |
| `python -X utf8 tools/test_english.py` | checks the font, line wrapping and code patch |
| `python -X utf8 tools/extract.py` | writes the Japanese script to `work/jp/` |
| `python -X utf8 tools/debug/scenes.py` | lists the scene numbers |

In PCSX-Redux, `tools/debug/scene.lua` makes New Game open any scene, and `tools/debug/limits.lua` logs how close a run comes to
the game's memory limits.
`tools/debug/codecheck.lua` reports any change to the program code in memory. It was added after version 0.9, where typing a
name could overwrite part of the save screen's code.
