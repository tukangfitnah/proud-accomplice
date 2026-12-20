#!/usr/bin/env python3
"""The Proud Accomplice.

A wordless sight gag drawn with nothing but the standard library:
a beaming guard dog lifts a delighted raccoon up to the cookie jar
on the kitchen counter, presenting his tiny partner in crime to the
viewer like a trophy.  No words anywhere; the pride does the talking.

The picture is rasterised at twice its final size (scanline polygons,
ellipses and stamped thick lines) and box-downscaled, which gives
clean anti-aliased edges without any imaging package.  Output is a
1024x1024 PNG written to $MAKEFUN_OUTPUT_DIR/entry.png (default
/output/entry.png).  Deterministic: no clock, no randomness, no I/O
besides the one file.
"""

import math
import os
import struct
import zlib

SS = 2                 # supersampling factor
SIZE = 1024            # final image is SIZE x SIZE
W = SIZE * SS
H = SIZE * SS

# --- palette -------------------------------------------------------------
INK = (38, 44, 52)          # outlines
WALL = (20, 66, 78)         # deep teal night kitchen
WALL_LT = (26, 80, 94)
TILE = (34, 96, 104)
FLOOR = (122, 79, 51)
FLOOR_DK = (104, 66, 42)
RUG = (176, 74, 74)
RUG_IN = (196, 96, 88)
CABINET = (23, 94, 96)
CABINET_DK = (17, 74, 78)
SLAB = (232, 176, 106)
SLAB_DK = (205, 146, 80)
DOG = (233, 161, 59)        # golden guard dog
DOG_DK = (205, 130, 40)
CREAM = (255, 241, 214)
PINK = (244, 130, 140)
TONGUE = (238, 106, 124)
COLLAR = (214, 69, 65)
CAP = (36, 64, 107)         # navy guard cap
GOLD = (250, 199, 84)
RAC = (138, 147, 163)       # raccoon grey
RAC_DK = (104, 113, 130)
MASK = (46, 52, 64)
SACK = (150, 104, 66)
SACK_DK = (124, 84, 50)
COOKIE = (214, 158, 92)
COOKIE_DK = (146, 94, 48)
GLASS = (178, 222, 228)
CHEESE = (250, 199, 84)
DONUT = (240, 150, 170)
MOON = (250, 232, 170)
WHITE = (255, 252, 244)
HEART = (244, 114, 132)


class Canvas:
    """Tiny RGB rasteriser working in 1024-space, stored at SS scale."""

    def __init__(self):
        self.px = bytearray(W * H * 3)

    def _row(self, y, x0, x1, color):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        start = (y * W + x0) * 3
        self.px[start:start + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x, y, w, h, color):
        x0, y0 = int(x * SS), int(y * SS)
        x1, y1 = int((x + w) * SS) - 1, int((y + h) * SS) - 1
        for yy in range(y0, y1 + 1):
            self._row(yy, x0, x1, color)

    def poly(self, pts, color):
        p = [(x * SS, y * SS) for x, y in pts]
        ys = [q[1] for q in p]
        y0, y1 = int(min(ys)), int(max(ys))
        n = len(p)
        for yy in range(y0, y1 + 1):
            cy = yy + 0.5
            nodes = []
            for i in range(n):
                x1, y1 = p[i]
                x2, y2 = p[(i + 1) % n]
                if (y1 <= cy < y2) or (y2 <= cy < y1):
                    nodes.append(x1 + (cy - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._row(yy, int(nodes[i]), int(nodes[i + 1]), color)

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0):
        if rot:
            pts = []
            cr, sr = math.cos(rot), math.sin(rot)
            for i in range(56):
                a = 2 * math.pi * i / 56
                ex, ey = rx * math.cos(a), ry * math.sin(a)
                pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
            self.poly(pts, color)
            return
        y0 = int((cy - ry) * SS)
        y1 = int((cy + ry) * SS)
        for yy in range(y0, y1 + 1):
            dy = (yy + 0.5) / SS - cy
            t = 1.0 - (dy / ry) ** 2
            if t < 0:
                continue
            dx = rx * math.sqrt(t)
            self._row(yy, int((cx - dx) * SS), int((cx + dx) * SS), color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def line(self, pts, width, color):
        """Thick polyline: stamp circles along every segment."""
        r = width / 2.0
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            dist = math.hypot(x2 - x1, y2 - y1)
            steps = max(1, int(dist / max(2.0, r * 0.45)))
            for i in range(steps + 1):
                t = i / steps
                self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, color)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color):
        pts = []
        steps = 40
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.line(pts, width, color)

    def outlined_ellipse(self, cx, cy, rx, ry, color, rot=0.0, ow=5):
        self.ellipse(cx, cy, rx + ow, ry + ow, INK, rot)
        self.ellipse(cx, cy, rx, ry, color, rot)

    def outlined_poly(self, pts, color, ow=9):
        self.poly(pts, color)
        self.line(pts + [pts[0]], ow, INK)
        self.poly(pts, color)


def star(cv, cx, cy, r, color):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rad = r if i % 2 == 0 else r * 0.45
        pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    cv.poly(pts, color)


def heart(cv, cx, cy, s, color):
    pts = []
    for i in range(41):
        t = 2 * math.pi * i / 40
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t)
             - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + x * s / 16, cy - y * s / 16))
    cv.poly(pts, color)


def cookie(cv, cx, cy, r):
    cv.outlined_ellipse(cx, cy, r, r * 0.92, COOKIE, ow=4)
    for dx, dy in ((-0.4, -0.25), (0.3, -0.4), (0.05, 0.15),
                   (-0.35, 0.4), (0.45, 0.35)):
        cv.circle(cx + dx * r, cy + dy * r, max(3, r * 0.16), COOKIE_DK)


def draw():
    cv = Canvas()

    # ---- room ------------------------------------------------------------
    cv.rect(0, 0, 1024, 1024, WALL)
    for x in range(0, 1024, 128):                      # subtle wall panels
        cv.rect(x, 0, 4, 880, WALL_LT)
    # window with moon, top left: the intruder's way in, left ajar
    cv.outlined_poly([(56, 64), (252, 64), (252, 300), (56, 300)],
                     (16, 44, 62), ow=10)
    cv.circle(196, 128, 34, MOON)
    cv.circle(214, 116, 30, (16, 44, 62))
    for sx, sy in ((92, 104), (128, 176), (84, 232), (222, 224), (160, 262)):
        star(cv, sx, sy, 9, MOON)
    cv.line([(154, 64), (154, 300)], 8, INK)
    cv.line([(56, 182), (252, 182)], 8, INK)
    # hanging lamp over the counter
    cv.line([(806, 0), (806, 96)], 7, INK)
    cv.outlined_poly([(742, 168), (870, 168), (830, 96), (782, 96)],
                     COLLAR, ow=8)
    cv.circle(806, 178, 20, MOON)
    for a in (0.35, 0.7, 1.05, 1.4, 1.75, 2.1, 2.45, 2.8):
        cv.line([(806 + 52 * math.cos(a), 178 + 52 * math.sin(a)),
                 (806 + 74 * math.cos(a), 178 + 74 * math.sin(a))], 7, GOLD)

    # backsplash tiles above the counter
    cv.rect(548, 356, 476, 188, TILE)
    for x in range(548, 1024, 68):
        cv.line([(x, 356), (x, 544)], 4, WALL)
    for y in (404, 452, 500):
        cv.line([(548, y), (1024, y)], 4, WALL)

    # floor + rug
    cv.rect(0, 876, 1024, 148, FLOOR)
    for y in (912, 952, 992):
        cv.line([(0, y), (1024, y)], 5, FLOOR_DK)
    cv.ellipse(368, 946, 308, 58, RUG)
    cv.ellipse(368, 946, 252, 42, RUG_IN)

    # ---- counter ---------------------------------------------------------
    cv.rect(548, 584, 476, 296, CABINET)
    for x in (700, 856):
        cv.line([(x, 584), (x, 880)], 6, CABINET_DK)
    for x in (624, 778, 934):                          # cabinet doors
        cv.line([(x - 62, 626), (x + 62, 626), (x + 62, 838),
                  (x - 62, 838), (x - 62, 626)], 6, CABINET_DK)
        cv.circle(x + 44, 726, 9, GOLD)
    cv.rect(528, 536, 496, 50, SLAB)                   # wooden slab
    cv.rect(528, 576, 496, 10, SLAB_DK)
    cv.line([(528, 536), (1024, 536)], 7, INK)

    # ---- snacks already raided, on the slab ------------------------------
    # donut stack
    for i, (dx, dy) in enumerate(((876, 522), (884, 492))):
        cv.outlined_ellipse(dx, dy, 42, 24, COOKIE, ow=5)
        cv.ellipse(dx, dy - 5, 38, 19, DONUT if i else (150, 96, 60))
        cv.ellipse(dx, dy - 5, 13, 8, COOKIE)
    # a cupcake waiting its turn on the slab
    cv.outlined_poly([(916, 536), (928, 486), (976, 486), (988, 536)],
                     (120, 170, 200), ow=7)
    cv.outlined_ellipse(952, 478, 38, 26, DONUT, ow=6)
    cv.circle(952, 448, 14, COLLAR)

    # cookie jar, lid off, cookies visible through the glass
    cv.outlined_poly([(756, 536), (756, 404), (776, 380), (852, 380),
                      (872, 404), (872, 536)], GLASS, ow=8)
    for cx, cy in ((792, 496), (838, 502), (814, 452), (786, 420),
                   (844, 424)):
        cookie(cv, cx, cy, 27)
    cv.ellipse(814, 380, 58, 13, (140, 196, 206))
    cv.line([(756, 380), (872, 380)], 8, INK)
    # the lid, discarded on the slab
    cv.outlined_ellipse(700, 528, 44, 14, COLLAR, ow=6)
    cv.circle(700, 516, 11, GOLD)
    # spilled cookies + crumbs trailing toward the edge
    cookie(cv, 640, 520, 24)
    cookie(cv, 596, 530, 19)
    for cx, cy in ((668, 532), (618, 512), (566, 534), (726, 534)):
        cv.circle(cx, cy, 6, COOKIE_DK)

    # ---- the guard dog ---------------------------------------------------
    # wagging tail, with motion arcs: he could not be happier
    cv.line([(222, 792), (140, 742), (96, 652), (104, 566)], 54, INK)
    cv.line([(222, 792), (140, 742), (96, 652), (104, 566)], 42, DOG)
    cv.circle(104, 560, 24, CREAM)
    for a, b in (((34, 512), (66, 534)), ((26, 576), (58, 584)),
                 ((140, 500), (128, 536))):
        cv.line([a, b], 9, GOLD)

    # hind legs and big feet planted proudly apart
    cv.line([(292, 806), (272, 896)], 76, INK)
    cv.line([(292, 806), (272, 896)], 62, DOG)
    cv.line([(452, 806), (478, 896)], 76, INK)
    cv.line([(452, 806), (478, 896)], 62, DOG)
    cv.outlined_ellipse(258, 918, 66, 30, CREAM, ow=6)
    cv.outlined_ellipse(496, 918, 66, 30, CREAM, ow=6)
    for fx in (232, 262, 470, 500):
        cv.line([(fx, 900), (fx, 922)], 6, INK)

    # torso and cream belly
    cv.outlined_ellipse(368, 652, 178, 238, DOG, ow=7)
    cv.ellipse(368, 700, 116, 168, CREAM)

    # arms raised, presenting the raccoon like a trophy (drawn before him)
    cv.line([(492, 596), (572, 540), (652, 462)], 72, INK)
    cv.line([(492, 596), (572, 540), (652, 462)], 58, DOG)
    cv.line([(478, 700), (566, 632), (680, 548)], 72, INK)
    cv.line([(478, 700), (566, 632), (680, 548)], 58, (222, 148, 50))

    # ears, floppy with joy
    cv.outlined_ellipse(222, 372, 52, 118, DOG_DK, rot=0.28, ow=7)
    cv.outlined_ellipse(514, 372, 52, 118, DOG_DK, rot=-0.28, ow=7)
    cv.ellipse(230, 386, 28, 82, (170, 100, 34), rot=0.28)
    cv.ellipse(506, 386, 28, 82, (170, 100, 34), rot=-0.28)

    # head
    cv.outlined_ellipse(368, 348, 168, 150, DOG, ow=7)
    cv.ellipse(368, 282, 120, 62, (240, 178, 92))      # forehead sheen
    # guard cap, tilted, star badge: on duty and loving it
    cv.outlined_poly([(252, 268), (262, 196), (330, 158), (430, 158),
                      (492, 200), (496, 268)], CAP, ow=8)
    cv.outlined_ellipse(374, 272, 138, 26, (28, 50, 86), ow=6)
    star(cv, 374, 208, 30, GOLD)
    # muzzle, nose, beaming closed eyes, tongue out
    cv.outlined_ellipse(368, 420, 104, 76, CREAM, ow=6)
    cv.outlined_ellipse(368, 382, 40, 28, INK, ow=4)
    cv.ellipse(354, 372, 13, 8, (120, 128, 140))
    cv.arc(282, 344, 34, 26, math.radians(195), math.radians(345), 13, INK)
    cv.arc(454, 344, 34, 26, math.radians(195), math.radians(345), 13, INK)
    # huge open grin
    cv.poly([(300, 440), (436, 440), (420, 496), (368, 512), (316, 496)],
            (120, 44, 52))
    cv.line([(300, 440), (316, 496), (368, 512), (420, 496), (436, 440)],
            9, INK)
    cv.outlined_ellipse(384, 502, 34, 40, TONGUE, rot=-0.25, ow=5)
    cv.line([(384, 478), (390, 522)], 6, (205, 80, 98))
    cv.circle(262, 418, 24, PINK)                      # blush
    cv.circle(474, 418, 24, PINK)

    # collar with gold star badge
    cv.arc(368, 478, 128, 62, math.radians(18), math.radians(162), 34, INK)
    cv.arc(368, 478, 128, 62, math.radians(18), math.radians(162), 24, COLLAR)
    star(cv, 368, 552, 34, GOLD)
    cv.line([(368, 520), (368, 532)], 8, INK)

    # hearts: he adores his new partner
    heart(cv, 150, 420, 30, HEART)
    heart(cv, 586, 238, 24, HEART)
    heart(cv, 540, 150, 17, HEART)

    # ---- the tiny intruder, held aloft -----------------------------------
    # striped tail curling behind him
    tail_pts = [(622, 466), (562, 508), (512, 502), (486, 462),
                (492, 420)]
    cv.line(tail_pts, 54, INK)
    cv.line(tail_pts, 42, RAC)
    # dark bands across the tail, drawn as short runs along its path
    for a, b in (((578, 498), (566, 506)), ((518, 502), (506, 494)),
                 ((489, 438), (491, 424))):
        cv.line([a, b], 42, MASK)
    # loot sack over his shoulder, cookies poking out
    cv.outlined_ellipse(588, 352, 66, 84, SACK, rot=0.3, ow=7)
    cv.line([(548, 292), (626, 320)], 18, SACK_DK)
    cookie(cv, 560, 282, 25)
    cookie(cv, 606, 274, 21)
    cv.ellipse(580, 392, 34, 44, (168, 120, 78), rot=0.3)
    # body, leaning greedily toward the jar
    cv.outlined_ellipse(682, 412, 84, 72, RAC, rot=-0.35, ow=7)
    cv.ellipse(694, 434, 48, 40, (196, 202, 214), rot=-0.35)
    cv.line([(622, 372), (716, 462)], 15, SACK_DK)     # loot-sack strap
    # little legs kicking with delight
    cv.line([(648, 472), (618, 516)], 34, INK)
    cv.line([(648, 472), (618, 516)], 24, RAC_DK)
    cv.line([(716, 478), (724, 524)], 34, INK)
    cv.line([(716, 478), (724, 524)], 24, RAC_DK)
    cv.circle(614, 522, 17, MASK)
    cv.circle(726, 530, 17, MASK)
    # arm deep in the cookie jar, paw emerging with the prize
    cv.line([(742, 402), (792, 392)], 36, INK)
    cv.line([(742, 402), (792, 392)], 26, RAC)
    cookie(cv, 806, 386, 30)
    # other arm clutching a cookie to his belly: already looting
    cv.line([(642, 396), (622, 446)], 36, INK)
    cv.line([(642, 396), (622, 446)], 26, RAC)
    cookie(cv, 618, 458, 26)
    cv.circle(640, 442, 15, MASK)
    # head: mask, stuffed cheeks, smug closed eyes
    cv.outlined_ellipse(664, 316, 72, 62, RAC, ow=7)
    cv.outlined_poly([(612, 272), (624, 224), (656, 258)], RAC_DK, ow=7)
    cv.outlined_poly([(700, 258), (736, 226), (742, 278)], RAC_DK, ow=7)
    cv.poly([(622, 268), (630, 240), (648, 262)], PINK)
    cv.poly([(708, 260), (728, 242), (730, 270)], PINK)
    cv.ellipse(664, 322, 62, 40, MASK)                 # bandit mask
    cv.ellipse(664, 352, 46, 34, WHITE)                # muzzle + cheeks
    cv.circle(622, 350, 24, WHITE)
    cv.circle(706, 350, 24, WHITE)
    cv.arc(632, 318, 17, 13, math.radians(195), math.radians(345), 9, WHITE)
    cv.arc(696, 318, 17, 13, math.radians(195), math.radians(345), 9, WHITE)
    cv.outlined_ellipse(664, 340, 15, 11, INK, ow=3)
    cv.arc(664, 348, 26, 18, math.radians(25), math.radians(155), 8, INK)
    cookie(cv, 712, 372, 17)                           # one for the road

    # dog's paws cradling him from below (front-most, sells the lift)
    cv.outlined_ellipse(656, 478, 44, 30, CREAM, rot=-0.3, ow=6)
    cv.outlined_ellipse(692, 548, 46, 30, CREAM, rot=0.2, ow=6)
    for px, py in ((636, 464), (662, 458), (676, 536), (702, 532)):
        cv.line([(px, py), (px + 4, py + 18)], 6, INK)

    # his own kibble bowl, ignored on the floor: guard duty can wait
    cv.outlined_poly([(52, 972), (66, 930), (176, 930), (190, 972)],
                     COLLAR, ow=7)
    cv.ellipse(121, 930, 56, 13, (150, 96, 54))
    for bx, by in ((92, 926), (121, 920), (150, 926)):
        cv.circle(bx, by, 10, (122, 76, 42))
    cv.line([(100, 952), (142, 952)], 11, CREAM)
    for bx, by in ((98, 944), (98, 960), (144, 944), (144, 960)):
        cv.circle(bx, by, 8, CREAM)

    # sparkles of a job well done
    for sx, sy, sr in ((884, 300, 16), (540, 300, 13), (952, 368, 12)):
        star(cv, sx, sy, sr, GOLD)

    return cv


def downscale(cv):
    """Box-downscale the SS canvas to SIZE x SIZE RGB rows."""
    rows = []
    src = cv.px
    for y in range(SIZE):
        row = bytearray(SIZE * 3)
        base0 = (2 * y) * W * 3
        base1 = (2 * y + 1) * W * 3
        for x in range(SIZE):
            i0 = base0 + 6 * x
            i1 = base1 + 6 * x
            o = 3 * x
            row[o] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) // 4
            row[o + 1] = (src[i0 + 1] + src[i0 + 4]
                          + src[i1 + 1] + src[i1 + 4]) // 4
            row[o + 2] = (src[i0 + 2] + src[i0 + 5]
                          + src[i1 + 2] + src[i1 + 5]) // 4
        rows.append(bytes(row))
    return rows


def png_bytes(rows):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + row for row in rows)
    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
    except OSError:
        out_dir = "."
    data = png_bytes(downscale(draw()))
    with open(os.path.join(out_dir, "entry.png"), "wb") as fh:
        fh.write(data)


if __name__ == "__main__":
    main()
