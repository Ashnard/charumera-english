"""Packs the English text: bytes 0xA0-0xDF stand for frequent pieces of text (decoded by next_code in asm/text.asm)."""
import re
from collections import Counter

import font
from formats import encode as sjis

FIRST, COUNT, ROOM = 0xA0, 64, 256
LONGEST = 10


def choose(texts):
    """Up to 64 pieces that save the most bytes, picked one at a time from the words of the script."""
    words = Counter()
    for t in texts:
        words.update(re.findall(r"[ -~]+? |[ -~]+", re.sub(r"[^ -~]|@\?", "\n", t)))
    parts = {w: [w] for w in words}  # what is still unpacked of each word
    gain, inside = Counter(), {}
    for w, n in words.items():
        for p in grams(w):
            inside.setdefault(p, set()).add(w)
    count = lambda p: sum(words[w] * sum(s.count(p) for s in parts[w]) for w in inside[p])
    for p in inside:
        gain[p] = count(p) * (len(p) - 1)
    pieces, room = [], ROOM
    while len(pieces) < COUNT and gain:
        # weigh the saving against the dictionary room a piece takes, so 64 pieces fit
        score = lambda p: gain[p] / max(len(p), room / (COUNT - len(pieces)))
        for p in sorted(gain, key=lambda p: (-score(p), p))[:200]:
            gain[p] = count(p) * (len(p) - 1)  # earlier picks have used up some of these
        best = min(gain, key=lambda p: (-score(p), p))
        saved = gain.pop(best)
        if len(best) > room or saved <= 0:
            if saved <= 0 and max(gain.values(), default=0) <= 0:
                break
            continue
        pieces.append(best)
        room -= len(best)
        for w in inside[best]:
            parts[w] = [s for part in parts[w] for s in part.split(best) if s]
    return pieces


def grams(w):
    return {w[i:i + n] for n in range(2, LONGEST + 1) for i in range(len(w) - n + 1)}


def table(pieces):
    """dict.bin: 64 offsets, then the pieces with bit 7 set on each last letter."""
    offsets, data = bytearray(), bytearray()
    for p in pieces:
        offsets.append(len(data))
        b = bytearray(p.encode("ascii"))
        b[-1] |= 0x80
        data += b
    return bytes(offsets + bytes(COUNT - len(pieces)) + (data or b"\x80"))


def encode(text, pieces=()):
    """Shortest encoding: ASCII as single bytes, pieces as 0xA0-0xDF, everything else as two-byte codes."""
    by_first = {}
    for i, p in enumerate(pieces):
        by_first.setdefault(p[0], []).append((p, bytes([FIRST + i])))
    text = text.replace("\n", "\r\n")
    n = len(text)
    best = [(0, b"", n)] * (n + 1)
    for i in range(n - 1, -1, -1):
        ch = text[i]
        if text.startswith("@?", i):
            options = [(b"@?", i + 2)]
        else:
            options = [(font.code(ch).to_bytes(2, "big") if ch in font.EXTRA else sjis(ch), i + 1)]
            options += [(b, i + len(p)) for p, b in by_first.get(ch, ()) if text.startswith(p, i)]
        best[i] = min((best[j][0] + len(b), b, j) for b, j in options)
    out, i = bytearray(), 0
    while i < n:
        _, b, i = best[i]
        out += b
    return bytes(out)


def decode(data, pieces=()):
    """What next_code reads, for tests."""
    out, i = "", 0
    while i < len(data):
        c = data[i]
        if FIRST <= c < FIRST + COUNT:
            out += pieces[c - FIRST]
        elif c >= 0x81:
            hi = data[i:i + 2]
            extra = {font.code(e): e for e in font.EXTRA}
            out += extra.get(int.from_bytes(hi, "big")) or hi.decode("cp932")
            i += 1
        else:
            out += chr(c)
        i += 1
    return out.replace("\r\n", "\n")
