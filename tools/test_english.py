"""Tests for the English font, the line wrapping and the executable patch.

    python -X utf8 tools/test_english.py
"""
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402
import entry  # noqa: E402
import font  # noqa: E402
import gfx  # noqa: E402
import pack  # noqa: E402
import script  # noqa: E402
import streets  # noqa: E402
from debug.scenes import scenes  # noqa: E402
from extract import containers, find_image, rows  # noqa: E402
from formats import EXE_HEADER, EXE_LOAD, Cvf, Disc, items, put_items  # noqa: E402

# address ranges asm/text.asm may change
CODE = [(0x158100, 0x158108), (0x158140, 0x158148), (0x1581CC, 0x1581E0), (0x15829C, 0x1582A8), (0x1582C4, 0x1582C8),
        (0x16985C, 0x169D80), (0x16A004, 0x16A018), (0x16A10C, 0x16A110), (0x1BCCA0, 0x1BCCA8),
        # typed names, the bowl counter of the save list, the shop sign, the starting names
        (0x16A174, 0x16A1F8), (0x16A1FC, 0x16A2D0), (0x1767F4, 0x176BB0), (0x177368, 0x17765C),
        (0x15EDE0, 0x15EDE8), (0x150508, 0x150548), (0x19E094, 0x19E0AE),
        # "Japan's best": counter and titles
        (0x16BC10, 0x16BC14), (0x16BCB0, 0x16BCB4), (0x16BCC8, 0x16BCCC), (0x16BCFC, 0x16BD00),
        (0x16BD64, 0x16BD68), (0x171B58, 0x171B88), (0x19E3C8, 0x19E6C8)]


class English(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.disc, cls.glyphs = Disc(find_image()), font.load()

    def test_codes_are_distinct_and_valid(self):
        codes = [font.code(c) for c in self.glyphs]
        self.assertEqual(len(set(codes)), len(self.glyphs))
        self.assertNotIn(0x7F, [c & 255 for c in codes])
        self.assertEqual(font.code(" "), 0x8540)  # CODE_SPACE in asm/text.asm

    def test_font_cells(self):
        old = Cvf(self.disc.read("RAHMEN/KITCHEN.CVF"))[0]
        new = font.patch(old, self.glyphs)
        a, b = (font.cell_index(c) * font.CELL for c in (0x8540, 0x8640))
        self.assertEqual((old[:a], old[b:]), (new[:a], new[b:]))
        self.assertFalse(any(any(px[font.HEIGHT]) for px, _ in self.glyphs.values()))

    def test_pack(self):
        self.assertEqual(pack.encode("Hi\nラ—"), b"Hi\r\n\x83\x89" + font.code("—").to_bytes(2, "big"))
        texts = ["The old man set off to find the ramen man.\nThe man was there!", "What?@?Yes@?No — the end", "ラーメン the"] * 3
        pieces = pack.choose(texts)
        self.assertTrue(pieces and len(pieces) <= pack.COUNT and sum(map(len, pieces)) <= pack.ROOM)
        for t in texts:
            self.assertEqual(pack.decode(pack.encode(t, pieces), pieces), t)
            self.assertLessEqual(len(pack.encode(t, pieces)), len(pack.encode(t)))

    def test_wrap(self):
        lines = script.wrap("one two three four five six seven eight nine ten eleven twelve\nend", self.glyphs, 100)
        self.assertTrue(all(font.width(s, self.glyphs) <= 100 for s in lines))
        self.assertEqual(" ".join(lines).split()[-1], "end")
        self.assertEqual(lines[-1], "end")

    def test_balloon_limits(self):
        for text in ("\n".join("abcdefg"), "W" * 60, "Q@?a@?b@?c@?d"):
            with self.assertRaises(ValueError):
                script.balloon("X", text, self.glyphs)

    def test_wrap_leaves_no_word_alone(self):
        text = "That's it! Jin should have the very first bowl."
        self.assertEqual(len(script.fill(text, self.glyphs, script.BOX)), len(script.wrap(text, self.glyphs, script.BOX)))
        self.assertGreater(len(script.wrap(text, self.glyphs, script.BOX)[-1].split()), 1)

    def test_blackboard_limits(self):
        for key, text in (("ITEM.196ea4.name", "W" * 20), ("ITEM.198a24.name", "Wood Ear Mushrooms"), ("ITEM.1.desc", "a\nb\nc\nd"), ("ITEM.1.desc", "a\nb\n" + "m" * 14)):
            with self.assertRaises(ValueError):
                script.board(key, text, self.glyphs)

    def test_items_stay_in_their_fields(self):
        exe = self.disc.read("RAHMEN/SLPS_024.15")
        a = items(exe)[3][0]
        new = put_items(exe, {a: {"name": b"n" * 17, "desc": b"d" * 61}})
        p = a - EXE_LOAD + EXE_HEADER
        self.assertEqual((new[:p], new[p:p + 80], new[p + 80:]), (exe[:p], b"n" * 17 + b"\0" + b"d" * 61 + b"\0", exe[p + 80:]))
        for field, n in (("name", 18), ("desc", 62)):
            with self.assertRaises(ValueError):
                put_items(exe, {a: {field: b"x" * n}})

    def test_script_builds(self):
        jp = {r["id"]: r["jp"] for f in rows(self.disc).values() for r in f}
        script.changes(self.glyphs, jp)
        some = next(iter(script.read()))
        for wrong in ({}, {**jp, some: "a@?b"}):
            with self.assertRaises(ValueError):
                script.changes(self.glyphs, wrong)

    def test_scene_numbers_cover_every_event_program(self):
        boxes = containers(self.disc)
        every = {(f, k, p.name) for f, rps in boxes.items() if f != "MAIN" for k, p in enumerate(rps.programs)}
        listed = scenes(boxes)
        self.assertEqual((len(listed), len(set(listed))), (498, 498))
        self.assertEqual(every - set(listed), {("EV16", 1, "sc190_01")})  # a cut scene: the game never names it

    def test_code_patch_stays_in_its_ranges(self):
        build.BUILD.mkdir(exist_ok=True)
        old = self.disc.read("RAHMEN/SLPS_024.15")
        new = build.patch_exe(old, self.glyphs, (), [8] * 95, b"\1" * 768)
        self.assertEqual(len(old), len(new))
        for i in range(len(old)):
            if old[i] != new[i]:
                a = i - EXE_HEADER + EXE_LOAD
                self.assertTrue(any(s <= a < e for s, e in CODE), hex(a))

    def test_entry_words(self):
        for rows_, room in ((entry.RAMEN_WORDS, 12), (entry.SHOP_WORDS, 8)):
            sheet, lengths = entry.words(rows_, self.glyphs)
            self.assertEqual(len(lengths), 35)
            self.assertLessEqual(max(lengths), room)
            for line in sheet.split(b"\r\n"):
                self.assertEqual(len(line), 2 * entry.COLUMNS * entry.SLOT)
        with self.assertRaises(ValueError):
            entry.words((("Mississippi",) * 6,), self.glyphs)

    def test_entry_programs(self):
        rps = containers(self.disc)["MAIN"]
        old = {i: rps.programs[i] for i in (entry.NAMEENTRY, entry.DATA, entry.ENTERSHOPNAME)}
        entry.patch(rps, self.glyphs)
        for i, p in old.items():
            new = rps.programs[i]
            self.assertEqual(len(new.data), len(p.data))
            gone = {entry.NAMEENTRY: 12, entry.DATA: 0, entry.ENTERSHOPNAME: 8}[i]
            self.assertEqual(len(new.relocs), len(p.relocs) - gone)
            self.assertLessEqual(set(new.relocs), set(p.relocs))
        with self.assertRaises(ValueError):  # a second pass finds other bytes
            entry.patch(rps, self.glyphs)

    def test_pictures_keep_their_shape(self):
        cvf = Cvf(self.disc.read("RAHMEN/KITCHEN.CVF"))
        new, titles = gfx.build(cvf, self.glyphs)
        self.assertEqual(len(titles), 48 * 16)
        for i, data in new.items():
            self.assertEqual(len(data), len(cvf[i]))
            self.assertNotEqual(data, cvf[i])
            if i not in (3, 4, 28):  # header, palette and position stay; no colour the picture did not have
                a, b = gfx.Picture(cvf[i]), gfx.Picture(data)
                self.assertEqual(cvf[i][:a.at], data[:a.at])
                if a.mode == 1:
                    self.assertLessEqual(set(b.px), set(a.px))

    def test_name_pieces_touch(self):
        cvf = Cvf(self.disc.read("RAHMEN/KITCHEN.CVF"))
        old, new = cvf[4], gfx.build(cvf, self.glyphs)[0][4]
        kanban = next(p for p in containers(self.disc)["MAIN"].programs if p.name == "kanban")
        for count, sprite in enumerate(struct.unpack_from("<8I", kanban.data, 0x1EC), 1):
            first = sprite & 0x7FF
            self.assertEqual(sprite >> 11, count)
            pieces = [struct.unpack_from("<hhHH", new, (first + k) * 8) for k in range(count)]
            self.assertEqual([p[2] for p in pieces], list(range(323, 323 + count)))
            self.assertEqual([p[0] for p in pieces], [96 - 12 * count + 24 * k for k in range(count)])
            for k in range(count):
                at = (first + k) * 8
                self.assertEqual(old[at + 2:at + 8], new[at + 2:at + 8])

    def test_shop_signs_change_only_their_places(self):
        cvf = Cvf(self.disc.read("RAHMEN/EV_BG.CVF"))
        for i, data in gfx.build_scenes(cvf, self.glyphs).items():
            a, b = gfx.Picture(cvf[i]), gfx.Picture(data)
            self.assertEqual((len(data), data[:a.at]), (len(cvf[i]), cvf[i][:a.at]))
            self.assertLessEqual(set(b.px), set(a.px))
            places = [box for sign in gfx.SHOPS[i] for box in (sign[0], sign[3]) if box]
            for k, (old, new) in enumerate(zip(a.px, b.px)):
                if old != new:
                    y, x = divmod(k, a.w)
                    self.assertTrue(any(l <= x < l + w and t <= y < t + h for l, t, w, h in places), (i, x, y))

    def test_street_signs_change_only_their_places(self):
        cvf = Cvf(self.disc.read("RAHMEN/TOWN_DAT.CVF"))
        done = streets.build(cvf, self.glyphs)
        self.assertEqual(len(done), 3 * len(streets.SIGNS))
        for i, data in done.items():
            a, b = gfx.Picture(cvf[i]), gfx.Picture(data)
            self.assertEqual((len(data), data[:a.at]), (len(cvf[i]), cvf[i][:a.at]))
            free = bytearray(a.w * a.h)
            for sign in streets.at_hour(i // streets.ENTRIES, i % streets.ENTRIES - 14):
                for x, y, w, h in (sign[:4], *sign[7:]):
                    for row in range(y, y + h):
                        free[row * a.w + x:row * a.w + x + w] = bytes([1]) * w
            self.assertTrue(all(f or old == new for f, old, new in zip(free, a.px, b.px)), i)

    def test_brush_titles_lie_in_their_pages(self):
        titles = gfx.build(Cvf(self.disc.read("RAHMEN/KITCHEN.CVF")), self.glyphs)[1]
        for k in range(48):
            u, v, w, h, x, y, page, _ = struct.unpack_from("<8h", titles, k * 16)
            if w:
                self.assertIn(page, (141, 142, 143))
                self.assertLessEqual(max(u + w, v + h), 256)
                self.assertTrue(0 <= x - w / 2 and x + w / 2 <= 320 and 0 <= y - h / 2 and y + h / 2 <= 240)

    def test_sign_font_uses_only_empty_glyphs(self):
        cvf = Cvf(self.disc.read("RAHMEN/FC_24_16.CVF"))
        blocks, widths = entry.sign_font(cvf)
        self.assertEqual((len(widths), {w % 4 for w in widths}), (95, {0}))
        self.assertTrue(all(0 < w <= 24 for w in widths))
        for i, new in blocks.items():
            for k in range(10):
                old = cvf[i][k * 288:][:288]
                self.assertTrue(not any(old) or old == new[k * 288:][:288])


if __name__ == "__main__":
    unittest.main()
