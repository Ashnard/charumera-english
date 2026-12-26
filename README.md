# Charumera English translation

An unofficial English fan translation of *Charumera* (チャルメラ), a 1999 PlayStation game about running a ramen stall
(SLPS-02415). It is a patch for your own disc image.

**Version 0.9.2.** The story, menus, pictures, street signs and credits are in English. Nobody has yet played it from beginning to
end, so [reports are welcome](https://github.com/Ashnard/charumera-english/issues).

**[Download the patch](https://github.com/Ashnard/charumera-english/releases)**

| ![Title screen](docs/screenshots/title.png) | ![The old man opens his ramen stall](docs/screenshots/opening.png) | ![A customer asks for help](docs/screenshots/customer.png) |
|---|---|---|
| ![Choosing ingredients in the kitchen](docs/screenshots/kitchen.png) | ![Town map](docs/screenshots/map.png) | ![Pulling the stall through town](docs/screenshots/street.png) |

## Patching

1. Apply `charumera-en-v0.9.2.bps` to `Charumera (Japan).bin` with a BPS patcher such as Flips or Rom Patcher JS. If your copy is
   a CHD, extract it first.
2. Name the result `Charumera (English).bin` and save this beside it as `Charumera (English).cue`:

   ```
   FILE "Charumera (English).bin" BINARY
     TRACK 01 MODE2/2352
       INDEX 01 00:00:00
   ```

3. Open the `.cue` and start the game normally. Memory card saves from the Japanese disc work. Emulator save states do not: they
   bring the Japanese text back.

| | Original | Patched |
|---|---|---|
| Size | 168,866,544 bytes | 168,866,544 bytes |
| CRC32 | `268086db` | `516ba6ea` |
| MD5 | `5fd00dac5b1d64274e99ddf036589cbf` | `b4c16d84537e213677fefdc843807c44` |
| SHA-1 | `dd9dc5cb453ae5f4336e9fcc7977feed55dae552` | `4d210e6ff7d4fdc7174d032dc2fbf2a12664199d` |

## Known issues

- Small print on posters and notices, and a few tiny signs in the opening movie, are still Japanese.
- Some names in the staff credits are guesses, because the characters can be read in more than one way.
- It was tested only in PCSX-Redux with OpenBIOS, not on a real console or in other emulators.

## Changes

- **0.9.2:** corrects about 200 lines after a second review of the whole script and test play of every chapter, and puts more
  background signs into English.
- **0.9.1:** fixes a freeze on the save screen after typing a name for the stall or a ramen.

## Credits and disclaimer

- **Original game:** Victor Interactive Software, Bits Laboratory and Myojo Foods, 1999. *Charumera* belongs to its rights
  holders, who have no part in this project and have not endorsed it. This repository contains no disc image; please use
  your own copy of the game.
- **Translation project:** directed by Ashnard.
- **AI use:** the translation, the redrawn lettering, the code and these documents were made with Claude, an AI assistant from
  Anthropic. The same AI reviewed the script. No fluent speaker has checked it, so expect some mistakes.
- **Tools:** [mkpsxiso](https://github.com/Lameguy64/mkpsxiso), [armips](https://github.com/Kingcom/armips),
  [PCSX-Redux](https://github.com/grumpycoders/pcsx-redux) with its OpenBIOS, and the fan-translation playbook and emulator
  test build by [mtlgames](https://github.com/mtlgames).
- **Licence:** the tools and other original work here are under the [MIT licence](LICENSE), which covers no part of the game.

[How this was made](docs/how-this-was-made.md) describes the whole process and how to build the patch yourself.
