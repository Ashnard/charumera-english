"""BPS patches for the disc image (needs numpy).

    python -X utf8 tools/patch.py make ORIGINAL BUILT OUT.bps
    python -X utf8 tools/patch.py apply ORIGINAL PATCH OUT

A patch holds none of the original's data: what did not change is read from the player's image in place, moved data
is copied from it, and only new bytes are stored. `make` checks that, applies its own patch and compares the result.
"""
import sys
import zlib
from pathlib import Path

import numpy as np

K = 32  # any moved run of 2 * K bytes holds one aligned K-byte block of the original, which the index finds
FILL = 8  # a run of one byte this long is written as a fill
MIX = np.array([0x9E3779B97F4A7C15, 0xC2B2AE3D27D4EB4F, 0x165667B19E3779F9, 0x27D4EB2F165667C5], np.uint64)


def number(n):
    out = bytearray()
    while True:
        low, n = n & 0x7F, n >> 7
        if not n:
            out.append(0x80 | low)
            return bytes(out)
        out.append(low)
        n -= 1


def read_number(data, i):
    n, shift = 0, 1
    while True:
        x = data[i]
        i += 1
        n += (x & 0x7F) * shift
        if x & 0x80:
            return n, i
        shift <<= 7
        n += shift


def signed(n):
    return number(n << 1 if n >= 0 else -n << 1 | 1)


class Index:
    """Finds K-byte blocks of the original."""

    def __init__(self, data):
        self.data = data
        words = np.frombuffer(data, "<u8", len(data) // K * 4).reshape(-1, 4)
        hashes = self.mix(words)
        varied = (words != (words[:, :1] & np.uint64(255)) * np.uint64(0x0101010101010101)).any(1)  # not one byte repeated
        self.where = np.flatnonzero(varied)
        order = np.argsort(hashes[self.where], kind="stable")
        self.where, self.hashes = self.where[order], hashes[self.where][order]

    @staticmethod
    def mix(words):
        with np.errstate(over="ignore"):
            h = (words * MIX).sum(1, dtype=np.uint64)
            return (h ^ (h >> np.uint64(31))) * MIX[0]

    def find(self, piece):
        """(position in piece, offset in the original) of the blocks in piece, in order."""
        if len(piece) < K:
            return []
        rows = np.lib.stride_tricks.sliding_window_view(np.frombuffer(piece, np.uint8), K)
        hashes = self.mix(np.ascontiguousarray(rows).view("<u8").reshape(-1, 4))
        at = np.minimum(np.searchsorted(self.hashes, hashes), len(self.hashes) - 1)
        hits = np.flatnonzero(self.hashes[at] == hashes)
        found = ((int(p), int(self.where[at[p]]) * K) for p in hits)
        return [(p, o) for p, o in found if self.data[o:o + K] == piece[p:p + K]]


def changed(old, new):
    """Runs of bytes that differ, joined across gaps of under 8 equal bytes."""
    where = np.flatnonzero(np.frombuffer(old, np.uint8) != np.frombuffer(new, np.uint8))
    if not len(where):
        return []
    cut = np.flatnonzero(np.diff(where) > 8)
    return list(zip(where[np.r_[0, cut + 1]].tolist(), (where[np.r_[cut, len(where) - 1]] + 1).tolist()))


def make(old, new):
    assert len(old) == len(new), "the two images differ in size"
    index = Index(old)
    out = bytearray(b"BPS1" + number(len(old)) + number(len(new)) + number(0))
    literals, copied, filled = [], 0, 0

    def store(a, b):
        nonlocal copied, filled
        while a < b:  # fills are copied from the byte just written
            fill = a
            while fill < b:
                end = fill + 1
                while end < b and new[end] == new[fill]:
                    end += 1
                if end - fill >= FILL:
                    break
                fill = end
            else:
                end = fill
            head = min(fill + 1, b) if end > fill else b
            out.extend(number((head - a - 1) << 2 | 1) + new[a:head])
            literals.append((a, head))
            if end > head:
                out.extend(number((end - head - 1) << 2 | 3) + signed(head - 1 - store.fill))
                store.fill = end - 1
                filled += end - head
            a = max(head, end)

    store.fill = source = done = 0
    for a, b in changed(old, new):
        if a > done:
            out += number((a - done - 1) << 2)
        i = a
        for p, o in index.find(new[a:b]):
            p += a
            if p < i:
                continue
            while p > i and o and old[o - 1] == new[p - 1]:
                p, o = p - 1, o - 1
            n = K
            while p + n < b and o + n < len(old) and old[o + n] == new[p + n]:
                n += 1
            store(i, p)
            out += number((n - 1) << 2 | 2) + signed(o - source)
            source, i, copied = o + n, p + n, copied + n
        store(i, b)
        done = b
    if done < len(new):
        out += number((len(new) - done - 1) << 2)
    leaked = sum(len(index.find(new[a:b])) for a, b in literals)
    assert not leaked, f"{leaked} pieces of the original would be stored in the patch"
    out += zlib.crc32(old).to_bytes(4, "little") + zlib.crc32(new).to_bytes(4, "little")
    out += zlib.crc32(out).to_bytes(4, "little")
    print(f"new bytes {sum(b - a for a, b in literals)}, moved {copied}, fills {filled}")
    return bytes(out)


def apply(old, patch):
    assert patch[:4] == b"BPS1" and zlib.crc32(patch[:-4]) == int.from_bytes(patch[-4:], "little"), "damaged patch"
    assert zlib.crc32(old) == int.from_bytes(patch[-12:-8], "little"), "this is not the image the patch is for"
    _, i = read_number(patch, 4)
    size, i = read_number(patch, i)
    skip, i = read_number(patch, i)
    i += skip
    out, source, target = bytearray(), 0, 0
    while i < len(patch) - 12:
        word, i = read_number(patch, i)
        kind, n = word & 3, (word >> 2) + 1
        if kind == 0:
            out += old[len(out):len(out) + n]
        elif kind == 1:
            out += patch[i:i + n]
            i += n
        else:
            step, i = read_number(patch, i)
            step = -(step >> 1) if step & 1 else step >> 1
            if kind == 2:
                source += step
                out += old[source:source + n]
                source += n
            else:
                target += step
                unit = bytes(out[target:])
                out += (unit * (n // len(unit) + 1))[:n]
                target += n
    assert len(out) == size and zlib.crc32(out) == int.from_bytes(patch[-8:-4], "little"), "wrong result"
    return bytes(out)


def main(command, original, other, out):
    old, data = Path(original).read_bytes(), Path(other).read_bytes()
    if command == "make":
        patch = make(old, data)
        assert apply(old, patch) == data, "the patch does not rebuild the image"
        Path(out).write_bytes(patch)
        print(f"{out}: {len(patch)} bytes, applied and compared")
    elif command == "apply":
        Path(out).write_bytes(apply(old, data))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(*sys.argv[1:]) if len(sys.argv) == 5 else sys.exit(__doc__)
