#!/usr/bin/env python3
"""Deny everything: a cat caught on the keyboard, paw still on the keys.

Pure-stdlib raster illustration: shapes are drawn into an RGB buffer with
anti-aliased edges and encoded as a 1024x1024 PNG. The only lettering is
the gibberish the cat typed on the monitor.
"""
import math
import os
import struct
import zlib

W = H = 1024
buf = bytearray(W * H * 3)
INK = (38, 34, 54)

# tiny 5x7 bitmap font for the on-screen gibberish
FONT = {
    "a": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "s": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "d": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "f": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "g": [".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."],
    "h": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "j": ["..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."],
    "k": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "l": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "w": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "e": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "r": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "t": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "u": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "i": [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "o": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "p": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    "x": ["#...#", ".#.#.", "..#..", "..#..", "..#..", ".#.#.", "#...#"],
    "c": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "v": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "b": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "n": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "m": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    ";": ["..##.", "..##.", ".....", "..##.", "..##.", "..#..", ".#..."],
    ",": [".....", ".....", ".....", ".....", "..##.", "..##.", ".#..."],
    ".": [".....", ".....", ".....", ".....", ".....", "..##.", "..##."],
    " ": ["....."] * 7,
}


def _blend(x, y, color, a):
    if a <= 0 or x < 0 or y < 0 or x >= W or y >= H:
        return
    i = (y * W + x) * 3
    if a >= 1:
        buf[i], buf[i + 1], buf[i + 2] = color
    else:
        buf[i] = int(buf[i] * (1 - a) + color[0] * a)
        buf[i + 1] = int(buf[i + 1] * (1 - a) + color[1] * a)
        buf[i + 2] = int(buf[i + 2] * (1 - a) + color[2] * a)


def gradient(top, bottom, y0=0, y1=H):
    for y in range(y0, y1):
        t = (y - y0) / max(1, y1 - y0 - 1)
        c = bytes(int(top[k] * (1 - t) + bottom[k] * t) for k in range(3))
        buf[y * W * 3:(y + 1) * W * 3] = c * W


def rect(x0, y0, x1, y1, color):
    x0, y0 = max(0, int(x0)), max(0, int(y0))
    x1, y1 = min(W, int(x1)), min(H, int(y1))
    seg = bytes(color) * (x1 - x0)
    for y in range(y0, y1):
        i = (y * W + x0) * 3
        buf[i:i + len(seg)] = seg


def ellipse(cx, cy, rx, ry, color, rot=0.0):
    cr, sr = math.cos(rot), math.sin(rot)
    ext = math.hypot(rx, ry) + 2
    for y in range(max(0, int(cy - ext)), min(H, int(cy + ext) + 1)):
        for x in range(max(0, int(cx - ext)), min(W, int(cx + ext) + 1)):
            dx, dy = x - cx, y - cy
            u = (dx * cr + dy * sr) / rx
            v = (-dx * sr + dy * cr) / ry
            d = math.sqrt(u * u + v * v)
            a = min(1.0, max(0.0, (1.0 - d) * min(rx, ry) / 1.6 + 0.5))
            if a:
                _blend(x, y, color, a)


def circle(cx, cy, r, color):
    ellipse(cx, cy, r, r, color)


def capsule(x1, y1, x2, y2, width, color):
    r = width / 2.0
    vx, vy = x2 - x1, y2 - y1
    length2 = vx * vx + vy * vy or 1.0
    for y in range(max(0, int(min(y1, y2) - r - 2)), min(H, int(max(y1, y2) + r) + 3)):
        for x in range(max(0, int(min(x1, x2) - r - 2)), min(W, int(max(x1, x2) + r) + 3)):
            t = max(0.0, min(1.0, ((x - x1) * vx + (y - y1) * vy) / length2))
            d = math.hypot(x - (x1 + t * vx), y - (y1 + t * vy))
            a = min(1.0, max(0.0, (r - d) / 1.6 + 0.5))
            if a:
                _blend(x, y, color, a)


def poly(points, color):
    ys = [p[1] for p in points]
    n = len(points)
    for y in range(max(0, int(min(ys))), min(H, int(max(ys)) + 1)):
        nodes = []
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) / (y2 - y1) * (x2 - x1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            rect(nodes[i], y, nodes[i + 1] + 1, y + 1, color)


def poly_outlined(points, color, width=9):
    poly(points, color)
    n = len(points)
    for i in range(n):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % n]
        capsule(x1, y1, x2, y2, width, INK)


def arc(cx, cy, r, a0, a1, width, color, ry=None):
    ry = r if ry is None else ry
    steps = max(8, int(abs(a1 - a0) * max(r, ry) / 6))
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        p = (cx + r * math.cos(a), cy + ry * math.sin(a))
        if prev:
            capsule(prev[0], prev[1], p[0], p[1], width, color)
        prev = p


def rrect(cx, cy, w, h, r, color):
    rect(cx - w / 2 + r, cy - h / 2, cx + w / 2 - r, cy + h / 2, color)
    rect(cx - w / 2, cy - h / 2 + r, cx + w / 2, cy + h / 2 - r, color)
    for sx in (-1, 1):
        for sy in (-1, 1):
            circle(cx + sx * (w / 2 - r), cy + sy * (h / 2 - r), r, color)


def text(x, y, s, scale, color):
    for ch in s:
        glyph = FONT.get(ch, FONT[" "])
        for gy, row in enumerate(glyph):
            for gx, cell in enumerate(row):
                if cell == "#":
                    rect(x + gx * scale, y + gy * scale,
                         x + (gx + 1) * scale - 1, y + (gy + 1) * scale - 1, color)
        x += 6 * scale


def drop(cx, cy, s, color):
    ellipse(cx, cy + s * 0.35, s * 0.62, s * 0.75, color)
    poly([(cx - s * 0.55, cy + s * 0.25), (cx + s * 0.55, cy + s * 0.25),
          (cx, cy - s * 1.15)], color)
    circle(cx - s * 0.2, cy + s * 0.35, s * 0.16, (255, 255, 255))


def draw():
    # ---- dim room lit by the monitor ----
    gradient((43, 48, 84), (30, 32, 58), 0, 760)
    gradient((122, 82, 58), (96, 62, 44), 760, H)      # desk
    capsule(0, 760, W, 760, 8, (70, 44, 32))
    for cx, cy, r in ((120, 130, 60), (905, 105, 44), (830, 640, 30)):
        circle(cx, cy, r, (58, 64, 104))               # soft wall blobs
    # picture frame, knocked crooked by somebody
    poly_outlined([(96, 96), (268, 66), (292, 216), (120, 246)], (150, 104, 66), 8)
    poly([(122, 112), (252, 90), (268, 202), (138, 224)], (96, 140, 170))
    circle(196, 146, 30, (255, 214, 110))

    # ---- monitor with the evidence glowing on it ----
    rrect(650, 306, 668, 452, 26, INK)
    rrect(650, 300, 648, 432, 22, (24, 26, 44))
    rrect(650, 292, 606, 386, 14, (16, 52, 66))        # screen
    rrect(650, 292, 606, 386, 14, (20, 66, 82))
    rect(368, 118, 932, 152, (30, 92, 110))            # title bar
    for i, c in enumerate(((240, 110, 110), (250, 200, 90), (120, 220, 150))):
        circle(398 + i * 34, 135, 10, c)
    # Gibberish sits in the screen area the cat does not cover, big enough
    # to read at thumbnail size; one full line runs across the top.
    text(392, 168, "asdfjkl;asdfjkl;as", 4, (140, 255, 190))
    lines = [
        "qwertyuiop",
        "pppppp;;;;",
        "jjjjjjjjjj",
        "asdfasdfas",
        "zxcvbnm,,,",
    ]
    for i, line in enumerate(lines):
        text(688, 216 + i * 50, line, 4,
             (140, 255, 190) if i % 2 == 0 else (170, 230, 255))
    rect(744, 216 + 5 * 50, 770, 216 + 5 * 50 + 30, (140, 255, 190))  # cursor block
    # a paw print stamped on the screen's bottom corner, clear of the text
    ellipse(884, 458, 20, 15, (190, 240, 255))
    for dx, dy in ((-26, -17), (-9, -24), (9, -24), (26, -17)):
        ellipse(884 + dx, 458 + dy, 8, 10, (190, 240, 255))
    poly([(610, 532), (690, 532), (716, 612), (584, 612)], (24, 26, 44))  # stand
    ellipse(650, 618, 110, 18, (24, 26, 44))

    # ---- oversized keyboard in the foreground ----
    poly_outlined([(150, 748), (874, 748), (990, 1006), (34, 1006)], (52, 56, 82), 10)
    poly([(150, 748), (874, 748), (990, 1006), (34, 1006)], (64, 70, 102))
    key_rows = [(772, 34, 150, 874), (820, 40, 128, 896),
                (876, 47, 102, 922), (942, 54, 72, 952)]
    for row, (ky, kh, x0, x1) in enumerate(key_rows):
        n = 11 - (row == 3)
        kw = (x1 - x0) / n
        for i in range(n):
            cx = x0 + kw * (i + 0.5)
            pressed = (row == 2 and i in (7, 8)) or (row == 3 and i == 2)
            rrect(cx, ky + kh / 2, kw - 12, kh - 9, 8,
                  (255, 196, 84) if pressed else (196, 204, 226))
            if not pressed:
                circle(cx, ky + kh / 2, 4, (130, 140, 170))
    rrect(512, 972, 330, 46, 10, (196, 204, 226))      # spacebar

    # spilled coffee and a dangling mouse: more evidence
    ellipse(118, 792, 74, 20, (90, 52, 30))
    poly_outlined([(52, 724), (112, 724), (102, 782), (62, 782)], (240, 110, 110), 7)
    arc(112, 752, 22, math.radians(-80), math.radians(80), 9, (240, 110, 110), ry=26)
    arc(940, 700, 90, math.radians(20), math.radians(150), 6, INK, ry=70)
    ellipse(946, 806, 34, 48, INK)
    ellipse(946, 806, 28, 42, (196, 204, 226))
    capsule(946, 770, 946, 800, 6, INK)

    # ================= THE CAT, caught mid-crime =================
    FUR, FUR_D, CREAM = (124, 138, 168), (92, 106, 138), (246, 244, 238)
    # tail curling round to hold the spacebar down
    arc(512, 800, 330, math.radians(18), math.radians(162), 56, INK, ry=150)
    arc(512, 800, 330, math.radians(18), math.radians(162), 42, FUR, ry=150)
    for deg in (40, 75, 110, 145):
        a = math.radians(deg)
        x, y = 512 + 330 * math.cos(a), 800 + 150 * math.sin(a)
        capsule(x - 12, y - 16, x + 12, y + 16, 12, FUR_D)
    ellipse(512, 962, 62, 30, INK)                     # tail tip on spacebar
    ellipse(512, 958, 54, 24, FUR)
    # body planted squarely on the keys
    ellipse(512, 668, 268, 232, INK)
    ellipse(512, 662, 259, 224, FUR)
    ellipse(512, 738, 158, 128, CREAM)                 # belly
    for sx in (-1, 1):                                 # side stripes
        for i in range(3):
            capsule(512 + sx * (196 - i * 8), 600 + i * 56,
                    512 + sx * (238 - i * 8), 632 + i * 56, 15, FUR_D)
    # raised paw: the universal "wasn't me" gesture, beans to camera
    capsule(330, 640, 222, 486, 76, INK)
    capsule(330, 640, 222, 486, 62, FUR)
    ellipse(208, 452, 66, 76, INK, rot=-0.25)
    ellipse(208, 452, 58, 68, FUR, rot=-0.25)
    ellipse(208, 470, 26, 20, (255, 170, 180))         # main bean
    for dx, dy in ((-36, -34), (-12, -46), (14, -46), (38, -32)):
        ellipse(208 + dx, 452 + dy, 12, 16, (255, 170, 180))
    for r in (86, 118):                                # denial wave arcs
        arc(208, 452, r, math.radians(160), math.radians(250), 9, (255, 214, 110))
    # head, turned to face whoever just walked in
    poly_outlined([(372, 330), (330, 176), (478, 262)], FUR)    # left ear
    poly_outlined([(552, 262), (694, 176), (654, 330)], FUR)    # right ear
    poly([(382, 302), (362, 214), (448, 266)], (255, 170, 180))
    poly([(580, 266), (662, 214), (644, 302)], (255, 170, 180))
    circle(512, 420, 196, INK)
    circle(512, 414, 188, FUR)
    for dx in (-64, 0, 64):
        capsule(512 + dx, 238, 512 + dx, 292, 16, FUR_D)
    ellipse(512, 512, 104, 70, CREAM)                  # muzzle
    ellipse(404, 478, 36, 22, (255, 176, 170))         # blush
    ellipse(620, 478, 36, 22, (255, 176, 170))
    # huge innocent eyes, pupils slid sideways toward the screen
    for cx in (436, 588):
        ellipse(cx, 416, 52, 60, (255, 255, 255))
        ellipse(cx, 416, 52, 60, INK)                  # rim pass, redrawn below
        ellipse(cx, 416, 46, 54, (255, 255, 255))
        circle(cx + 20, 424, 24, (30, 30, 44))
        circle(cx + 28, 414, 8, (255, 255, 255))
        circle(cx + 10, 436, 5, (255, 255, 255))
    # raised, pleading eyebrows
    arc(436, 348, 44, math.radians(195), math.radians(330), 11, INK, ry=30)
    arc(588, 348, 44, math.radians(210), math.radians(345), 11, INK, ry=30)
    poly([(494, 486), (530, 486), (512, 504)], (238, 110, 130))  # nose
    circle(512, 534, 17, INK)                          # tiny "o" of denial
    circle(512, 534, 11, (120, 50, 60))
    for sx, sy, ex, ey in ((414, 500, 300, 478), (414, 528, 304, 540),
                           (610, 500, 724, 478), (610, 528, 720, 540)):
        capsule(sx, sy, ex, ey, 6, (240, 244, 255))
    drop(276, 330, 24, (140, 205, 250))                # one guilty sweat drop
    # tilted halo: innocence, allegedly
    arc(512, 176, 108, 0, math.tau, 17, (250, 200, 70), ry=30)
    arc(512, 176, 108, math.radians(200), math.radians(340), 8, (255, 232, 150), ry=30)
    # planted paw, still pressing the glowing keys
    capsule(676, 700, 748, 846, 84, INK)
    capsule(676, 700, 748, 846, 70, FUR)
    ellipse(762, 884, 84, 52, INK, rot=0.18)
    ellipse(762, 878, 76, 45, FUR, rot=0.18)
    for dx in (-48, -16, 16, 48):
        capsule(762 + dx, 848, 762 + dx, 880, 9, FUR_D)
    for r in (26, 48):                                 # key-press shockwaves
        arc(762, 916, r + 40, math.radians(15), math.radians(165), 8,
            (255, 196, 84), ry=26)


def save(path):
    raw = b"".join(b"\x00" + bytes(buf[y * W * 3:(y + 1) * W * 3]) for y in range(H))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)


if __name__ == "__main__":
    draw()
    try:
        save("/output/entry.png")
    except OSError:
        save(os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", "entry.png"))
