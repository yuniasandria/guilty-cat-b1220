#!/usr/bin/env python3
"""Caught Red-Handed: The Guilty Cat.

Stdlib-only procedural illustration. Renders at 2x supersampling and
downscales to 1024x1024 for smooth anti-aliased edges, then writes a PNG
with a hand-rolled encoder to /output/entry.png (ENTRY_OUT overrides).
"""
import math
import os
import struct
import zlib

S = 2                 # supersampling factor
W = H = 1024
CW, CH = W * S, H * S
buf = bytearray(CW * CH * 3)


def clamp(v):
    return 0 if v < 0 else 255 if v > 255 else int(v)


def mix(a, b, t):
    return tuple(clamp(a[i] + (b[i] - a[i]) * t) for i in range(3))


def px(x, y, c):
    if 0 <= x < CW and 0 <= y < CH:
        i = (y * CW + x) * 3
        buf[i], buf[i + 1], buf[i + 2] = c


def blend_px(x, y, c, a):
    if 0 <= x < CW and 0 <= y < CH:
        i = (y * CW + x) * 3
        buf[i] = clamp(buf[i] * (1 - a) + c[0] * a)
        buf[i + 1] = clamp(buf[i + 1] * (1 - a) + c[1] * a)
        buf[i + 2] = clamp(buf[i + 2] * (1 - a) + c[2] * a)


def hline(x0, x1, y, c):
    if y < 0 or y >= CH:
        return
    x0, x1 = max(0, x0), min(CW - 1, x1)
    if x1 < x0:
        return
    row = bytes(c) * (x1 - x0 + 1)
    i = (y * CW + x0) * 3
    buf[i:i + len(row)] = row


def ellipse(cx, cy, rx, ry, c, top=None, bottom=None):
    """Filled ellipse; optional vertical gradient top->bottom."""
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        col = c
        if top is not None:
            col = mix(top, bottom, (t + 1) / 2)
        hline(int(cx - dx), int(cx + dx), y, col)


def ellipse_alpha(cx, cy, rx, ry, c, a):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        for x in range(int(cx - dx), int(cx + dx) + 1):
            blend_px(x, y, c, a)


def circle(cx, cy, r, c, top=None, bottom=None):
    ellipse(cx, cy, r, r, c, top, bottom)


def polygon(pts, c, top=None, bottom=None):
    pts = [(x * S, y * S) for x, y in pts]
    ys = [p[1] for p in pts]
    y0, y1 = int(min(ys)), int(max(ys))
    span = max(1, y1 - y0)
    for y in range(y0, y1 + 1):
        xs = []
        n = len(pts)
        for i in range(n):
            x1, yy1 = pts[i]
            x2, yy2 = pts[(i + 1) % n]
            if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                xs.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        col = c
        if top is not None:
            col = mix(top, bottom, (y - y0) / span)
        for i in range(0, len(xs) - 1, 2):
            hline(int(xs[i]), int(xs[i + 1]), y, col)


def thick_line(x0, y0, x1, y1, w, c):
    dist = math.hypot(x1 - x0, y1 - y0)
    steps = max(2, int(dist * 2))
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, w / 2, c)


def polyline(pts, w, c):
    for i in range(len(pts) - 1):
        thick_line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], w, c)


def arc(cx, cy, rx, ry, a0, a1, w, c):
    steps = 60
    prev = None
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            thick_line(prev[0], prev[1], p[0], p[1], w, c)
        prev = p


def rrect(x0, y0, x1, y1, r, c, top=None, bottom=None):
    polygon([(x0 + r, y0), (x1 - r, y0), (x1, y0 + r), (x1, y1 - r),
             (x1 - r, y1), (x0 + r, y1), (x0, y1 - r), (x0, y0 + r)],
            c, top, bottom)


# ---- palette -------------------------------------------------------------
INK = (43, 30, 32)
ORANGE = (245, 145, 55)
ORANGE_L = (255, 183, 92)
ORANGE_D = (205, 100, 32)
STRIPE = (190, 86, 26)
CREAM = (255, 238, 205)
PINK = (244, 120, 140)
COFFEE = (74, 42, 22)
COFFEE_L = (122, 74, 38)
RED = (214, 48, 55)
RED_D = (160, 28, 38)
TEAL = (38, 128, 128)


def background():
    # warm kitchen wall, vertical gradient
    for y in range(CH):
        t = y / CH
        c = mix((255, 226, 178), (250, 196, 140), t) if t < 0.72 else (0, 0, 0)
        if t < 0.72:
            hline(0, CW - 1, y, c)
    # soft window light blob, upper left
    ellipse_alpha(210, 180, 330, 240, (255, 250, 220), 0.35)
    # hanging picture frame, upper right (tilted by the commotion)
    polygon([(760, 70), (965, 105), (940, 270), (735, 235)], (120, 74, 44))
    polygon([(778, 92), (942, 120), (922, 248), (758, 220)], (255, 244, 214))
    # tiny fish in the picture
    ellipse(850, 172, 52, 24, TEAL)
    polygon([(895, 172), (928, 148), (928, 196)], TEAL)
    circle(822, 166, 5, INK)
    # table
    for y in range(int(730 * S), CH):
        t = (y / S - 730) / 294
        hline(0, CW - 1, y, mix((172, 106, 58), (128, 72, 36), t))
    hline(0, CW - 1, int(730 * S), (96, 54, 28))
    hline(0, CW - 1, int(733 * S), (210, 144, 88))
    for yy in (800, 880, 960):
        for x in range(0, CW):
            if (x // S + yy) % 3:
                blend_px(x, yy * S, (90, 50, 26), 0.35)
    # contact shadow under cat + mug
    ellipse_alpha(470, 905, 380, 62, (60, 30, 16), 0.22)
    ellipse_alpha(800, 895, 190, 42, (60, 30, 16), 0.18)


def coffee_spill():
    # glossy puddle spreading from the mug toward the viewer
    ellipse(800, 892, 225, 66, COFFEE, (140, 88, 44), (52, 29, 15))
    ellipse(645, 918, 135, 44, COFFEE, (140, 88, 44), (52, 29, 15))
    ellipse(905, 845, 95, 34, COFFEE, COFFEE_L, (52, 29, 15))
    ellipse(760, 862, 130, 30, COFFEE_L)
    # shine streaks
    ellipse_alpha(720, 868, 70, 10, (255, 220, 180), 0.45)
    ellipse_alpha(860, 888, 48, 8, (255, 220, 180), 0.35)
    # splashes
    for (x, y, r) in [(585, 855, 13), (620, 825, 9), (955, 905, 15),
                      (985, 855, 10), (700, 955, 12), (880, 950, 9),
                      (555, 895, 8), (1000, 925, 7)]:
        ellipse(x, y, r, r * 0.55, COFFEE)
    # caffeinated paw prints tiptoeing away to the left
    for (x, y, s) in [(640, 962, 1.0), (520, 982, 0.92), (405, 962, 0.84),
                      (295, 984, 0.76)]:
        ellipse(x, y, 20 * s, 15 * s, COFFEE)
        for dx, dy in [(-20, -16), (-7, -22), (7, -22), (20, -16)]:
            ellipse(x + dx * s, y + dy * s, 7 * s, 9 * s, COFFEE)


def mug():
    # knocked-over red mug lying on its side, mouth facing left-down,
    # handle up; drawn as rotated shapes around (800, 790)
    # handle (behind body)
    arc(838, 712, 52, 44, -160, 130, 26, RED_D)
    arc(838, 712, 52, 44, -160, 130, 14, RED)
    # body: trapezoid wider at the mouth (left)
    polygon([(700, 712), (905, 742), (895, 862), (692, 838)],
            RED, (238, 84, 88), RED_D)
    # base end (right)
    ellipse(898, 802, 26, 60, RED_D)
    ellipse(902, 802, 16, 46, (196, 40, 48))
    # mouth rim + dark coffee inside
    ellipse(697, 775, 34, 64, (255, 244, 230))
    ellipse(694, 775, 25, 54, (46, 26, 14))
    ellipse(688, 748, 13, 22, COFFEE_L)
    # white stripe + shine
    polygon([(770, 726), (800, 730), (794, 852), (764, 848)], (255, 240, 220))
    ellipse_alpha(745, 760, 16, 42, (255, 255, 255), 0.35)
    # last drips falling from the rim
    for (x, y, r) in [(672, 852, 9), (700, 868, 7)]:
        polygon([(x, y - r * 2), (x - r, y + r), (x + r, y + r)], COFFEE)
        circle(x, y + r * 0.4, r * 0.9, COFFEE)
    # steam curls rising from the spill
    for x0 in (740, 820):
        pts = [(x0 + 18 * math.sin(t * 2.6), 800 - t * 120)
               for t in [i / 24 for i in range(25)]]
        polyline(pts, 13, (255, 248, 235))


def tail():
    # puffed-up tail curling around the left side, striped
    pts = [(235, 855), (140, 830), (95, 745), (105, 640), (165, 565)]
    polyline(pts, 92, ORANGE_D)
    polyline(pts, 76, ORANGE)
    for (x, y) in [(128, 790), (105, 700), (128, 612)]:
        thick_line(x - 34, y + 14, x + 30, y - 18, 20, STRIPE)
    circle(168, 560, 44, ORANGE_L)


def cat_body():
    # sitting body, big and dominant
    ellipse(440, 700, 265, 235, ORANGE, ORANGE_L, ORANGE_D)
    # haunches
    ellipse(245, 810, 105, 120, ORANGE, ORANGE_L, ORANGE_D)
    ellipse(640, 810, 105, 120, ORANGE, ORANGE_L, ORANGE_D)
    # cream belly
    ellipse(440, 745, 150, 165, CREAM, (255, 246, 224), (246, 214, 168))
    # side stripes
    for (x0, y0, x1, y1) in [(215, 640, 285, 665), (205, 715, 280, 730),
                             (665, 640, 595, 665), (675, 715, 600, 730)]:
        thick_line(x0, y0, x1, y1, 22, STRIPE)
    # hind paws peeking out at the base, toe beans up
    for cx in (300, 585):
        ellipse(cx, 918, 72, 34, ORANGE_L)
        for dx in (-34, 0, 34):
            thick_line(cx + dx, 900, cx + dx, 922, 7, STRIPE)
    # left front leg: raised, pointing AWAY from the mug ("that way!")
    thick_line(355, 715, 205, 640, 78, ORANGE_D)
    thick_line(355, 715, 205, 640, 62, ORANGE)
    circle(198, 635, 44, ORANGE_L)
    for dx, dy in [(-26, -22), (0, -34), (26, -22)]:
        circle(198 + dx, 635 + dy, 15, ORANGE_L)
    ellipse(198, 642, 17, 13, PINK)
    # right front leg: stretched out toward the mug (paw drawn later,
    # on top of the mug, so it reads as still touching it)
    thick_line(545, 705, 712, 735, 78, ORANGE_D)
    thick_line(545, 705, 712, 735, 62, ORANGE)


def cat_head():
    cx, cy = 440, 375
    # flattened airplane ears, pinned sideways
    polygon([(cx - 150, cy - 150), (cx - 330, cy - 95), (cx - 205, cy - 25)],
             ORANGE_D)
    polygon([(cx + 150, cy - 150), (cx + 330, cy - 95), (cx + 205, cy - 25)],
             ORANGE_D)
    polygon([(cx - 175, cy - 128), (cx - 295, cy - 95), (cx - 208, cy - 48)],
             PINK)
    polygon([(cx + 175, cy - 128), (cx + 295, cy - 95), (cx + 208, cy - 48)],
             PINK)
    # head
    circle(cx, cy, 238, ORANGE, ORANGE_L, ORANGE_D)
    # cheek fluff
    for sx in (-1, 1):
        polygon([(cx + sx * 215, cy + 40), (cx + sx * 285, cy + 95),
                 (cx + sx * 205, cy + 120)], ORANGE)
        polygon([(cx + sx * 200, cy + 115), (cx + sx * 262, cy + 175),
                 (cx + sx * 180, cy + 185)], ORANGE_D)
    # forehead stripes
    for dx, ln in [(-95, 62), (-34, 78), (34, 78), (95, 62)]:
        thick_line(cx + dx, cy - 225, cx + dx * 0.92, cy - 225 + ln, 24, STRIPE)
    # cream muzzle
    ellipse(cx, cy + 118, 132, 88, CREAM, (255, 246, 224), (246, 214, 168))
    # blush of shame
    ellipse_alpha(cx - 168, cy + 82, 46, 26, (250, 110, 110), 0.5)
    ellipse_alpha(cx + 168, cy + 82, 46, 26, (250, 110, 110), 0.5)
    # huge guilty eyes, pupils slid hard LEFT, away from the mug
    for sx in (-1, 1):
        ex = cx + sx * 102
        ellipse(ex, cy - 18, 66, 80, (255, 255, 252))
        ellipse(ex, cy - 18, 66, 80, (255, 255, 252))
        # upper lid line, drooping
        arc(ex, cy - 30, 66, 72, 185, 355, 10, INK)
        # iris + pupil looking away (left and up)
        circle(ex - 34, cy - 34, 30, (64, 150, 90))
        circle(ex - 38, cy - 36, 17, INK)
        circle(ex - 46, cy - 48, 7, (255, 255, 255))
        circle(ex - 26, cy - 22, 4, (255, 255, 255))
    # raised, slanted guilty brows
    thick_line(cx - 172, cy - 128, cx - 58, cy - 162, 17, INK)
    thick_line(cx + 172, cy - 128, cx + 58, cy - 162, 17, INK)
    # nose
    polygon([(cx - 30, cy + 66), (cx + 30, cy + 66), (cx, cy + 96)], PINK)
    ellipse_alpha(cx - 10, cy + 72, 10, 5, (255, 255, 255), 0.7)
    # wavy guilty mouth, teeth gritted on one side
    pts = [(cx - 78 + i * 13, cy + 128 + (10 if i % 2 else -6))
           for i in range(13)]
    polyline(pts, 10, INK)
    # one fang poking out
    polygon([(cx + 52, cy + 124), (cx + 72, cy + 124), (cx + 62, cy + 152)],
             (255, 255, 250))
    # whiskers, drooping
    for sx in (-1, 1):
        for dy, droop in [(-6, 26), (22, 44), (50, 62)]:
            thick_line(cx + sx * 105, cy + 82 + dy,
                       cx + sx * 300, cy + 82 + dy + droop, 6, (255, 250, 238))
    # flying sweat drops
    for (x, y, r, tilt) in [(cx - 285, cy - 165, 20, -1), (cx + 292, cy - 150, 17, 1),
                            (cx - 315, cy - 60, 14, -1), (cx + 318, cy - 45, 13, 1)]:
        polygon([(x + tilt * r * 0.7, y - r * 2.1), (x - r, y + r * 0.6),
                 (x + r, y + r * 0.6)], (110, 195, 240))
        circle(x, y + r * 0.35, r * 0.92, (110, 195, 240))
        circle(x - r * 0.3, y, r * 0.3, (225, 246, 255))


FONT = {
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    "'": ["00100", "00100", "01000", "00000", "00000", "00000", "00000"],
    " ": ["00000"] * 7,
}


def speech_bubble():
    # "WASN'T ME!" — the whole defence, in a bubble top-left
    bx, by = 252, 92
    polygon([(318, 138), (408, 222), (272, 152)], (255, 255, 252))
    ellipse(bx, by, 205, 74, INK)
    ellipse(bx, by, 196, 66, (255, 255, 252))
    text = "WASN'T ME!"
    scale = 6
    tw = len(text) * 6 * scale
    x = bx - tw // 2
    y = by - 7 * scale // 2
    for ch in text:
        glyph = FONT[ch]
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    for yy in range(scale * S):
                        hline((x + gx * scale) * S,
                              (x + (gx + 1) * scale) * S - 1,
                              (y + gy * scale) * S + yy, INK)
        x += 6 * scale


def render():
    background()
    coffee_spill()
    tail()
    cat_body()
    mug()
    # the guilty paw, still resting on top of the fallen mug
    circle(726, 732, 42, ORANGE_L)
    for dx, dy in [(34, -14), (40, 10), (30, 30)]:
        circle(726 + dx, 732 + dy, 14, ORANGE_L)
    ellipse_alpha(742, 750, 26, 15, COFFEE, 0.8)
    cat_head()
    speech_bubble()


def downscale():
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            r = g = b = 0
            for dy in range(S):
                base = ((y * S + dy) * CW + x * S) * 3
                for dx in range(S):
                    i = base + dx * 3
                    r += buf[i]
                    g += buf[i + 1]
                    b += buf[i + 2]
            o = (y * W + x) * 3
            n = S * S
            out[o], out[o + 1], out[o + 2] = r // n, g // n, b // n
    return bytes(out)


def write_png(path, rgb):
    raw = b"".join(b"\x00" + rgb[y * W * 3:(y + 1) * W * 3]
                   for y in range(H))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)


def main():
    render()
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    write_png(out, downscale())


if __name__ == "__main__":
    main()
