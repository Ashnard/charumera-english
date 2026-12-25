"""Charumera disc formats: raw image reading, CVF archives, RPS script containers, PL programs, EXE item table.

See docs/format.md for the layouts.
"""
import struct

SECTOR, DATA_OFF, DATA_LEN = 2352, 24, 2048

# Characters the developers added at unused Shift-JIS codes. Identified from the glyphs and their context. 84D0 (only in
# the kanji name-entry list) is a guess.
CUSTOM = {0x8397: "ゔ", 0x84CD: "贅", 0x84CE: "丼", 0x84CF: "拉", 0x84D0: "炒", 0x84D1: "蠣",
          0x84D2: "澤", 0x84D3: "眞"}


def decode(b):
    out, i = [], 0
    while i < len(b):
        n = 2 if b[i] >= 0x81 else 1
        c = b[i:i + n]
        out.append(CUSTOM.get(int.from_bytes(c, "big")) or c.decode("cp932"))
        i += n
    return "".join(out)


def encode(s):
    back = {v: k.to_bytes(2, "big") for k, v in CUSTOM.items()}
    return b"".join(back.get(c) or c.encode("cp932") for c in s)


class Disc:
    """Read-only view of the files in a MODE2/2352 image."""

    def __init__(self, path):
        self.f = open(path, "rb")
        self.files = {}
        root = self._user(16)[156:190]
        self._walk(struct.unpack_from("<I", root, 2)[0], struct.unpack_from("<I", root, 10)[0], "")

    def _user(self, lba):
        self.f.seek(lba * SECTOR + DATA_OFF)
        return self.f.read(DATA_LEN)

    def _read(self, lba, size):
        return b"".join(self._user(lba + i) for i in range((size + DATA_LEN - 1) // DATA_LEN))[:size]

    def _walk(self, lba, size, prefix):
        d, p = self._read(lba, size), 0
        while p < len(d):
            n = d[p]
            if not n:  # records never cross a sector
                p = (p // DATA_LEN + 1) * DATA_LEN
                continue
            r, p = d[p:p + n], p + n
            start, length = struct.unpack_from("<I", r, 2)[0], struct.unpack_from("<I", r, 10)[0]
            name = r[33:33 + r[32]]
            if name in (b"\0", b"\1"):
                continue
            name = prefix + name.decode("ascii").split(";")[0]
            if r[25] & 2:
                self._walk(start, length, name + "/")
            else:
                self.files[name] = (start, length)

    def read(self, name):
        return self._read(*self.files[name])


class Cvf:
    """Sector archive: u32 LE entries, start_sector << 8 | sector_count, then raw data."""

    def __init__(self, data):
        self.data = data
        self.table = []
        first = min(v >> 8 for v in struct.unpack_from("<4I", data) if v & 255)
        for (v,) in struct.iter_unpack("<I", data[:first * DATA_LEN]):
            self.table.append((v >> 8, v & 255))
        while self.table and self.table[-1] == (0, 0):
            self.table.pop()
        self.first = first

    def __len__(self):
        return len(self.table)

    def __getitem__(self, i):
        start, count = self.table[i]
        return self.data[start * DATA_LEN:(start + count) * DATA_LEN]

    def build(self, changes):
        """Rebuild with {index: bytes}. Entries keep their order; later ones move when a size changes."""
        head, body, pos = bytearray(self.first * DATA_LEN), [], self.first
        for i, (start, count) in enumerate(self.table):
            if count == 0:
                struct.pack_into("<I", head, i * 4, start << 8 if not changes else pos << 8)
                continue
            e = changes.get(i, self[i])
            e += bytes(-len(e) % DATA_LEN)
            n = len(e) // DATA_LEN
            if n > 255:
                raise ValueError(f"CVF entry {i}: {n} sectors, the count field holds 255")
            struct.pack_into("<I", head, i * 4, pos << 8 | n)
            body.append(e)
            pos += n
        used = max(s + c for s, c in self.table)
        return bytes(head) + b"".join(body) + self.data[used * DATA_LEN:]


class Program:
    """One PL module. Header words 1-11 are halfword offsets; pointers in it are 32-bit halfword offsets."""

    def __init__(self, data):
        self.data = data
        h = struct.unpack_from("<12I", data)
        if h[0] != 0x041A4C50:
            raise ValueError("not a PL program")
        self.off = [x * 2 for x in h]
        self.name = data[self.off[1]:data.index(b"\0", self.off[1])].decode("ascii")
        self.pool = self.off[10]
        self.pool_end = self.off[6]
        n = (self.off[1] - self.off[8]) // 2
        # the list holds halfword offsets of the pointers and is padded with zeros
        self.relocs = [x * 2 for x in struct.unpack_from(f"<{n}H", data, self.off[8]) if x]

    def pointers(self):
        """{string offset: [pointer offsets]} for pointers into the string pool."""
        out = {}
        for r in self.relocs:
            t = struct.unpack_from("<I", self.data, r)[0] * 2
            if self.pool <= t < self.pool_end:
                out.setdefault(t, []).append(r)
        return out

    def strings(self):
        """{offset: bytes} for every referenced string."""
        return {t: self.data[t:self.data.index(b"\0", t)] for t in sorted(self.pointers())}

    def replace(self, changes):
        """New program bytes with {offset: bytes} replaced. Strings refill the pool; what no longer fits goes
        after the program's last byte, so nothing else in the module moves."""
        if not changes:
            return self.data
        strings, refs = self.strings(), self.pointers()
        out = bytearray(self.data)
        out[self.pool:self.pool_end] = bytes(self.pool_end - self.pool)
        pos, tail, placed = self.pool, bytearray(), {}
        for t in sorted(strings, key=lambda t: -len(changes.get(t, strings[t]))):
            s = changes.get(t, strings[t])
            if s not in placed:
                b = s + b"\0" + bytes((len(s) + 1) % 2)
                if pos + len(b) <= self.pool_end:
                    out[pos:pos + len(b)] = b
                    placed[s], pos = pos, pos + len(b)
                else:
                    placed[s] = len(self.data) + len(tail)
                    tail += b
            for r in refs[t]:
                struct.pack_into("<I", out, r, placed[s] // 2)
        out += tail
        return bytes(out + bytes(-len(out) % 4))


class Rps:
    """Script container: 'RP' magic, program count, one word, then program offsets in halfwords."""

    def __init__(self, data):
        self.data = data
        magic, self.count, self.word = struct.unpack_from("<3I", data)
        if magic != 0x041A5052:
            raise ValueError("not an RPS container")
        self.offsets = [x * 2 for x in struct.unpack_from(f"<{self.count}I", data, 12)]
        ends = self.offsets[1:] + [None]
        self.raw = [data[a:b] for a, b in zip(self.offsets, ends)]
        # the last program of an event file is followed by sector padding
        last = Program(self.raw[-1])
        self.pad = len(last.data) - (last.off[5] + 8)
        self.programs = [Program(r) for r in self.raw]

    def build(self, changes):
        """Rebuild with {program index: {string offset: bytes}}. Unchanged input gives identical bytes."""
        if not any(changes.values()):
            return self.data
        out = bytearray(self.data[:self.offsets[0]])
        for i, p in enumerate(self.programs):
            struct.pack_into("<I", out, 12 + i * 4, len(out) // 2)
            if i == self.count - 1 and self.pad > 0 and not any(p.data[-self.pad:]):
                p = Program(p.data[:len(p.data) - self.pad])
            out += p.replace(changes.get(i, {}))
        return bytes(out)


ITEM_BASE, ITEM_SIZE, ITEM_NAME, ITEM_DESC = 0x196EA4, 0x58, 16, 60
EXE_LOAD, EXE_HEADER = 0x150000, 0x800


def items(exe):
    """[(address, name bytes, description bytes)] from the fixed-width item table in the EXE."""
    out, a = [], ITEM_BASE
    while True:
        p = a - EXE_LOAD + EXE_HEADER
        name, desc = exe[p:p + ITEM_NAME], exe[p + 18:p + 18 + ITEM_DESC]
        try:
            ok = exe[p + ITEM_NAME] == 0 and len(name.decode("cp932")) == 8 and len(desc.decode("cp932")) == 30
        except UnicodeDecodeError:
            ok = False
        if not ok:
            return out
        out.append((a, name, desc))
        a += ITEM_SIZE


def put_items(exe, changes):
    """The EXE with {address: {"name" or "desc": bytes}} written into the item table."""
    out = bytearray(exe)
    for a, fields in changes.items():
        for field, text in fields.items():
            at, size = (0, 18) if field == "name" else (18, 62)  # both end in two zero bytes in the original
            if len(text) >= size:
                raise ValueError(f"ITEM.{a:06x}.{field}: {len(text)} bytes, room for {size - 1}")
            p = a - EXE_LOAD + EXE_HEADER + at
            out[p:p + size] = text.ljust(size, b"\0")
    return bytes(out)
