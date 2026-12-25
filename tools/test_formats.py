"""Tests against the original disc: exact roundtrips, full text coverage, and safe growth.

    python -X utf8 tools/test_formats.py
"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import movie  # noqa: E402
from extract import containers, find_image, japanese, rows  # noqa: E402
from formats import Cvf, Disc, Rps, decode, encode, items  # noqa: E402

DISC = Disc(find_image())
RPS = containers(DISC)
KANA = re.compile(rb"(?:\x82[\x9f-\xf1]|\x83[\x40-\x96]){3,}")


class Formats(unittest.TestCase):
    def test_cvf_rebuild_is_identical(self):
        for name in DISC.files:
            if name.endswith(".CVF"):
                d = DISC.read(name)
                self.assertTrue(Cvf(d).build({}) == d, name)

    def test_strings_decode_and_encode_exactly(self):
        for name, rps in RPS.items():
            for p in rps.programs:
                for off, s in p.strings().items():
                    self.assertEqual(encode(decode(s)), s, (name, p.name, hex(off)))

    def test_pool_is_fully_referenced(self):
        """Every byte of every string pool belongs to a referenced string or is padding."""
        for name, rps in RPS.items():
            for p in rps.programs:
                left = bytearray(p.data[p.pool:p.pool_end])
                for off, s in p.strings().items():
                    self.assertEqual(p.data[off - 1:off] if off > p.pool else b"\0", b"\0", "pointer into a string")
                    left[off - p.pool:off - p.pool + len(s)] = bytes(len(s))
                self.assertFalse(any(left), (name, p.name))

    def test_no_japanese_outside_the_pools(self):
        for name, rps in RPS.items():
            for p in rps.programs:
                rest = p.data[:p.pool] + b"\0\0" + p.data[p.pool_end:]
                self.assertIsNone(KANA.search(rest), (name, p.name))

    def test_growth_keeps_everything_else(self):
        """Replace all Japanese with longer text: strings read back, code, data and tail stay put."""
        for name, rps in RPS.items():
            changes = {k: {o: s + b" [grown by the test]" for o, s in p.strings().items() if japanese(s)}
                       for k, p in enumerate(rps.programs)}
            new = Rps(rps.build(changes))
            self.assertEqual(new.count, rps.count)
            for k, (a, b) in enumerate(zip(rps.programs, new.programs)):
                self.assertEqual(a.relocs, b.relocs)
                want = {r: changes[k].get(t, a.strings()[t]) for t, rs in a.pointers().items() for r in rs}
                for r, s in want.items():
                    t = int.from_bytes(b.data[r:r + 4], "little") * 2
                    self.assertEqual(b.data[t:b.data.index(b"\0", t)], s, (name, a.name, hex(r)))
                skip = {r + i for r in want for i in range(4)}
                n = a.off[5] + 8
                same = [i for i in range(n) if not a.pool <= i < a.pool_end and i not in skip]
                self.assertTrue(all(a.data[i] == b.data[i] for i in same), (name, a.name))

    def test_item_table(self):
        exe = DISC.read("RAHMEN/SLPS_024.15")
        t = items(exe)
        self.assertEqual(t[0][1].decode("cp932").strip("\u3000"), "普通のドンブリ")
        self.assertEqual(len(t), 159)

    def test_movie_frames_pack_back_exactly(self):
        # dumpsxiso's sectors: without the 16 bytes of sync and header
        lba, size = DISC.files["RAHMEN/OP15S37P.STR"]
        DISC.f.seek(lba * 2352)
        raw = DISC.f.read(13600 * 2352)
        opening = b"".join(raw[i + 16:i + 2352] for i in range(0, len(raw), 2352))
        where = movie.frames(opening)
        self.assertEqual(len(where), 1360)
        for n in range(1, 1361, 40):
            data = movie.get(opening, where[n])
            scale, blocks, tail = movie.unpack(data)
            self.assertEqual(movie.pack(scale, blocks, tail), data, n)
            again = movie.change(data, movie.picture(scale, blocks), [(5, 5), (0, 14)], len(data))
            self.assertEqual(movie.unpack(again)[:2], (scale, blocks), n)

    def test_ids_are_unique(self):
        ids = [x["id"] for r in rows(DISC).values() for x in r]
        self.assertEqual(len(ids), len(set(ids)))


if __name__ == "__main__":
    unittest.main()
