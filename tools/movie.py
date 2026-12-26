"""PlayStation movie frames (STR, bitstream version 3): take apart, change and pack again.

Only the 16x16 blocks that a change touches are encoded again; the others keep their numbers, so they look as before.
"""
import os
import struct
from concurrent.futures import ProcessPoolExecutor

import numpy as np

SECTOR, DATA = 2336, 2016  # sector without sync and header; frame bytes in it, after 8 + 32 bytes of headers
WIDE, TALL = 320, 240

# MPEG-1 run/level codes: (code, length) for level 1, 2, ... of each run
AC = {
    0: "3.2 4.4 5.5 6.7 26.8 21.8 a.10 1d.12 18.12 13.12 10.12 1a.13 19.13 18.13 17.13 1f.14 1e.14 1d.14 1c.14 1b.14 1a.14 "
       "19.14 18.14 17.14 16.14 15.14 14.14 13.14 12.14 11.14 10.14 18.15 17.15 16.15 15.15 14.15 13.15 12.15 11.15 10.15",
    1: "3.3 6.6 25.8 c.10 1b.12 16.13 15.13 1f.15 1e.15 1d.15 1c.15 1b.15 1a.15 19.15 13.16 12.16 11.16 10.16",
    2: "5.4 4.7 b.10 14.12 14.13", 3: "7.5 24.8 1c.12 13.13", 4: "6.5 f.10 12.12", 5: "7.6 9.10 12.13", 6: "5.6 1e.12 14.16",
    7: "4.6 15.12", 8: "7.7 11.12", 9: "5.7 11.13", 10: "27.8 10.13", 11: "23.8 1a.16", 12: "22.8 19.16", 13: "20.8 18.16",
    14: "e.10 17.16", 15: "d.10 16.16", 16: "8.10 15.16", 17: "1f.12", 18: "1a.12", 19: "19.12", 20: "17.12", 21: "16.12",
    22: "1f.13", 23: "1e.13", 24: "1d.13", 25: "1c.13", 26: "1b.13", 27: "1f.16", 28: "1e.16", 29: "1d.16", 30: "1c.16", 31: "1b.16"}
CODES = {}
for _run, _codes in AC.items():
    for _level, _c in enumerate(_codes.split(), 1):
        _v, _n = _c.split(".")
        CODES[_run, _level] = f"{int(_v, 16):0{int(_n)}b}"
READ = {c: k for k, c in CODES.items()}
ESCAPE, END = "000001", "10"
LUMA = ("100", "00", "01", "101", "110", "1110", "11110", "111110", "1111110")
CHROMA = ("00", "01", "10", "110", "1110", "11110", "111110", "1111110", "11111110")
LUMA_READ, CHROMA_READ = ({c: n for n, c in enumerate(t)} for t in (LUMA, CHROMA))

ZIGZAG = (0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5, 12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6, 7, 14, 21, 28, 35,
          42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51, 58, 59, 52, 45, 38, 31, 39, 46, 53, 60, 61, 54, 47, 55, 62, 63)
QUANT = np.array((2, 16, 19, 22, 26, 27, 29, 34, 16, 16, 22, 24, 27, 29, 34, 37, 19, 22, 26, 27, 29, 34, 34, 38, 22, 22, 26, 27, 29, 34,
                  37, 40, 22, 26, 27, 29, 32, 35, 40, 48, 26, 27, 29, 32, 35, 40, 48, 58, 26, 27, 29, 34, 38, 46, 56, 69, 27, 29, 35, 38,
                  46, 56, 69, 83), float)
DCT = np.array([[(0.5 if u else 0.125 ** 0.5) * np.cos((2 * x + 1) * u * np.pi / 16) for x in range(8)] for u in range(8)])


def unpack(data):
    """Frame bytes -> (scale, blocks, bits after the last block). A block is [DC, (run, level), ...]; six to each 16x16:
    Cr, Cb and four of brightness, going down the picture first."""
    _, magic, scale, version = struct.unpack_from("<4H", data)
    if magic != 0x3800 or version != 3:
        raise ValueError("not a version 3 movie frame")
    body = data[8:len(data) & ~1]
    bits = "".join(f"{w:016b}" for w in struct.unpack(f"<{len(body) // 2}H", body))
    at, blocks, before = 0, [], [0, 0, 0]

    def code(table):
        nonlocal at
        n = at + 1
        while bits[at:n] not in table:
            n += 1
            if n - at > 17:
                raise ValueError(f"unknown code at bit {at}")
        c, at = bits[at:n], n
        return table[c]

    signs = READ | {ESCAPE: None, END: 0}
    for k in range(WIDE // 16 * TALL // 16 * 6):
        which = min(k % 6, 2)
        size, delta = code(LUMA_READ if which == 2 else CHROMA_READ), 0
        if size:
            v = int(bits[at:at + size], 2)
            at += size
            delta = v if v >> size - 1 else v - (1 << size) + 1
        before[which] += delta * 4
        block = [before[which]]
        while (c := code(signs)) != 0:
            if c is None:
                run, level = int(bits[at:at + 6], 2), int(bits[at + 6:at + 16], 2)
                at += 16
                block.append((run, level - 1024 if level > 511 else level, True))
            else:
                block.append((c[0], -c[1] if bits[at] == "1" else c[1], False))
                at += 1
        blocks.append(block)
    return scale, blocks, bits[at:]


def pack(scale, blocks, tail="1" * 10):
    """The reverse of unpack."""
    out, before = [], [0, 0, 0]
    for k, (dc, *pairs) in enumerate(blocks):
        which = min(k % 6, 2)
        delta = (dc - before[which]) // 4
        before[which] = dc
        size = abs(delta).bit_length()
        out.append((LUMA if which == 2 else CHROMA)[size])
        if size:
            out.append(f"{delta if delta > 0 else delta + (1 << size) - 1:0{size}b}")
        for run, level, *long in pairs:
            c = CODES.get((run, abs(level)))
            if c is None or any(long):
                out.append(f"{ESCAPE}{run:06b}{level & 1023:010b}")
            else:
                out.append(c + "01"[level < 0])
        out.append(END)
    bits = "".join(out) + tail
    bits += "0" * (-len(bits) % 32)
    words = sum(len(b) + 1 for b in blocks)  # what the decoder chip receives, in half words
    head = struct.pack("<4H", (words + 63) // 64 * 32, 0x3800, scale, 3)
    return head + struct.pack(f"<{len(bits) // 16}H", *(int(bits[i:i + 16], 2) for i in range(0, len(bits), 16)))


def picture(scale, blocks):
    """(brightness 240x320, Cb and Cr 120x160), all around 0."""
    y, cb, cr = np.zeros((TALL, WIDE)), np.zeros((TALL // 2, WIDE // 2)), np.zeros((TALL // 2, WIDE // 2))
    for k, (dc, *pairs) in enumerate(blocks):
        f, at = np.zeros(64), 0
        f[0] = dc * QUANT[0]
        for run, level, *_ in pairs:
            at += run + 1
            f[ZIGZAG[at]] = level * QUANT[ZIGZAG[at]] * scale / 8
        px = DCT.T @ f.reshape(8, 8) @ DCT
        col, row = divmod(k // 6, TALL // 16)
        if k % 6 < 2:
            (cr, cb)[k % 6][row * 8:row * 8 + 8, col * 8:col * 8 + 8] = px
        else:
            i, j = divmod(k % 6 - 2, 2)
            y[row * 16 + i * 8:row * 16 + i * 8 + 8, col * 16 + j * 8:col * 16 + j * 8 + 8] = px
    return y, cb, cr


def block(px, scale, floor=0.5):
    """8x8 pixels -> block. Steps smaller than floor (0.5 = plain rounding) are left out."""
    f = (DCT @ px @ DCT.T).ravel()
    out, run = [int(np.clip(round(f[0] / QUANT[0] / 4), -128, 127)) * 4], 0
    for i in ZIGZAG[1:]:
        v = f[i] / (QUANT[i] * scale / 8)
        level = int(np.clip(np.sign(v) * int(abs(v) + 1 - floor), -511, 511))
        if level:
            out.append((run, level))
            run = 0
        else:
            run += 1
    return out


def change(data, new, touched, room):
    """Frame bytes with the 16x16 blocks (column, row) in touched taken from new = (y, cb, cr), in at most room bytes."""
    scale, blocks, _ = unpack(data)
    for floor in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.2, 1.5, 2.0, 3.0):
        out = list(blocks)
        for col, row in touched:
            k = (col * (TALL // 16) + row) * 6
            out[k] = block(new[2][row * 8:row * 8 + 8, col * 8:col * 8 + 8], scale, floor)
            out[k + 1] = block(new[1][row * 8:row * 8 + 8, col * 8:col * 8 + 8], scale, floor)
            for n in range(4):
                i, j = divmod(n, 2)
                out[k + 2 + n] = block(new[0][row * 16 + i * 8:row * 16 + i * 8 + 8, col * 16 + j * 8:col * 16 + j * 8 + 8], scale, floor)
        packed = pack(scale, out)
        if len(packed) <= room:
            return packed
    raise ValueError(f"frame needs {len(packed)} bytes, has {room}")


def frames(movie):
    """{number: [sector offsets]} of the pictures in a movie of 2336-byte sectors."""
    out = {}
    for at in range(0, len(movie) - SECTOR + 1, SECTOR):
        if movie[at + 2] & 14 == 8 and movie[at + 8:at + 10] == b"\x60\x01":
            out.setdefault(struct.unpack_from("<I", movie, at + 16)[0], []).append(at)
    return out


def get(movie, sectors):
    data = b"".join(movie[at + 40:at + 40 + DATA] for at in sectors)
    return data[:struct.unpack_from("<I", movie, sectors[0] + 20)[0]]


def put(movie, sectors, data):
    """Write a frame into its sectors of a bytearray. The size and the copy of the frame's header change with it."""
    room = data.ljust(len(sectors) * DATA, b"\0")
    for n, at in enumerate(sectors):
        struct.pack_into("<I", movie, at + 20, len(data))
        movie[at + 28:at + 36] = data[:8]
        movie[at + 40:at + 40 + DATA] = room[n * DATA:(n + 1) * DATA]


# The opening ends on the title: from this frame on it comes down, stays and fades out.
FIRST, STILL, LOGO = 1222, 1300, (36, 60, 248, 126)


def spread(mask, n):
    """The mask and n pixels around it."""
    out = mask.copy()
    for _ in range(n):
        grown = out.copy()
        grown[1:] |= out[:-1]
        grown[:-1] |= out[1:]
        grown[:, 1:] |= out[:, :-1]
        grown[:, :-1] |= out[:, 1:]
        out = grown
    return out


def moved(mask, dy):
    out = np.zeros_like(mask)
    h = len(mask)
    out[max(dy, 0):h + min(dy, 0)] = mask[max(-dy, 0):h - max(dy, 0)]
    return out


def sky(plane, hole):
    """The plane with the hole filled from the nearest pixels left and right of it."""
    out = plane.copy()
    for row in np.flatnonzero(hole.any(1)):
        good = np.flatnonzero(~hole[row])
        if len(good) < 8:
            continue
        smooth = np.array([np.median(plane[row, good[max(0, i - 8):i + 9]]) for i in range(len(good))])
        bad = np.flatnonzero(hole[row])
        out[row, bad] = np.interp(bad, good, smooth)
    return out


def halved(a):
    return (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4


def retitle(n, data, room, old, new):
    """Frame n with the lettering new in place of old, both as in frame STILL, or None if the title is not in it."""
    planes = picture(*unpack(data)[:2])
    core, ring = old & ~spread(~old, 2), spread(old, 7) & ~spread(old, 3)
    path = min(0, round((n - 1260) * 2.42 - 39.5))
    light, dy = max((planes[0][moved(core, dy)].mean() - planes[0][moved(ring, dy)].mean(), dy)
                    for dy in range(path - 3, min(path + 3, 0) + 1))
    if light < 2:
        return None
    hole, inside, letters = spread(moved(old, dy), 3), moved(core, dy), moved(new, dy)
    halves = halved(hole.astype(float)) > 0, halved(inside.astype(float)) == 1, halved(letters)
    out = []
    for p, (gap, ink, shape) in zip(planes, ((hole, inside, letters), halves, halves)):
        out.append(sky(p, gap) * (1 - shape) + (np.median(p[ink]) if ink.any() else 0) * shape)
    area = hole | (letters > 0)
    touched = [(c, r) for c in range(WIDE // 16) for r in range(TALL // 16) if area[r * 16:r * 16 + 16, c * 16:c * 16 + 16].any()]
    return change(data, out, touched, room)


def title(movie, logo):
    """The movie with its closing title replaced. logo(size) gives the lettering as an 'L' picture."""
    where = frames(movie)
    old = picture(*unpack(get(movie, where[STILL]))[:2])[0] > 40
    old[LOGO[1] + LOGO[3]:] = False  # lights of the town
    old &= spread(old & ~spread(~old, 2), 3)  # without the stars
    new = np.zeros((TALL, WIDE))
    x, y, w, h = LOGO
    new[y:y + h, x:x + w] = np.asarray(logo((w, h)), float) / 255
    movie = bytearray(movie)
    with ProcessPoolExecutor(min(int(os.environ.get("JOBS", 6)), os.cpu_count() or 1)) as pool:
        jobs = {n: pool.submit(retitle, n, get(movie, where[n]), len(where[n]) * DATA, old, new) for n in where if n >= FIRST}
        for n, job in jobs.items():
            if job.result():
                put(movie, where[n], job.result())
    return bytes(movie)
