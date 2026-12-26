#!/usr/bin/env python3
"""Wordless comedy picture: a tiny hamster hauling a giant croissant.

Pure standard library. A small scanline rasterizer draws the scene at
twice the final size, box-downsamples it for smooth edges, and writes
a 1024x1024 PNG to /output/entry.png (or ./entry.png locally).
No text, letters or symbols appear anywhere in the picture.
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2
W = SIZE * SS
H = SIZE * SS

canvas = bytearray(W * H * 3)


def blend(px, py, color, alpha):
    if px < 0 or py < 0 or px >= W or py >= H:
        return
    i = (py * W + px) * 3
    if alpha >= 1.0:
        canvas[i] = color[0]
        canvas[i + 1] = color[1]
        canvas[i + 2] = color[2]
    else:
        keep = 1.0 - alpha
        canvas[i] = int(canvas[i] * keep + color[0] * alpha)
        canvas[i + 1] = int(canvas[i + 1] * keep + color[1] * alpha)
        canvas[i + 2] = int(canvas[i + 2] * keep + color[2] * alpha)


def fill_poly(points, color, alpha=1.0):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    y0 = max(0, int(math.floor(min(ys))))
    y1 = min(H - 1, int(math.ceil(max(ys))))
    n = len(pts)
    for py in range(y0, y1 + 1):
        yc = py + 0.5
        hits = []
        for i in range(n):
            x1, y1e = pts[i]
            x2, y2e = pts[(i + 1) % n]
            if (y1e <= yc < y2e) or (y2e <= yc < y1e):
                hits.append(x1 + (yc - y1e) * (x2 - x1) / (y2e - y1e))
        hits.sort()
        for j in range(0, len(hits) - 1, 2):
            xa = max(0, int(math.ceil(hits[j] - 0.5)))
            xb = min(W - 1, int(math.floor(hits[j + 1] - 0.5)))
            if alpha >= 1.0:
                row = py * W * 3
                seg = bytes(color) * (xb - xa + 1)
                canvas[row + xa * 3: row + (xb + 1) * 3] = seg
            else:
                for px in range(xa, xb + 1):
                    blend(px, py, color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=1.0, rot=0.0, start=0.0, end=360.0):
    steps = 72
    pts = []
    cr, sr = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    for i in range(steps + 1):
        a = math.radians(start + (end - start) * i / steps)
        ex, ey = rx * math.cos(a), ry * math.sin(a)
        pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
    if end - start < 360.0:
        pts.append((cx, cy))
    fill_poly(pts, color, alpha)


def circle(cx, cy, r, color, alpha=1.0):
    ellipse(cx, cy, r, r, color, alpha)


def line(p1, p2, width, color, alpha=1.0):
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length * width / 2, dx / length * width / 2
    fill_poly([(p1[0] + nx, p1[1] + ny), (p2[0] + nx, p2[1] + ny),
               (p2[0] - nx, p2[1] - ny), (p1[0] - nx, p1[1] - ny)], color, alpha)
    circle(p1[0], p1[1], width / 2, color, alpha)
    circle(p2[0], p2[1], width / 2, color, alpha)


def curve(points, width, color, alpha=1.0):
    for i in range(len(points) - 1):
        line(points[i], points[i + 1], width, color, alpha)


def bezier(p0, p1, p2, p3, steps=28):
    out = []
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        out.append((u ** 3 * p0[0] + 3 * u * u * t * p1[0] +
                    3 * u * t * t * p2[0] + t ** 3 * p3[0],
                    u ** 3 * p0[1] + 3 * u * u * t * p1[1] +
                    3 * u * t * t * p2[1] + t ** 3 * p3[1]))
    return out


def rounded_rect(x, y, w, h, r, color, alpha=1.0):
    pts = []
    for cx, cy, a0 in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0),
                       (x + r, y + h - r, 90), (x + r, y + r, 180)):
        for i in range(13):
            a = math.radians(a0 + 90 * i / 12)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    fill_poly(pts, color, alpha)


def rect(x, y, w, h, color, alpha=1.0):
    fill_poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], color, alpha)


# ---------------------------------------------------------------- palette
CREAM = (250, 232, 200)
WALL_TOP = (253, 240, 214)
WALL_BOT = (246, 214, 170)
TILE = (168, 203, 188)
TILE_D = (140, 182, 166)
WOOD = (176, 122, 74)
WOOD_D = (140, 90, 52)
WOOD_L = (205, 155, 102)
INK = (74, 44, 30)
GOLD = (232, 164, 76)
GOLD_L = (247, 198, 110)
GOLD_D = (196, 116, 44)
CRUST = (160, 84, 34)
FUR = (244, 183, 110)
FUR_D = (214, 138, 72)
BELLY = (255, 240, 218)
PINK = (244, 150, 150)
RED = (205, 62, 52)
TEAL = (62, 128, 128)
SKY = (190, 226, 238)
SUN = (255, 214, 110)
WHITE = (255, 252, 244)


def background():
    for py in range(H):
        t = py / H
        col = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                    for i in range(3))
        row = py * W * 3
        canvas[row:row + W * 3] = bytes(col) * W
    # warm light wash from the window
    ellipse(250, 250, 430, 360, (255, 226, 160), 0.35)
    ellipse(250, 250, 280, 240, (255, 236, 190), 0.35)


def window():
    rounded_rect(78, 70, 300, 330, 26, WOOD_D)
    rounded_rect(94, 86, 268, 298, 18, SKY)
    circle(300, 150, 42, SUN)
    circle(300, 150, 58, SUN, 0.35)
    ellipse(170, 150, 62, 24, WHITE, 0.9)
    ellipse(215, 138, 44, 20, WHITE, 0.9)
    ellipse(168, 318, 72, 30, (150, 196, 150))
    ellipse(296, 330, 62, 34, (128, 182, 138))
    rect(220, 86, 14, 298, WOOD_D)
    rect(94, 226, 268, 14, WOOD_D)
    # sill with a little herb pot
    rounded_rect(62, 396, 332, 26, 10, WOOD)
    fill_poly([(300, 396), (356, 396), (346, 348), (310, 348)], (196, 96, 62))
    rect(302, 338, 52, 16, (170, 78, 50))
    for dx, dy, r in ((-16, -34, 20), (4, -48, 24), (24, -32, 19), (2, -22, 22)):
        circle(328 + dx, 338 + dy, r, (92, 160, 96))
    # checked curtain corners
    for side in (0, 1):
        x = 78 if side == 0 else 318
        fill_poly([(x, 70), (x + 60, 70), (x + 44, 250), (x + 16, 250)],
                  (232, 120, 104))
        for i in range(4):
            line((x + 8, 108 + i * 38), (x + 54 - i * 3, 108 + i * 38),
                 7, WHITE, 0.55)


def shelf_and_lamp():
    # pendant lamp, top right
    line((812, 0), (812, 96), 6, INK)
    fill_poly([(748, 168), (876, 168), (838, 92), (786, 92)], TEAL)
    ellipse(812, 170, 64, 14, (46, 100, 100))
    circle(812, 182, 22, SUN)
    ellipse(812, 210, 130, 90, SUN, 0.22)
    # shelf with jars (plain coloured glass, no labels)
    rounded_rect(560, 300, 390, 20, 8, WOOD)
    fill_poly([(596, 320), (620, 320), (596, 356)], WOOD_D)
    fill_poly([(880, 320), (904, 320), (904, 356)], WOOD_D)
    jars = [(596, 66, 92, (238, 190, 120)), (682, 54, 74, (214, 120, 96)),
            (754, 60, 86, (150, 196, 178)), (836, 50, 68, (240, 214, 150))]
    for x, w, h, col in jars:
        rounded_rect(x, 300 - h, w, h, 12, col)
        rounded_rect(x - 3, 300 - h - 16, w + 6, 20, 8, WOOD_D)
        rounded_rect(x + 8, 300 - h + 12, 12, h - 30, 6, WHITE, 0.45)


def backsplash_and_counter():
    # tile band
    rect(0, 470, 1024, 272, TILE)
    for row in range(4):
        y = 470 + row * 68
        offset = 64 if row % 2 else 0
        for col in range(-1, 9):
            x = col * 128 + offset
            rounded_rect(x + 5, y + 5, 118, 58, 10,
                         TILE_D if (row + col) % 3 == 0 else (182, 214, 200))
    rect(0, 462, 1024, 12, WOOD_D)
    # counter top and front
    fill_poly([(0, 742), (1024, 742), (1024, 800), (0, 800)], WOOD_L)
    rect(0, 800, 1024, 224, WOOD)
    for i in range(9):
        y = 762 + i * 30
        curve(bezier((0, y), (300, y + 7), (700, y - 7), (1024, y + 3)),
              4, WOOD_D, 0.35)
    rect(0, 742, 1024, 10, (226, 178, 126))
    # cabinet fronts below
    for x in (60, 390, 720):
        rounded_rect(x, 838, 250, 150, 14, (164, 110, 66))
        rounded_rect(x + 16, 854, 218, 118, 10, WOOD)
        circle(x + 125, 878, 10, WOOD_D)


def tiny_house():
    """The destination: a small arched door with warm light inside."""
    ellipse(118, 748, 96, 16, INK, 0.18)
    fill_poly([(52, 742), (52, 640), (118, 572), (184, 640), (184, 742)],
              (150, 96, 58))
    fill_poly([(38, 648), (118, 556), (198, 648), (176, 648), (118, 582),
               (60, 648)], RED)
    # arched doorway glowing
    pts = [(86, 742), (86, 668)]
    for i in range(17):
        a = math.radians(180 - 180 * i / 16)
        pts.append((118 + 32 * math.cos(a), 668 - 40 * math.sin(a)))
    pts.append((150, 742))
    fill_poly(pts, (255, 196, 96))
    fill_poly([(96, 742), (96, 676), (118, 640), (140, 676), (140, 742)],
              (255, 220, 140))
    circle(162, 640, 17, SKY)
    curve(bezier((145, 640), (162, 628), (179, 640), (179, 640)), 5, WOOD_D)
    line((162, 623), (162, 657), 5, WOOD_D)
    # welcome mat of woven stripes (no words, just stripes)
    fill_poly([(66, 742), (170, 742), (186, 762), (50, 762)], TEAL)
    for i in range(4):
        line((66 + i * 28, 744), (58 + i * 30, 760), 6, CREAM, 0.8)


def croissant():
    """Enormous segmented crescent, tips curving down, fat middle."""
    ellipse(676, 762, 320, 28, INK, 0.20)
    # tilted plate peeking out, left edge lifted by the drag
    ellipse(700, 748, 300, 38, WHITE, 1.0, rot=-4)
    ellipse(700, 742, 268, 30, (232, 238, 240), 1.0, rot=-4)
    ellipse(700, 740, 220, 22, (210, 224, 228), 1.0, rot=-4)

    # lobe centres along a crescent arc, fat in the middle, tips low
    lobes = [
        (424, 696, 56, 46, 42, GOLD_D),
        (490, 640, 88, 76, 30, GOLD),
        (578, 596, 114, 102, 15, GOLD_L),
        (680, 582, 128, 112, 0, GOLD),
        (782, 598, 114, 102, -15, GOLD_L),
        (866, 644, 86, 74, -30, GOLD),
        (928, 698, 54, 44, -42, GOLD_D),
    ]
    # dark outline pass, slightly larger
    for cx, cy, rx, ry, rot, _ in lobes:
        ellipse(cx, cy + 6, rx + 9, ry + 9, CRUST, 1.0, rot=rot)
    for cx, cy, rx, ry, rot, col in lobes:
        ellipse(cx, cy, rx, ry, col, 1.0, rot=rot)
        # baked highlight on the upper-left of each lobe
        ellipse(cx - rx * 0.28, cy - ry * 0.38, rx * 0.52, ry * 0.34,
                (255, 222, 150), 0.75, rot=rot)
        ellipse(cx - rx * 0.34, cy - ry * 0.48, rx * 0.26, ry * 0.16,
                (255, 240, 196), 0.8, rot=rot)
        # flaky layer arcs
        for k in (-0.35, 0.05, 0.45):
            pts = []
            for i in range(13):
                a = math.radians(-115 + 150 * i / 12)
                ex = rx * (0.82 + k * 0.18) * math.cos(a)
                ey = ry * (0.82 + k * 0.18) * math.sin(a)
                cr, sr = math.cos(math.radians(rot)), math.sin(math.radians(rot))
                pts.append((cx + ex * cr - ey * sr + k * rx * 0.5,
                            cy + ex * sr + ey * cr))
            curve(pts, 6, GOLD_D, 0.55)
    # seam shadows between lobes
    for sx, sy, rot in ((452, 668, 34), (536, 618, 24), (632, 590, 8),
                        (734, 590, -8), (828, 620, -24), (900, 672, -36)):
        dx = 62 * math.sin(math.radians(rot))
        dy = 62 * math.cos(math.radians(rot))
        curve(bezier((sx - dx * 0.4, sy - dy), (sx + 16, sy - dy * 0.3),
                     (sx + 16, sy + dy * 0.4), (sx - dx * 0.2, sy + dy)),
              9, CRUST, 0.65)
    # toasted speckles
    spots = [(560, 556), (640, 526), (720, 542), (800, 568), (500, 612),
             (880, 618), (668, 616), (596, 636), (764, 642)]
    for x, y in spots:
        ellipse(x, y, 16, 8, GOLD_D, 0.5, rot=-18)
    # steam curls: it is still warm from the oven
    for x, y, s in ((612, 462, 0.8), (706, 448, 1.0), (798, 464, 0.75)):
        pts = bezier((x, y), (x - 22 * s, y - 28 * s),
                     (x + 22 * s, y - 50 * s), (x, y - 76 * s))
        curve(pts, 10, WHITE, 0.8)
    # rocking motion arcs near the lifted left tip
    for r in (80, 114):
        pts = []
        for i in range(17):
            a = math.radians(150 + 78 * i / 16)
            pts.append((446 + r * math.cos(a), 692 + r * math.sin(a)))
        curve(pts, 8, TEAL, 0.8)


def rope():
    """Rope looped round the croissant's left lobe, taut to the paws."""
    pts = []
    for i in range(33):
        a = math.radians(-70 + 300 * i / 32)
        pts.append((490 + 94 * math.cos(a), 640 + 82 * math.sin(a)))
    curve(pts, 13, (150, 104, 62))
    curve(pts, 6, (196, 150, 96))
    # taut double strand to the hamster's paws, slight sag-free strain
    line((420, 650), (352, 640), 12, (150, 104, 62))
    line((424, 682), (354, 662), 12, (150, 104, 62))
    line((420, 650), (352, 640), 5, (205, 164, 110))
    line((424, 682), (354, 662), 5, (205, 164, 110))
    # rope twist ticks
    for t in (0.18, 0.38, 0.58, 0.78):
        x = 420 + (352 - 420) * t
        y = 650 + (640 - 650) * t
        line((x - 5, y - 7), (x + 5, y + 7), 4, (110, 74, 42))


def hamster():
    """Tiny, leaning back at full strain, feet braced and slipping."""
    ellipse(272, 756, 108, 16, INK, 0.20)
    # skid marks behind the heels
    for y, x1 in ((748, 150), (766, 132)):
        curve(bezier((x1, y), (196, y - 6), (238, y + 2), (282, y - 2)),
              7, WOOD_D, 0.55)
    # tail
    curve(bezier((196, 690), (160, 676), (148, 644), (168, 624)),
          15, FUR_D)
    circle(168, 622, 11, BELLY)
    # back leg braced straight, front leg bent, both feet flat
    line((252, 706), (196, 744), 30, FUR_D)
    ellipse(186, 748, 34, 14, FUR_D)
    for i in range(3):
        line((162 + i * 16, 740), (160 + i * 16, 754), 4, INK, 0.6)
    line((292, 712), (330, 742), 30, FUR)
    ellipse(344, 748, 36, 14, FUR)
    for i in range(3):
        line((330 + i * 16, 740), (330 + i * 16, 754), 4, INK, 0.6)
    # body leaning away from the croissant (top tilted left)
    ellipse(268, 642, 86, 98, FUR, 1.0, rot=24)
    ellipse(292, 664, 56, 72, BELLY, 1.0, rot=24)
    # back patch
    ellipse(222, 600, 46, 66, FUR_D, 0.85, rot=24)
    # head, cheeks puffed with effort
    circle(300, 548, 72, FUR)
    circle(252, 582, 40, FUR)          # left cheek pouch
    circle(348, 584, 42, FUR)          # right cheek pouch
    ellipse(300, 592, 52, 40, BELLY)
    # ears, flattened back with strain
    ellipse(246, 486, 30, 24, FUR_D, 1.0, rot=-32)
    ellipse(248, 488, 17, 12, PINK, 1.0, rot=-32)
    ellipse(350, 482, 30, 24, FUR_D, 1.0, rot=30)
    ellipse(348, 484, 17, 12, PINK, 1.0, rot=30)
    # red headband with flying knot tails
    curve(bezier((232, 524), (268, 478), (332, 476), (368, 522)), 26, RED)
    curve(bezier((232, 524), (268, 478), (332, 476), (368, 522)), 9,
          (232, 96, 84))
    circle(234, 520, 15, RED)
    curve(bezier((228, 524), (188, 506), (162, 516), (140, 496)), 15, RED)
    curve(bezier((228, 534), (192, 540), (168, 560), (142, 556)), 13, RED)
    # squeezed-shut determined eyes (chevron shapes)
    curve([(262, 540), (282, 552), (262, 564)], 9, INK)
    curve([(338, 540), (318, 552), (338, 564)], 9, INK)
    # brows angled down toward the middle
    line((254, 526), (288, 538), 10, INK)
    line((346, 526), (312, 538), 10, INK)
    # nose and gritted teeth
    ellipse(300, 578, 13, 9, (214, 92, 92))
    rounded_rect(278, 598, 44, 26, 7, WHITE)
    line((278, 611), (322, 611), 4, INK, 0.7)
    for i in range(3):
        line((289 + i * 11, 600), (289 + i * 11, 622), 4, INK, 0.7)
    curve([(278, 598), (322, 598), (322, 624), (278, 624), (278, 598)],
          4, INK, 0.8)
    # whiskers swept back
    for dy in (-8, 4, 16):
        curve(bezier((262, 584 + dy), (224, 578 + dy), (198, 586 + dy),
                     (176, 578 + dy)), 4, INK, 0.65)
        curve(bezier((338, 584 + dy), (372, 576 + dy), (396, 584 + dy),
                     (414, 574 + dy)), 4, INK, 0.65)
    # blush of effort
    ellipse(244, 596, 20, 12, PINK, 0.75)
    ellipse(356, 596, 20, 12, PINK, 0.75)
    # arms stretched forward, paws gripping the rope
    line((322, 640), (356, 646), 26, FUR)
    line((316, 668), (354, 660), 26, FUR_D)
    circle(358, 646, 17, BELLY)
    circle(358, 662, 17, BELLY)
    for i in range(3):
        curve(bezier((350, 634 + i * 9), (364, 632 + i * 9),
                     (370, 640 + i * 9), (364, 648 + i * 9)), 4, INK, 0.6)
    # sweat drops flying off
    for x, y, s, rot in ((196, 500, 1.0, -30), (404, 496, 0.85, 30),
                         (168, 566, 0.75, -55), (424, 572, 0.7, 55)):
        pts = []
        for i in range(21):
            a = math.radians(360 * i / 20)
            r = 15 * s * (0.72 + 0.5 * max(0.0, -math.sin(a)))
            pts.append((x + r * math.cos(a), y + r * math.sin(a) * 1.25))
        fill_poly(pts, (120, 196, 232))
        circle(x - 4 * s, y - 4 * s, 4 * s, WHITE, 0.9)
    # strain tremble marks around the body
    for x, y in ((176, 636), (160, 684), (386, 700)):
        curve([(x, y - 20), (x + 14, y), (x, y + 20)], 7, TEAL, 0.85)


def crumbs_and_extras():
    # crumb trail marking the slow progress across the counter
    trail = [(402, 756, 10), (452, 770, 13), (516, 758, 9), (586, 772, 12),
             (660, 760, 10), (738, 774, 13), (820, 762, 9), (894, 772, 11),
             (360, 776, 8), (946, 756, 8)]
    for x, y, r in trail:
        ellipse(x, y, r, r * 0.62, GOLD, 1.0, rot=12)
        ellipse(x - r * 0.3, y - r * 0.3, r * 0.45, r * 0.28, GOLD_L)
    # a jam jar watching from the right, lid askew
    ellipse(958, 748, 44, 10, INK, 0.18)
    rounded_rect(922, 648, 72, 96, 16, (198, 62, 74))
    rounded_rect(922, 648, 72, 30, 14, (222, 96, 104))
    rounded_rect(932, 662, 14, 66, 7, WHITE, 0.4)
    ellipse(950, 634, 42, 14, TEAL, 1.0, rot=-14)


def draw():
    background()
    window()
    shelf_and_lamp()
    backsplash_and_counter()
    tiny_house()
    croissant()
    rope()
    hamster()
    crumbs_and_extras()


def write_png(path):
    raw = bytearray()
    for y in range(SIZE):
        raw.append(0)
        for x in range(SIZE):
            acc = [0, 0, 0]
            for dy in range(SS):
                base = ((y * SS + dy) * W + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    acc[0] += canvas[i]
                    acc[1] += canvas[i + 1]
                    acc[2] += canvas[i + 2]
            n = SS * SS
            raw += bytes((acc[0] // n, acc[1] // n, acc[2] // n))

    def chunk(kind, data):
        body = kind + data
        return (struct.pack(">I", len(data)) + body +
                struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    draw()
    out = "/output/entry.png"
    try:
        os.makedirs("/output", exist_ok=True)
    except OSError:
        out = "entry.png"
    size = write_png(out)
    print(f"wrote {out} {SIZE}x{SIZE} {size} bytes")


if __name__ == "__main__":
    main()
