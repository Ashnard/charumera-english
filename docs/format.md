# Charumera (SLPS-02415) formats

Offsets are from the original disc. "Verified" means a test in `tools/test_formats.py` or a rebuilt disc running in an
emulator confirms it.

## Disc (verified)
One MODE2/2352 track, sha1 `dd9dc5cb453ae5f4336e9fcc7977feed55dae552`. dumpsxiso + mkpsxiso 2.30 rebuild it byte for
byte. Files are opened by name, so they may move.

## CVF archives (verified)
Table of u32 LE entries, `start_sector << 8 | sector_count`, then uncompressed data on 2048-byte sectors. Holds the
28 event scripts (`EVT_DATA`), images as TIM files, fonts and sound.

## RPS script container (verified)
`52 50 1A 04`, u32 program count, one u32 (meaning unknown), then u32 program offsets in halfwords. `RMN_OBJE.RPS` has 85 programs;
each `EVT_DATA` entry is a container too.

## PL program (verified)
`50 4C 1A 04`, then u32 halfword offsets from the program start:

| word | points to |
|---|---|
| 1 | program name, ASCII |
| 2 | bytecode |
| 3, 4, 5 | exported names, variables, imported names |
| 6 | constants |
| 8 | relocation list: u16 halfword offsets of every pointer, zero padded |
| 9 | data |
| 10 | string pool, ends at word 6 |

- Pointers are u32 halfword offsets. The loader turns them into absolute addresses, so a string may sit anywhere in
  the program at an even offset. Longer text goes after the program's last byte.
- Strings are Shift-JIS, NUL terminated, with `0D 0A` line breaks. `40 3F` (`@?`) separates parts of 20 strings in the
  critics' programs. The drawing code reads two bytes at a time, so breaks and separators must start at even offsets.
- Codes `8397` and `84CD`-`84D3` are characters the developers added; see `CUSTOM` in `tools/formats.py`.
- Load buffers are fixed: 0x50000 bytes for `RMN_OBJE.RPS`, 0xE000 for an event file. Event 25 is nearly full.

## Text in the EXE (loaded at 0x150000)
- 159 item records from 0x196EA4, 0x58 bytes each: 16-byte name, two NULs, 60-byte description in rows of 10 cells, two
  NULs, picture number and group. The game reads both as ordinary strings, so English may use 17 and 61 bytes.
- The blackboard shows a name row and three rows of about 118 pixels; toppings (from 0x198A24) have a size tag after 96
  pixels of the name row, and drawn chalk covers the end of the third row.
- 0x150508 memory card title, 0x19E094 default shop title, 0x150040 characters that may not start a line (not text).

## Text drawing (from disassembly)
- `0x158248` draws a string, one u16 at a time. `0x1580A0` places one character and adds the fixed advance at +0x10 of
  the text object. Balloons use 12 pixels per character and size themselves to the text.
- `0x1577A4` finds a character in the glyph cache or loads it. The cache holds 16x16 cells and covers codes up to
  `98xx`. Glyphs come from the BIOS font (`0x178BF4`) unless the font object names its own data.

## English text (this patch)

- The dialogue font is entry 0 of `KITCHEN.CVF`: 72-byte cells, 12x12 at 4bpp with the left pixel in the high half, one
  per Shift-JIS code from 8140 to 9872. The game draws the first 11 rows. Row 85xx is empty in the original and holds
  the English letters.
- ASCII bytes in a string become codes 85xx in the drawing code, each with its own advance. Spaces only move the pen.
  `@?` and CR LF keep their meaning. See `asm/text.asm`.
- Four text objects share the drawing code: 0 item information and save windows, 1 sign and ramen labels and town
  information, 2 balloons and staff roll, 3 name entry and save list. Their glyph limits are four halfwords at 0x1BCCA0
  (originally 96, 96, 128, 160).
- Bytes A0-DF stand for frequent pieces of text, chosen from the script by `tools/pack.py`. Load buffers can't grow:
  the town leaves only 12,944 bytes of heap free (10,128 with this patch's larger glyph arrays).
- A balloon holds 228 pixels by 6 rows. Choices are indented, which costs 24 pixels.

## Scenes
- Scripts run on a stack machine: `0x15A2D0` is its loop, opcode `E4nn` calls EXE routine nn from the table at 0x1968E4.
- Scenes are numbered 0-497 through the event files, though not always in program order. `eventexec` holds the end of
  each file's numbers and every scene's name, loads the file into a 28-sector buffer and runs scenes until one ends
  the chain. `sc190_01` in EV16 has no number: it was cut from the game.
- `event_prog` is a table of entries: 14 scene, area, time; 15 critic; 4 stall; 1, 10, 2 and others for places. 340
  condition records of 32 bytes at EXE 0x19ED9C choose the entry from day, time, money, flags and position.

## Memory
The game's heap runs from 0x10000 to 0x150000 with 16-byte block headers. The largest free block was 305 KB in the
first event and 217 KB in the kitchen menu. The low point is the loading of the town, with 12,944 bytes.

## Names typed by the player

- The shop's name is 8 two-byte codes at 0x1E1268, each ramen's 12 at 0x1E1794 + 42 n (26 bytes of name, 16 of recipe).
  `RMN_OBJE.RPS` programs 24 (ramen) and 38 (shop) are the entry screens, 25 their data: a table of letter sheets of
  5 rows of 20 codes, the frames around cells and words, and the tables between word and column.
- VM natives 0x9C and 0x9D read and write name codes. `asm/text.asm` turns the full-width letters of the sheet into narrow
  ones there and keeps the cursor positions the two programs point at (`tools/entry.py`).
- The kitchen's sign draws the name from `FC_24_16.CVF` (24x24, 4 bits, ten glyphs to an entry, in the order of the BIOS
  font) with natives 0xF0 and 0xF1. Row 85 is empty in the original and holds the letters cut to their width.
  `kanban` has a sprite for each name length, 1 to 8 pieces of 24 pixels (cells 334 to 369 of KITCHEN.CVF 4). The original
  spreads the pieces of short names; tools/gfx.py puts them side by side, as English letters run across them.

## Pictures and sprites (KITCHEN.CVF)

Pictures are TIM files that go to fixed places in VRAM. Sprites are described by pairs of tables:

| Set | Pictures | Cells |
|---|---|---|
| kitchen, saves, staff roll, summit | 3 | 4 |
| title | 15 | 16 |
| town | 28 | 29 |

- Picture, 8 bytes: u16 VRAM x (halfwords), u16 VRAM y, u8 width, u8 height, u8 origin x, u8 origin y.
- Cell, 8 bytes: s16 x, s16 y, u16 picture, u16 attributes: 0x8000/0x4000 flips, 0x2000 half transparent, 0x0C00 blend,
  0x0300 colour depth (4, 8, 16 bits, or the object's), low byte palette n at VRAM x = (n & 0xE0) << 1, y = 480 + (n & 31).
- Sprite number: low 11 bits first cell, the rest the number of cells (0 = the number is a picture).

Files with lettering, redrawn by tools/gfx.py: 2 common, 5 kitchen, 7 ingredients, 13 save and load, 14 night logo, 19 title,
21 summit, 22 brush titles, 26 town map, 33 to 71 (odd) area name plaques, 165 end card.

The brush titles are laid out by a table in the EXE at 0x19E3C8: 6 ranks of 6 pieces, then 6 ranks of 2; each piece is eight
halfwords: u, v, width, height, centre x, centre y, texture page, 0. The last piece of a rank appears first.

EV_BG.CVF: entries 0 to 59 are street foregrounds, 60 to 87 full-screen pictures for scenes (320x240, 8 bits, own palette).
tools/gfx.py letters the shop signs in 61, 66, 68, 71, 72, 74, 76 and 82, and the title cards 73, 84, 86 and 87.
tools/streets.py adds the price tags and menu boards of 63 and 64 and the cloths of 68, 71 and 72.

TOWN_DAT.CVF: 21 streets of 17 entries each.
+0 pieces (u16 VRAM x, y, u8 width, height, x and y offset); +1 cells (s16 x, y, u16 piece, u16 look: bits 8-9 = 1 for
8 bit, low 5 bits = palette row, counted from VRAM line 480); +2 to +4 layouts for pictures 0 to 2 (layers of x, y, cell
in the low 11 bits and count above); +5 to +13 palettes (256 wide, first row at line 481; four for picture 0, three for 1,
two for 2: the hours of the evening); +14 to +16 pictures (1280x256, 8 bits, at VRAM 384,0; their own palette is not used).
The pictures share pieces, but some boards are drawn a few pixels away in the later ones, and closed shops lose their cloths.
tools/streets.py letters the signs. A new texel takes the number that is right in all palettes of its picture. Left in
Japanese: the small print of wall posters, a torn danger notice (streets 18, 20), and the festival stalls and lanterns of
street 2, which no layout shows.

## Sound (RMN_SND0.CVF)

- Entries 0 to 93 are 47 sound banks, each a VAB header and its samples; 94 to 124 are sequences (SEQ) that play them.
- Native 0x1D loads bank n - 1 and 0x1F a sequence. Only `initialize`, `yataimode`, `hyoukamode`, `eventexec` and
  `soundmanage` call it; `soundmanage` takes the street's banks from `mapsound`, by area and time of day.
- Banks 0 to 8 are music and menu sounds, the rest effects and street background. Bank 39, a loop of many voices at once, is
  never loaded. No sample looks like a spoken line. The opening's track is the ending's music with street sounds over it.

## The opening movie (OP15S37P.STR)

1,360 pictures of 320x240 in bitstream version 3, 8 or 9 sectors each, with XA sound between them. Frames 1231 to 1355 show the
title; `tools/movie.py` encodes only the 16x16 blocks under it again. `ENDING.XA` holds one blank picture and the ending's music.
