#!/usr/bin/env python3
"""Tiny Robot Coffee Buddy — v2 entry (make.fun art jam).

A rose-pink tiny robot buddy hugging a red coffee cup with a white heart,
lashes and big sparkly eyes, cream scarf, morning window with sun and two
birds. Procedural PNG, Python standard library only (no PIL in the grader
sandbox): 2x supersampling for tidy edges and a hand-written zlib encoder.

Usage:
    python3 main.py                      -> renders to /output/entry.png
    python3 main.py --out /tmp/x.png     -> render elsewhere (local check)
"""

import math
import os
import struct
import sys
import zlib

SIZE = 1024
SS = 2
OUT = "/output/entry.png"

INK = (46, 46, 46)
PAPER = (255, 255, 255)
BLUSH = (240, 148, 138)
COFFEE = (96, 60, 36)
STEAM = (255, 250, 242)

# Rose-pink morning palette.
BODY = (244, 168, 178)
BODY_DARK = (214, 128, 140)
EDGE = (150, 84, 96)
FACE = (255, 246, 240)
BG_TOP = (255, 232, 226)
BG_BOT = (255, 206, 198)
HALO = (255, 246, 240)
FLOOR = (238, 182, 168)
SCARF = (250, 238, 214)
BULB = (255, 190, 120)
CUP = (224, 84, 48)


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Board:
    """Supersampled RGB canvas with span fillers and a 2x2 box downsample."""

    def __init__(self):
        self.px = bytearray(SIZE * SS * SIZE * SS * 3)

    def span(self, y, x0, x1, col):
        if y < 0 or y >= SIZE * SS:
            return
        x0 = max(0, x0)
        x1 = min(SIZE * SS, x1)
        if x1 <= x0:
            return
        off = (y * SIZE * SS + x0) * 3
        self.px[off:off + 3 * (x1 - x0)] = bytes(col) * (x1 - x0)

    def rect(self, x0, y0, x1, y1, col):
        for y in range(int(y0 * SS), int(y1 * SS)):
            self.span(y, int(x0 * SS), int(x1 * SS), col)

    def disc(self, cx, cy, r, col):
        y0 = int(math.floor((cy - r) * SS))
        y1 = int(math.ceil((cy + r) * SS))
        r2 = r * r
        for y in range(max(0, y0), min(SIZE * SS, y1)):
            dy = (y + 0.5) / SS - cy
            rest = r2 - dy * dy
            if rest <= 0:
                continue
            dx = math.sqrt(rest)
            self.span(y, int(math.floor((cx - dx) * SS)),
                      int(math.ceil((cx + dx) * SS)), col)

    def oval(self, cx, cy, rx, ry, col):
        y0 = int(math.floor((cy - ry) * SS))
        y1 = int(math.ceil((cy + ry) * SS))
        for y in range(max(0, y0), min(SIZE * SS, y1)):
            dy = (y + 0.5) / SS - cy
            t = 1.0 - (dy * dy) / (ry * ry)
            if t <= 0:
                continue
            dx = rx * math.sqrt(t)
            self.span(y, int(math.floor((cx - dx) * SS)),
                      int(math.ceil((cx + dx) * SS)), col)

    def rrect(self, x0, y0, x1, y1, rad, col):
        rad = min(rad, (x1 - x0) / 2.0, (y1 - y0) / 2.0)
        for y in range(int(y0 * SS), int(y1 * SS)):
            cy = (y + 0.5) / SS
            if cy < y0 + rad:
                dy = (y0 + rad) - cy
                dx = math.sqrt(max(0.0, rad * rad - dy * dy))
                a, b = x0 + rad - dx, x1 - rad + dx
            elif cy > y1 - rad:
                dy = cy - (y1 - rad)
                dx = math.sqrt(max(0.0, rad * rad - dy * dy))
                a, b = x0 + rad - dx, x1 - rad + dx
            else:
                a, b = x0, x1
            self.span(y, int(a * SS), int(b * SS), col)

    def poly(self, pts, col):
        if len(pts) < 3:
            return
        y0 = int(max(0, math.floor(min(p[1] for p in pts) * SS)))
        y1 = int(min(SIZE * SS, math.ceil(max(p[1] for p in pts) * SS)))
        n = len(pts)
        for y in range(y0, y1):
            cy = (y + 0.5) / SS
            xs = []
            for i in range(n):
                xa, ya = pts[i]
                xb, yb = pts[(i + 1) % n]
                if (ya <= cy < yb) or (yb <= cy < ya):
                    xs.append(xa + (cy - ya) / (yb - ya) * (xb - xa))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, int(xs[i] * SS), int(xs[i + 1] * SS), col)

    def stroke(self, pts, width, col):
        for (x, y) in pts:
            self.disc(x, y, width / 2.0, col)

    def arc(self, cx, cy, rx, ry, a0, a1, step=4.0):
        pts = []
        a = a0
        while a <= a1:
            t = math.radians(a)
            pts.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
            a += step
        return pts

    def seg(self, x0, y0, x1, y1, width, col):
        dist = math.hypot(x1 - x0, y1 - y0)
        n = max(2, int(dist / 3.0) + 1)
        pts = [(x0 + (x1 - x0) * i / (n - 1), y0 + (y1 - y0) * i / (n - 1))
               for i in range(n)]
        self.stroke(pts, width, col)

    def finish(self):
        out = bytearray(SIZE * SIZE * 3)
        sw = SIZE * SS
        fx = [1.0 - 0.06 * ((x - SIZE / 2.0) / (SIZE / 2.0)) ** 2
              for x in range(SIZE)]
        fy = [1.0 - 0.06 * ((y - SIZE / 2.0) / (SIZE / 2.0)) ** 2
              for y in range(SIZE)]
        for y in range(SIZE):
            sy = y * SS
            for x in range(SIZE):
                sx = x * SS
                i00 = (sy * sw + sx) * 3
                i01 = i00 + 3
                i10 = i00 + sw * 3
                i11 = i10 + 3
                f = fx[x] * fy[y]
                o = (y * SIZE + x) * 3
                for k in range(3):
                    out[o + k] = int(
                        (self.px[i00 + k] + self.px[i01 + k]
                         + self.px[i10 + k] + self.px[i11 + k]) * 0.25 * f)
        return bytes(out)


def _chunk(tag, data):
    blob = struct.pack(">I", len(data)) + tag + data
    return blob + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def save_png(path, rgb):
    raw = b"".join(b"\x00" + rgb[y * SIZE * 3:(y + 1) * SIZE * 3]
                   for y in range(SIZE))
    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr)
           + _chunk(b"IDAT", zlib.compress(raw, 9)) + _chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def heart(b, cx, cy, s, col):
    b.disc(cx - 13 * s, cy - 6 * s, 15 * s, col)
    b.disc(cx + 13 * s, cy - 6 * s, 15 * s, col)
    b.poly([(cx - 26 * s, cy - 2 * s), (cx + 26 * s, cy - 2 * s),
            (cx, cy + 28 * s)], col)


def draw():
    b = Board()

    # --- background: warm vertical gradient + soft halo ------------------
    for y in range(SIZE * SS):
        t = y / (SIZE * SS - 1)
        b.span(y, 0, SIZE * SS, mix(BG_TOP, BG_BOT, t))
    b.disc(512, 545, 385, HALO)

    # --- arched morning window (top-right) + two birds (top-left) --------
    b.rrect(748, 108, 956, 344, 26, (255, 250, 236))
    b.disc(852, 134, 94, (255, 250, 236))
    b.rrect(768, 128, 936, 324, 16, (186, 224, 240))
    b.disc(852, 134, 74, (186, 224, 240))
    b.rect(842, 128, 862, 324, (255, 250, 236))
    b.rect(768, 216, 936, 236, (255, 250, 236))
    b.disc(902, 168, 26, (255, 222, 138))
    for (bx, by, s) in ((150, 150, 1.0), (220, 110, 0.8)):
        b.stroke(b.arc(bx - 12 * s, by, 12 * s, 10 * s, 200, 340), 6, INK)
        b.stroke(b.arc(bx + 12 * s, by, 12 * s, 10 * s, 200, 340), 6, INK)

    # --- floor + grounding shadow ----------------------------------------
    b.rect(0, 862, SIZE, SIZE, FLOOR)
    b.oval(512, 872, 268, 34, mix(FLOOR, (60, 40, 30), 0.35))

    # --- antenna ---------------------------------------------------------
    b.seg(512, 352, 512, 428, 12, EDGE)
    b.disc(512, 332, 26, BULB)
    b.disc(503, 323, 9, PAPER)

    # --- feet ------------------------------------------------------------
    b.oval(438, 806, 52, 28, EDGE)
    b.oval(586, 806, 52, 28, EDGE)
    b.oval(438, 804, 46, 23, BODY_DARK)
    b.oval(586, 804, 46, 23, BODY_DARK)

    # --- body + face panel -----------------------------------------------
    b.rrect(344, 412, 680, 808, 118, EDGE)
    b.rrect(354, 422, 670, 798, 108, BODY)
    b.rrect(392, 462, 632, 664, 62, FACE)

    # --- cream scarf (band + tail) ----------------------------------------
    b.rrect(354, 648, 670, 700, 22, SCARF)
    b.poly([(606, 690), (652, 690), (640, 762), (596, 754)], SCARF)

    # --- arms hugging the cup --------------------------------------------
    b.seg(372, 660, 462, 726, 46, EDGE)
    b.seg(372, 660, 462, 726, 34, BODY)
    b.seg(652, 660, 562, 726, 46, EDGE)
    b.seg(652, 660, 562, 726, 34, BODY)

    # --- face: big sparkly eyes with lashes, smile, blush -----------------
    for ex in (462, 562):
        b.oval(ex, 556, 31, 41, INK)
        b.disc(ex - 10, 540, 11, PAPER)
        b.disc(ex + 9, 570, 5, PAPER)
        for k in range(3):
            a = math.radians(-70 + k * 35)
            b.seg(ex + 26 * math.cos(a), 520 + 26 * math.sin(a) * 0.8,
                  ex + 40 * math.cos(a), 520 + 40 * math.sin(a) * 0.8,
                  7, INK)
    b.stroke(b.arc(512, 592, 36, 30, 25, 155), 9, INK)
    b.oval(416, 636, 27, 15, BLUSH)
    b.oval(608, 636, 27, 15, BLUSH)

    # --- coffee cup: red, white heart, coffee surface, gentle steam -------
    b.stroke(b.arc(566, 738, 26, 26, -75, 75), 10, CUP)
    b.poly([(464, 686), (560, 686), (544, 792), (480, 792)], CUP)
    b.oval(512, 688, 46, 11, COFFEE)
    # Three S-bend curls in a dusty-rose tint, ending well below the
    # mouth so the steam never crosses the face. (Was near-white on
    # cream: invisible against the scarf and face panel.)
    for sx, phase in ((488, 0.0), (511, 2.8), (534, 1.4)):
        pts = []
        for i in range(25):
            t = i / 24.0
            pts.append((sx + 13 * math.sin(t * math.pi + phase),
                        676 - t * 46))
        b.stroke(pts, 9, mix(STEAM, EDGE, 0.5))
    heart(b, 511, 740, 0.5, PAPER)

    return b.finish()


def main(argv):
    out = OUT
    if "--out" in argv:
        out = argv[argv.index("--out") + 1]
    n = save_png(out, draw())
    print("wrote %s (%d bytes)" % (out, n))


if __name__ == "__main__":
    main(sys.argv[1:])
