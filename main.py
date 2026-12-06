#!/usr/bin/env python3
"""One Day in the World: Sunday 6 December 2026.

Standard library only. Draws a 1024x1024 newspaper front page summing up
the day's world news and writes it to /output/entry.png (or
$MAKEFUN_OUTPUT_DIR/entry.png when run outside the grader).
No network, no clock, no randomness: two runs write identical bytes.

    mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 main.py
"""
import math
import os
import struct
import zlib
from pathlib import Path

W = H = 1024
PAPER = (247, 242, 230)
INK = (24, 22, 20)
NAVY = (18, 34, 64)
DUSK = (52, 54, 88)
RED = (178, 34, 28)
WHITE = (255, 255, 255)
SKY = (126, 178, 220)
SEA = (24, 92, 140)
DEEP = (16, 60, 100)
SAND = (232, 204, 150)
ROCK = (110, 96, 84)
FIRE = (232, 92, 32)
FLAME = (250, 186, 44)
SMOKE = (128, 126, 120)
GREY = (96, 94, 88)
GREEN = (46, 128, 74)
GOLD = (216, 164, 40)
TEAL = (28, 140, 140)
ORANGE = (238, 130, 52)


class Canvas:
    """A flat RGB pixel buffer with tiny shape helpers."""

    def __init__(self):
        self.px = bytearray(PAPER * (W * H))

    def _put(self, x, y, c):
        if 0 <= x < W and 0 <= y < H:
            i = (y * W + x) * 3
            self.px[i:i + 3] = bytes(c)

    def rect(self, x, y, w, h, c):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(W, x + w), min(H, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(c) * (x1 - x0)
        for yy in range(y0, y1):
            i = (yy * W + x0) * 3
            self.px[i:i + len(row)] = row

    def hline(self, x0, x1, y, c, t=3):
        self.rect(min(x0, x1), y - t // 2, abs(x1 - x0) + 1, t, c)

    def vline(self, x, y0, y1, c, t=3):
        self.rect(x - t // 2, min(y0, y1), t, abs(y1 - y0) + 1, c)

    def line(self, x0, y0, x1, y1, c, t=3):
        steps = max(abs(x1 - x0), abs(y1 - y0), 1)
        r = t // 2
        for s in range(steps + 1):
            x = round(x0 + (x1 - x0) * s / steps)
            y = round(y0 + (y1 - y0) * s / steps)
            self.rect(x - r, y - r, t, t, c)

    def disc(self, cx, cy, r, c):
        for yy in range(cy - r, cy + r + 1):
            if abs(yy - cy) > r:
                continue
            dx = int((r * r - (yy - cy) ** 2) ** 0.5)
            self.rect(cx - dx, yy, 2 * dx + 1, 1, c)

    def ring(self, cx, cy, r, c, t=4):
        for a in range(360):
            x = round(cx + r * math.cos(math.radians(a)))
            y = round(cy + r * math.sin(math.radians(a)))
            self.rect(x - t // 2, y - t // 2, t, t, c)

    def poly(self, pts, c):
        ys = [p[1] for p in pts]
        for yy in range(min(ys), max(ys) + 1):
            xs = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if y0 == y1:
                    continue
                if min(y0, y1) <= yy < max(y0, y1):
                    xs.append(x0 + (x1 - x0) * (yy - y0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.rect(round(xs[i]), yy,
                          round(xs[i + 1] - xs[i]) + 1, 1, c)

    def frame(self, x, y, w, h, c=INK, t=4):
        self.rect(x, y, w, t, c)
        self.rect(x, y + h - t, w, t, c)
        self.rect(x, y, t, h, c)
        self.rect(x + w - t, y, t, h, c)

    def burst(self, cx, cy, r, c):
        """A star-shaped explosion flash."""
        pts = []
        for k in range(16):
            ang = math.radians(k * 22.5)
            rr = r if k % 2 == 0 else r * 0.45
            pts.append((round(cx + rr * math.cos(ang)),
                        round(cy + rr * math.sin(ang))))
        self.poly(pts, c)
        self.disc(cx, cy, max(4, r // 3), WHITE)

    def vgrad(self, x, y, w, h, top, bot):
        for i in range(h):
            f = i / max(1, h - 1)
            c = tuple(round(top[j] + (bot[j] - top[j]) * f)
                       for j in range(3))
            self.rect(x, y + i, w, 1, c)


# --- A small stroke font on a 4x6 grid -------------------------------------
# Each glyph is a list of polylines; coordinates are grid units, y down.
FONT = {
    "A": [[(0, 6), (2, 0), (4, 6)], [(1, 4), (3, 4)]],
    "B": [[(0, 0), (0, 6)], [(0, 0), (3, 0), (4, 1), (4, 2), (3, 3), (0, 3)],
          [(3, 3), (4, 4), (4, 5), (3, 6), (0, 6)]],
    "C": [[(4, 1), (3, 0), (1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5)]],
    "D": [[(0, 0), (0, 6)], [(0, 0), (2, 0), (4, 2), (4, 4), (2, 6), (0, 6)]],
    "E": [[(4, 0), (0, 0), (0, 6), (4, 6)], [(0, 3), (3, 3)]],
    "F": [[(4, 0), (0, 0), (0, 6)], [(0, 3), (3, 3)]],
    "G": [[(4, 1), (3, 0), (1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5),
           (4, 3), (2, 3)]],
    "H": [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    "I": [[(1, 0), (3, 0)], [(2, 0), (2, 6)], [(1, 6), (3, 6)]],
    "J": [[(4, 0), (4, 5), (3, 6), (1, 6), (0, 5)]],
    "K": [[(0, 0), (0, 6)], [(4, 0), (0, 3), (4, 6)]],
    "L": [[(0, 0), (0, 6), (4, 6)]],
    "M": [[(0, 6), (0, 0), (2, 3), (4, 0), (4, 6)]],
    "N": [[(0, 6), (0, 0), (4, 6), (4, 0)]],
    "O": [[(1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 1),
           (1, 0)]],
    "P": [[(0, 6), (0, 0), (3, 0), (4, 1), (4, 2), (3, 3), (0, 3)]],
    "Q": [[(1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 1),
           (1, 0)], [(2, 4), (4, 6)]],
    "R": [[(0, 6), (0, 0), (3, 0), (4, 1), (4, 2), (3, 3), (0, 3)],
          [(2, 3), (4, 6)]],
    "S": [[(4, 1), (3, 0), (1, 0), (0, 1), (0, 2), (1, 3), (3, 3), (4, 4),
           (4, 5), (3, 6), (1, 6), (0, 5)]],
    "T": [[(0, 0), (4, 0)], [(2, 0), (2, 6)]],
    "U": [[(0, 0), (0, 5), (1, 6), (3, 6), (4, 5), (4, 0)]],
    "V": [[(0, 0), (2, 6), (4, 0)]],
    "W": [[(0, 0), (1, 6), (2, 2), (3, 6), (4, 0)]],
    "X": [[(0, 0), (4, 6)], [(4, 0), (0, 6)]],
    "Y": [[(0, 0), (2, 3), (4, 0)], [(2, 3), (2, 6)]],
    "Z": [[(0, 0), (4, 0), (0, 6), (4, 6)]],
    "0": [[(1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 1),
           (1, 0)]],
    "1": [[(1, 1), (2, 0), (2, 6)], [(1, 6), (3, 6)]],
    "2": [[(0, 1), (1, 0), (3, 0), (4, 1), (4, 2), (0, 6), (4, 6)]],
    "3": [[(0, 1), (1, 0), (3, 0), (4, 1), (4, 2), (3, 3), (1, 3)],
          [(3, 3), (4, 4), (4, 5), (3, 6), (1, 6), (0, 5)]],
    "4": [[(3, 6), (3, 0), (0, 4), (4, 4)]],
    "5": [[(4, 0), (0, 0), (0, 3), (3, 3), (4, 4), (4, 5), (3, 6), (1, 6),
           (0, 5)]],
    "6": [[(4, 1), (3, 0), (1, 0), (0, 2), (0, 5), (1, 6), (3, 6), (4, 5),
           (4, 4), (3, 3), (0, 3)]],
    "7": [[(0, 0), (4, 0), (2, 6)]],
    "8": [[(1, 0), (3, 0), (4, 1), (4, 2), (3, 3), (1, 3), (0, 2), (0, 1),
           (1, 0)], [(1, 3), (3, 3), (4, 4), (4, 5), (3, 6), (1, 6),
                     (0, 5), (0, 4), (1, 3)]],
    "9": [[(0, 5), (1, 6), (3, 6), (4, 4), (4, 1), (3, 0), (1, 0), (0, 1),
           (0, 2), (1, 3), (4, 3)]],
    ".": [[(2, 6), (2, 6)]],
    ",": [[(2, 5), (1, 6)]],
    ":": [[(2, 1), (2, 1)], [(2, 5), (2, 5)]],
    "'": [[(2, 0), (2, 2)]],
    "-": [[(0, 3), (4, 3)]],
    "/": [[(0, 6), (4, 0)]],
    "%": [[(0, 6), (4, 0)], [(0, 1), (1, 0), (2, 1), (1, 2), (0, 1)],
          [(2, 5), (3, 4), (4, 5), (3, 6), (2, 5)]],
    "$": [[(4, 1), (3, 0), (1, 0), (0, 1), (0, 2), (1, 3), (3, 3), (4, 4),
           (4, 5), (3, 6), (1, 6), (0, 5)], [(2, 0), (2, 6)]],
    "+": [[(2, 1), (2, 5)], [(0, 3), (4, 3)]],
    " ": [],
}


def text_w(s, scale):
    return len(s) * 5 * scale - scale


def draw_text(cv, x, y, s, scale, c, t=None):
    t = t or max(2, round(scale * 0.9))
    cx = x
    for ch in s.upper():
        for stroke in FONT.get(ch, []):
            pts = [(round(cx + gx * scale), round(y + gy * scale))
                   for gx, gy in stroke]
            if len(pts) == 1:
                cv.rect(pts[0][0] - t // 2, pts[0][1] - t // 2, t, t, c)
            for a, b in zip(pts, pts[1:]):
                cv.line(a[0], a[1], b[0], b[1], c, t)
        cx += 5 * scale


def centred(cv, y, s, scale, c, t=None):
    draw_text(cv, round((W - text_w(s, scale)) / 2), y, s, scale, c, t)


def flames(cv, x, y, w, h):
    for i in range(5):
        fx = x + i * w // 5
        fh = h - (i % 3) * h // 5
        cv.poly([(fx, y), (fx + w // 10, y - fh), (fx + w // 5, y)], FIRE)
        cv.poly([(fx + w // 20, y), (fx + w // 10, y - fh * 2 // 3),
                 (fx + 3 * w // 20, y)], FLAME)


def smoke(cv, x, y, n=4):
    for i in range(n):
        cv.disc(x + i * 22, y - i * 13, 12 + i * 4, SMOKE)


def caption(cv, x, y, w, head, sub, hs=3.6):
    cv.rect(x, y, w, 58, NAVY)
    draw_text(cv, x + 14, y + 7, head, hs, WHITE)
    draw_text(cv, x + 14, y + 36, sub, 2.5, FLAME)


def windows(cv, x, y, w, h, lit, c):
    """A dark building with a few lit windows."""
    cv.rect(x, y, w, h, c)
    for wy in range(y + 12, y + h - 10, 22):
        for wx in range(x + 10, x + w - 10, 22):
            if (wx // 22 + wy // 22) % 3 == 0:
                cv.rect(wx, wy, 9, 11, lit)


def gaza_lead(cv):
    x, y, w, h = 24, 172, 976, 240
    cv.vgrad(x, y, w, h - 58, (28, 30, 62), (74, 66, 96))
    # Night skyline along the bottom of the art area.
    base = y + h - 58
    for bx, bw, bh in [(x + 30, 120, 96), (x + 170, 90, 128),
                       (x + 280, 140, 84), (x + 440, 100, 118),
                       (x + 560, 130, 92), (x + 710, 90, 122)]:
        windows(cv, bx, base - bh, bw, bh, FLAME, (38, 40, 58))
    # Strike flash over the skyline, right of centre, with smoke.
    cv.burst(x + 780, y + 74, 52, FLAME)
    cv.burst(x + 780, y + 74, 30, WHITE)
    smoke(cv, x + 830, y + 30, 4)
    cv.rect(x, base, w, 4, INK)
    cv.rect(x, y + h - 58, w, 58, NAVY)
    draw_text(cv, x + 18, y + h - 50, "HAMAS MILITARY CHIEF KILLED", 5, WHITE)
    draw_text(cv, x + 18, y + h - 24, "ISRAEL SAYS NAFEZ SABIH DIED IN GAZA STRIKE",
              2.6, FLAME)
    cv.frame(x, y, w, h)


def hormuz_panel(cv, x, y, w, h):
    cv.vgrad(x, y, w, h - 58, SKY, (200, 220, 235))
    sea = y + h - 58 - 46
    cv.rect(x, sea, w, 46, SEA)
    for i in range(12):
        cv.hline(x + 14 + i * 40, x + 38 + i * 40, sea + 12 + (i % 3) * 12,
                 WHITE, 3)
    # Tanker with containers, one stack on fire.
    tx, ty = x + 60, sea - 30
    cv.poly([(tx, ty), (tx + 360, ty), (tx + 330, ty + 30), (tx + 30, ty + 30)],
            (40, 40, 48))
    cv.rect(tx + 24, ty - 30, 80, 30, RED)
    cv.rect(tx + 112, ty - 30, 80, 30, TEAL)
    cv.rect(tx + 200, ty - 30, 80, 30, GOLD)
    cv.rect(tx + 296, ty - 44, 34, 44, WHITE)
    cv.rect(tx + 302, ty - 36, 22, 10, NAVY)
    flames(cv, tx + 110, ty - 30, 170, 16)
    caption(cv, x, y + h - 58, w, "FIVE TANKERS ON FIRE",
            "IRAN CLAIMS BLAZE IN HORMUZ")
    cv.frame(x, y, w, h)


def dam_panel(cv, x, y, w, h):
    cv.vgrad(x, y, w, h - 58, (150, 180, 210), (210, 225, 235))
    base = y + h - 58
    # River in front, dam wall across the middle.
    cv.rect(x, base - 34, w, 34, DEEP)
    for i in range(10):
        cv.hline(x + 10 + i * 48, x + 36 + i * 48, base - 18 + (i % 2) * 10,
                 WHITE, 3)
    cv.rect(x + 40, base - 96, w - 80, 62, GREY)
    cv.rect(x + 40, base - 96, w - 80, 10, (70, 70, 78))
    for gx in range(x + 70, x + w - 60, 44):
        cv.rect(gx, base - 80, 12, 44, (70, 70, 78))
    # Blast above the wall, left of centre.
    cv.burst(x + 180, y + 44, 40, FLAME)
    cv.burst(x + 180, y + 44, 22, WHITE)
    smoke(cv, x + 230, y + 52, 3)
    caption(cv, x, y + h - 58, w, "KANIV DAM TARGETED",
            "12 DEAD IN RUSSIAN STRIKES")
    cv.frame(x, y, w, h)


def riyadh_panel(cv, x, y, w, h):
    cv.vgrad(x, y, w, h - 58, (244, 170, 90), (250, 214, 150))
    base = y + h - 58
    # Al-Faisaliah style tower: tapering shaft with a globe near the top.
    tx = x + 300
    cv.poly([(tx - 34, base), (tx - 14, y + 26), (tx + 14, y + 26),
             (tx + 34, base)], (52, 54, 72))
    cv.disc(tx, y + 52, 30, (220, 226, 235))
    cv.ring(tx, y + 52, 30, INK, 4)
    cv.vline(tx, y + 10, y + 26, INK, 4)
    # Smaller blocks and a second tower.
    cv.rect(x + 60, base - 70, 90, 70, (52, 54, 72))
    cv.rect(x + 380, base - 52, 70, 52, (64, 66, 84))
    for wy in range(base - 60, base - 8, 18):
        for wx in (x + 72, x + 108):
            cv.rect(wx, wy, 10, 11, FLAME)
    # Missile diving in from the top left, with a trail.
    cv.line(x + 40, y + 12, x + 210, y + 66, WHITE, 6)
    cv.poly([(x + 210, y + 66), (x + 236, y + 56), (x + 224, y + 82)], RED)
    cv.burst(x + 236, y + 56, 16, FLAME)
    caption(cv, x, y + h - 58, w, "HOUTHIS THREATEN RIYADH",
            "MISSILE DOWNED, ARAMCO WARNED")
    cv.frame(x, y, w, h)


def flag_panel(cv, x, y, w, h):
    cv.vgrad(x, y, w, h - 58, (196, 208, 224), PAPER)
    base = y + h - 58
    # A US flag at half-mast on a pole, dark ground below.
    fx, fy, fw, fh = x + 90, y + 22, 300, 96
    for i in range(13):
        cv.rect(fx, fy + i * fh // 13, fw, fh // 13 + 1,
                RED if i % 2 == 0 else WHITE)
    cv.rect(fx, fy, 120, fh * 7 // 13, NAVY)
    for r in range(5):
        for c in range(6):
            cv.disc(fx + 12 + c * 19, fy + 10 + r * 11, 3, WHITE)
    cv.vline(fx - 8, fy - 8, base, INK, 6)
    cv.disc(fx - 8, fy - 8, 7, GOLD)
    cv.rect(x, base - 18, w, 18, (58, 54, 48))
    # A lone figure standing at attention, right side.
    px = x + 420
    cv.disc(px, y + 44, 12, (120, 82, 56))
    cv.line(px, y + 56, px, y + 92, INK, 9)
    cv.line(px, y + 92, px - 12, base - 18, INK, 6)
    cv.line(px, y + 92, px + 12, base - 18, INK, 6)
    caption(cv, x, y + h - 58, w, "FIRST EXECUTION SINCE 1961",
            "FORT HOOD KILLER HASAN EXECUTED")
    cv.frame(x, y, w, h)


def gambia_strip(cv, x, y, w, h):
    cv.rect(x, y, w, h, (252, 226, 170))
    # Ballot box with a paper ballot going in.
    bx, by = x + 30, y + 26
    cv.rect(bx, by, 92, 48, TEAL)
    cv.rect(bx, by, 92, 10, NAVY)
    cv.rect(bx + 32, by - 18, 28, 20, WHITE)
    cv.frame(bx + 32, by - 18, 28, 20, GREY, 2)
    cv.line(bx + 38, by - 4, bx + 44, by + 2, GREEN, 4)
    cv.line(bx + 44, by + 2, bx + 56, by - 12, GREEN, 4)
    # Three voters in a row.
    for i, vx in enumerate([x + 160, x + 196, x + 232]):
        c = [RED, NAVY, GREEN][i]
        cv.disc(vx, y + 26, 10, (120, 82, 56))
        cv.line(vx, y + 36, vx, y + 58, c, 8)
        cv.line(vx, y + 58, vx - 9, y + 74, INK, 5)
        cv.line(vx, y + 58, vx + 9, y + 74, INK, 5)
    draw_text(cv, x + 268, y + 14, "GAMBIA VOTES", 4.6, INK)
    draw_text(cv, x + 268, y + 52, "BARROW SEEKS THIRD TERM AS POLLS CLOSE",
              2.8, (90, 60, 20))
    cv.frame(x, y, w, h)


def build():
    cv = Canvas()
    cv.rect(0, 0, W, 108, NAVY)
    centred(cv, 18, "ONE DAY IN THE WORLD", 7.4, WHITE)
    centred(cv, 74, "THE DAY'S WORLD NEWS IN ONE IMAGE", 3, FLAME)
    cv.rect(0, 108, W, 50, RED)
    centred(cv, 118, "SUNDAY 6 DECEMBER 2026", 5, WHITE)
    gaza_lead(cv)
    hormuz_panel(cv, 24, 428, 480, 180)
    dam_panel(cv, 520, 428, 480, 180)
    riyadh_panel(cv, 24, 624, 480, 180)
    flag_panel(cv, 520, 624, 480, 180)
    gambia_strip(cv, 24, 820, 976, 88)
    cv.rect(0, 924, W, 100, INK)
    centred(cv, 938, "GAIA MAPS 2 BILLION STARS - AUSTRALIA CUTS 1.5M ACCOUNTS",
            3.0, WHITE)
    centred(cv, 972, "NASDAQ -2.37% - NIKKEI -2.70% - BRENT $91.63",
            3.2, FLAME)
    return cv


def write_png(cv, path):
    raw = b"".join(b"\x00" + bytes(cv.px[y * W * 3:(y + 1) * W * 3])
                   for y in range(H))

    def chunk(kind, data):
        body = kind + data
        return (struct.pack(">I", len(data)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(png)
    return len(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    size = write_png(build(), os.path.join(out_dir, "entry.png"))
    print(f"wrote {out_dir}/entry.png ({size} bytes, {W}x{H})")


if __name__ == "__main__":
    main()
