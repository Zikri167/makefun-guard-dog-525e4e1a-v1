#!/usr/bin/env python3
"""Wordless cartoon: a proud guard dog happily helping a raccoon raid cookies.

Pure stdlib. Draws with a small span rasterizer at 2x, box-downsamples to
1024x1024, and writes a PNG. Deterministic; no text anywhere in the image.
"""
import math
import os
import random
import struct
import zlib

SIZE = 1024
SS = 2
W = SIZE * SS
H = SIZE * SS

# palette (warm flat cartoon)
INK = (43, 30, 32)
WALL_TOP = (38, 96, 104)
WALL_BOT = (64, 132, 130)
CREAM = (250, 231, 193)
FLOOR = (146, 96, 58)
FLOOR_D = (118, 74, 42)
RUG = (176, 64, 62)
RUG_D = (146, 48, 52)
DOG = (240, 178, 84)
DOG_L = (252, 214, 145)
DOG_D = (206, 134, 54)
EAR = (176, 102, 44)
PINK = (244, 130, 145)
TONGUE = (232, 96, 116)
RED = (205, 48, 52)
GOLD = (250, 196, 64)
NAVY = (38, 58, 104)
NAVY_L = (58, 84, 138)
WOOD = (166, 112, 64)
WOOD_D = (128, 82, 44)
COUNTER = (245, 222, 182)
CABINET = (34, 84, 92)
CABINET_D = (24, 62, 70)
GLASS = (172, 216, 220)
GLASS_D = (110, 172, 182)
COOKIE = (214, 150, 82)
COOKIE_D = (176, 112, 54)
CHIP = (92, 54, 34)
RAC = (150, 152, 160)
RAC_L = (226, 224, 216)
RAC_D = (66, 64, 74)
SACK = (164, 116, 70)
SACK_D = (130, 88, 50)
SACK_IN = (84, 56, 36)
WHITE = (255, 252, 244)
MOON = (252, 232, 160)
NIGHT = (26, 42, 78)


class Canvas:
    def __init__(self):
        self.buf = bytearray(W * H * 3)

    def span(self, y, x0, x1, color):
        if y < 0 or y >= H:
            return
        x0 = max(0, int(x0))
        x1 = min(W - 1, int(x1))
        if x1 < x0:
            return
        i = (y * W + x0) * 3
        n = x1 - x0 + 1
        self.buf[i:i + n * 3] = bytes(color) * n

    def rect(self, x, y, w, h, color):
        x0, x1 = int(x * SS), int((x + w) * SS) - 1
        for yy in range(int(y * SS), int((y + h) * SS)):
            self.span(yy, x0, x1, color)

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0):
        # polygon approximation, scanline filled
        pts = []
        steps = 56
        ca, sa = math.cos(rot), math.sin(rot)
        for i in range(steps):
            t = 2 * math.pi * i / steps
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
        self.polygon(pts, color)

    def polygon(self, pts, color):
        p = [(x * SS, y * SS) for x, y in pts]
        ys = [q[1] for q in p]
        y0, y1 = max(0, int(min(ys))), min(H - 1, int(max(ys)))
        n = len(p)
        for y in range(y0, y1 + 1):
            yc = y + 0.5
            xs = []
            for i in range(n):
                x1, yy1 = p[i]
                x2, yy2 = p[(i + 1) % n]
                if (yy1 <= yc < yy2) or (yy2 <= yc < yy1):
                    xs.append(x1 + (yc - yy1) * (x2 - x1) / (yy2 - yy1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, xs[i], xs[i + 1], color)

    def thick_line(self, x1, y1, x2, y2, width, color):
        # capsule: offset rectangle + round caps
        dx, dy = x2 - x1, y2 - y1
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln * width / 2, dx / ln * width / 2
        self.polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                      (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], color)
        self.ellipse(x1, y1, width / 2, width / 2, color)
        self.ellipse(x2, y2, width / 2, width / 2, color)

    def stroke(self, pts, width, color):
        for i in range(len(pts) - 1):
            self.thick_line(pts[i][0], pts[i][1], pts[i + 1][0],
                            pts[i + 1][1], width, color)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, rot=0.0):
        pts = []
        steps = max(8, int(abs(a1 - a0) * 28))
        ca, sa = math.cos(rot), math.sin(rot)
        for i in range(steps + 1):
            t = a0 + (a1 - a0) * i / steps
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
        self.stroke(pts, width, color)

    def bezier(self, p0, p1, p2, p3, width, color):
        pts = []
        for i in range(41):
            t = i / 40
            mt = 1 - t
            x = (mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0]
                 + 3 * mt * t * t * p2[0] + t ** 3 * p3[0])
            y = (mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1]
                 + 3 * mt * t * t * p2[1] + t ** 3 * p3[1])
            pts.append((x, y))
        self.stroke(pts, width, color)

    def outlined_ellipse(self, cx, cy, rx, ry, color, ow=7, rot=0.0):
        self.ellipse(cx, cy, rx + ow, ry + ow, INK, rot)
        self.ellipse(cx, cy, rx, ry, color, rot)

    def star(self, cx, cy, r, color):
        pts = []
        for i in range(10):
            t = -math.pi / 2 + i * math.pi / 5
            rr = r if i % 2 == 0 else r * 0.45
            pts.append((cx + rr * math.cos(t), cy + rr * math.sin(t)))
        self.polygon([(x, y) for x, y in pts], INK)
        pts2 = [(cx + (x - cx) * 0.82, cy + (y - cy) * 0.82) for x, y in pts]
        self.polygon(pts2, color)


def cookie(c, cx, cy, r, rot, rng):
    c.outlined_ellipse(cx, cy, r, r * 0.92, COOKIE, ow=5, rot=rot)
    for _ in range(6):
        a = rng.uniform(0, 2 * math.pi)
        d = rng.uniform(0.15, 0.68) * r
        c.ellipse(cx + d * math.cos(a), cy + d * math.sin(a) * 0.92,
                  r * 0.16, r * 0.14, CHIP)


def draw():
    rng = random.Random(5251)
    c = Canvas()

    # ---- room ----
    for y in range(0, 800, 4):
        t = y / 800
        col = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                    for i in range(3))
        c.rect(0, y, SIZE, 4, col)
    c.rect(0, 800, SIZE, 224, FLOOR)
    for x in range(-200, 1200, 150):
        c.thick_line(x, 1024, x + 130, 800, 5, FLOOR_D)
    c.thick_line(0, 800, SIZE, 800, 8, INK)
    # rug
    c.outlined_ellipse(430, 945, 360, 62, RUG, ow=6)
    c.ellipse(430, 945, 300, 44, RUG_D)
    c.ellipse(430, 945, 235, 30, RUG)

    # window with moon (top centre, behind the action)
    c.rect(428, 44, 196, 216, INK)
    c.rect(440, 56, 172, 192, NIGHT)
    c.ellipse(560, 118, 34, 34, MOON)
    c.ellipse(544, 108, 30, 30, NIGHT)
    for sx, sy in [(472, 92), (500, 160), (585, 190), (468, 205), (530, 84)]:
        c.ellipse(sx, sy, 5, 5, WHITE)
    c.thick_line(526, 56, 526, 248, 10, INK)
    c.thick_line(440, 152, 612, 152, 10, INK)
    c.rect(416, 248, 220, 16, WOOD_D)

    # ---- counter (right) ----
    c.rect(636, 548, 388, 352, CABINET)
    c.rect(636, 548, 388, 352, CABINET)  # base
    for i, dx in enumerate((664, 812)):
        c.rect(dx, 586, 122, 130, CABINET_D)
        c.rect(dx + 10, 596, 102, 110, CABINET)
        c.ellipse(dx + 104, 652, 9, 9, GOLD)
        c.rect(dx, 742, 122, 128, CABINET_D)
        c.rect(dx + 10, 752, 102, 108, CABINET)
        c.ellipse(dx + 104, 806, 9, 9, GOLD)
    c.rect(612, 512, 412, 42, INK)
    c.rect(620, 518, 404, 30, COUNTER)
    c.thick_line(636, 548, 636, 900, 8, INK)
    c.thick_line(636, 900, 1024, 900, 8, INK)

    # ---- ladder leaning on counter (wide, clearly a ladder) ----
    for off in (-46, 46):
        c.thick_line(516 + off, 900, 626 + off, 532, 20, INK)
        c.thick_line(516 + off, 900, 626 + off, 532, 12, WOOD)
    for i in range(6):
        t = 0.08 + i * 0.165
        x = 516 + (626 - 516) * t
        y = 900 + (532 - 900) * t
        c.thick_line(x - 48, y, x + 48, y, 17, INK)
        c.thick_line(x - 48, y, x + 48, y, 9, WOOD)

    # ---- dog tail (behind body, sweeping low) + wag arcs ----
    c.bezier((215, 800), (80, 820), (38, 720), (72, 618), 72, INK)
    c.bezier((215, 800), (80, 820), (38, 720), (72, 618), 54, DOG)
    c.ellipse(76, 606, 38, 46, INK, rot=-0.35)
    c.ellipse(76, 606, 29, 37, DOG_L, rot=-0.35)
    for r in (74, 108):
        c.arc(88, 612, r * 0.66, r, -2.45, -1.35, 9, CREAM)

    # ---- dog body ----
    c.outlined_ellipse(335, 690, 205, 225, DOG, ow=8)
    c.ellipse(345, 720, 128, 165, DOG_L)          # belly
    # hind paws
    c.outlined_ellipse(205, 905, 82, 38, DOG, ow=7)
    c.outlined_ellipse(470, 905, 82, 38, DOG, ow=7)
    for px in (205, 470):
        for dx in (-28, 0, 28):
            c.thick_line(px + dx, 882, px + dx, 906, 6, INK)

    # ---- sack (front, centre-right): soft bulging cloth, folded rim ----
    c.outlined_ellipse(622, 902, 118, 88, SACK, ow=8)
    c.ellipse(578, 880, 52, 58, (182, 132, 82))       # cloth highlight
    c.bezier((545, 858), (575, 925), (585, 950), (600, 972), 7, SACK_D)
    c.bezier((700, 858), (675, 925), (665, 950), (652, 972), 7, SACK_D)
    c.outlined_ellipse(618, 806, 108, 42, SACK_D, ow=8)   # folded-over rim
    c.outlined_ellipse(618, 798, 92, 34, SACK_IN, ow=6)
    c.ellipse(618, 796, 72, 24, (58, 38, 24))
    cookie(c, 568, 786, 34, 0.4, rng)
    cookie(c, 656, 780, 38, -0.3, rng)

    # ---- dog front legs: one steadies ladder, one holds sack open ----
    # leg to ladder
    c.bezier((470, 640), (545, 610), (575, 585), (612, 560), 66, INK)
    c.bezier((470, 640), (545, 610), (575, 585), (612, 560), 50, DOG)
    c.outlined_ellipse(622, 556, 40, 34, DOG_L, ow=7, rot=-0.5)
    for dx in (-16, 4, 22):
        c.thick_line(622 + dx, 532, 622 + dx + 6, 556, 6, INK)
    # leg to sack rim
    c.bezier((455, 760), (500, 795), (505, 800), (528, 806), 62, INK)
    c.bezier((455, 760), (500, 795), (505, 800), (528, 806), 46, DOG)
    c.outlined_ellipse(534, 808, 38, 32, DOG_L, ow=7, rot=0.4)
    for dx in (-14, 6, 22):
        c.thick_line(534 + dx, 786, 534 + dx + 4, 808, 6, INK)

    # ---- dog head ----
    # floppy ears behind head
    c.outlined_ellipse(185, 400, 62, 128, EAR, ow=8, rot=0.28)
    c.outlined_ellipse(492, 392, 60, 122, EAR, ow=8, rot=-0.30)
    c.outlined_ellipse(338, 352, 178, 162, DOG, ow=9)
    # muzzle
    c.outlined_ellipse(345, 432, 104, 74, DOG_L, ow=7)
    # open happy mouth + tongue
    c.polygon([(282, 452), (408, 452), (388, 512), (345, 526), (304, 510)], INK)
    c.polygon([(292, 458), (398, 458), (382, 504), (345, 516), (310, 502)],
              (120, 44, 48))
    c.outlined_ellipse(348, 508, 34, 30, TONGUE, ow=5)
    c.thick_line(348, 488, 348, 524, 5, (196, 70, 92))
    # nose
    c.outlined_ellipse(345, 404, 40, 28, INK, ow=4)
    c.ellipse(330, 394, 13, 8, (120, 110, 116), rot=-0.4)
    # closed blissful eyes (thick arcs) + brows
    c.arc(268, 330, 34, 26, math.pi * 1.08, math.pi * 1.92, 13, INK)
    c.arc(424, 330, 34, 26, math.pi * 1.08, math.pi * 1.92, 13, INK)
    c.arc(268, 292, 36, 20, math.pi * 1.15, math.pi * 1.85, 9, EAR)
    c.arc(424, 292, 36, 20, math.pi * 1.15, math.pi * 1.85, 9, EAR)
    # blush cheeks
    c.ellipse(228, 420, 30, 18, PINK)
    c.ellipse(464, 420, 30, 18, PINK)
    # guard cap, tilted
    cap = [(238, 240), (254, 166), (332, 126), (430, 148), (454, 224),
           (362, 200), (270, 214)]
    c.polygon(cap, INK)
    c.polygon([(346 + (x - 346) * 0.94, 184 + (y - 184) * 0.92)
               for x, y in cap], NAVY)
    c.polygon([(244, 238), (450, 222), (444, 184), (256, 194)], NAVY_L)
    c.polygon([(240, 238), (452, 222), (480, 254), (258, 274)], INK)
    c.polygon([(252, 240), (448, 226), (468, 248), (268, 264)], NAVY)
    c.star(348, 176, 26, GOLD)
    # collar + star badge (over neck, below muzzle)
    c.arc(338, 470, 150, 92, math.pi * 0.12, math.pi * 0.88, 40, INK)
    c.arc(338, 470, 150, 92, math.pi * 0.12, math.pi * 0.88, 28, RED)
    c.star(338, 572, 34, GOLD)

    # ---- raccoon striped tail, curling up outside the jar's right side ----
    tail_pts = [(918, 392), (982, 338), (992, 238), (962, 148)]
    c.stroke(tail_pts, 68, INK)
    c.stroke(tail_pts, 52, RAC)
    for tx, ty in [(978, 300), (988, 228), (972, 168)]:
        c.thick_line(tx - 27, ty + 10, tx + 25, ty - 12, 21, RAC_D)
    c.ellipse(958, 140, 29, 34, INK, rot=0.45)
    c.ellipse(958, 140, 21, 26, RAC_D, rot=0.45)

    # ---- cookie jar on counter ----
    jar = [(712, 348), (956, 348), (942, 512), (726, 512)]
    c.polygon(jar, INK)
    c.polygon([(834 + (x - 834) * 0.94, 430 + (y - 430) * 0.94)
               for x, y in jar], GLASS)
    cookie(c, 786, 456, 36, 0.3, rng)
    cookie(c, 862, 466, 40, -0.2, rng)
    cookie(c, 914, 448, 31, 0.7, rng)
    c.polygon([(744, 366), (776, 366), (762, 500), (738, 500)], WHITE)
    c.thick_line(726, 500, 942, 500, 6, GLASS_D)   # glass base ridge
    # tipped lid on the counter
    c.outlined_ellipse(968, 502, 48, 17, GLASS_D, ow=6, rot=0.45)
    c.ellipse(966, 494, 13, 11, GOLD)

    # ---- raccoon bursting out of the jar ----
    # body wedged in the jar mouth
    c.outlined_ellipse(834, 318, 94, 76, RAC, ow=8)
    c.ellipse(834, 336, 57, 48, RAC_L)
    # kicking back feet, splayed with joy
    c.outlined_ellipse(742, 322, 36, 24, RAC_D, ow=6, rot=-0.8)
    c.outlined_ellipse(926, 322, 36, 24, RAC_D, ow=6, rot=0.8)
    for fx, fy in [(722, 306), (946, 306)]:
        for dx in (-12, 0, 12):
            c.thick_line(fx + dx, fy - 8, fx + dx, fy + 8, 5, RAC_L)
    # jar rim drawn IN FRONT of the waist: he is really inside it
    c.arc(834, 352, 124, 34, math.pi * 0.02, math.pi * 0.98, 24, INK)
    c.arc(834, 352, 124, 34, math.pi * 0.02, math.pi * 0.98, 13, GLASS_D)
    # pointed ears with pale tips (not a bear)
    for ex, sgn in [(756, -1), (912, 1)]:
        c.polygon([(ex - 34, 176), (ex + sgn * 6, 96), (ex + 38, 168)], INK)
        c.polygon([(ex - 24, 168), (ex + sgn * 5, 110), (ex + 28, 162)], RAC)
        c.polygon([(ex - 12, 162), (ex + sgn * 4, 126), (ex + 16, 158)], PINK)
    # head with bulging stuffed cheeks
    c.outlined_ellipse(834, 216, 110, 94, RAC, ow=9)
    c.outlined_ellipse(748, 268, 44, 38, RAC_L, ow=6)
    c.outlined_ellipse(920, 268, 44, 38, RAC_L, ow=6)
    c.outlined_ellipse(834, 274, 54, 40, RAC_L, ow=5)
    # bold mask band sweeping to the ears
    c.polygon([(728, 188), (940, 188), (932, 246), (884, 226), (834, 242),
               (784, 226), (736, 246)], RAC_D)
    # sly half-lidded eyes, straight at the viewer
    for ex in (790, 878):
        c.ellipse(ex, 214, 22, 25, WHITE)
        c.ellipse(ex + 2, 220, 11, 14, INK)
        c.ellipse(ex + 6, 213, 4, 5, WHITE)
        c.polygon([(ex - 24, 196), (ex + 24, 192), (ex + 24, 206),
                   (ex - 24, 210)], RAC_D)   # heavy smug lid
    # pointy snout, nose, stuffed grin, crumbs
    c.outlined_ellipse(834, 258, 18, 13, INK, ow=3)
    c.arc(808, 274, 27, 19, math.pi * 0.05, math.pi * 0.95, 8, INK)
    c.arc(862, 274, 27, 19, math.pi * 0.05, math.pi * 0.95, 8, INK)
    cookie(c, 782, 296, 21, 0.5, rng)   # cookie crammed at the cheek
    for cx_, cy_ in [(760, 300), (906, 302), (820, 308)]:
        c.ellipse(cx_, cy_, 5, 4, COOKIE_D)
    # arms up, a cookie clutched in each paw
    c.bezier((764, 318), (712, 298), (696, 258), (702, 224), 44, INK)
    c.bezier((764, 318), (712, 298), (696, 258), (702, 224), 32, RAC)
    c.bezier((904, 318), (948, 296), (952, 252), (940, 214), 44, INK)
    c.bezier((904, 318), (948, 296), (952, 252), (940, 214), 32, RAC)
    cookie(c, 700, 198, 43, 0.4, rng)
    cookie(c, 938, 188, 43, -0.4, rng)
    c.outlined_ellipse(712, 232, 22, 18, RAC_D, ow=5)
    c.outlined_ellipse(932, 222, 22, 18, RAC_D, ow=5)

    # ---- cookies raining from jar/counter into the sack ----
    rain = [(762, 428, 30), (728, 508, 34), (704, 588, 32),
            (686, 666, 36), (656, 736, 30)]
    for x, y, r in rain:
        cookie(c, x, y, r, rng.uniform(-0.8, 0.8), rng)
    for _ in range(22):  # crumbs along the fall path
        x = rng.uniform(620, 800)
        y = rng.uniform(440, 790)
        c.ellipse(x, y, rng.uniform(3, 7), rng.uniform(3, 6), COOKIE_D)
    # sparkle stars of delight around the dog's head
    for sx, sy, sr in [(138, 196, 20), (566, 330, 15), (104, 330, 14)]:
        c.star(sx, sy, sr, GOLD)

    return c


def downsample(c):
    out = bytearray(SIZE * SIZE * 3)
    src = c.buf
    row = W * 3
    for y in range(SIZE):
        r0 = (2 * y) * row
        r1 = r0 + row
        o = y * SIZE * 3
        for x in range(SIZE):
            i = r0 + x * 6
            j = r1 + x * 6
            out[o] = (src[i] + src[i + 3] + src[j] + src[j + 3]) >> 2
            out[o + 1] = (src[i + 1] + src[i + 4] + src[j + 1] + src[j + 4]) >> 2
            out[o + 2] = (src[i + 2] + src[i + 5] + src[j + 2] + src[j + 5]) >> 2
            o += 3
    return out


def write_png(path, pixels):
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    pixels = downsample(draw())
    try:
        os.makedirs("/output", exist_ok=True)
        write_png("/output/entry.png", pixels)
    except OSError:
        write_png("entry.png", pixels)


if __name__ == "__main__":
    main()
