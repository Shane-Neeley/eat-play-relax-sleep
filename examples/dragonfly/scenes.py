"""The pond. Draw articulated specimens, a floating lens and a field log."""

import json
import sys
from functools import lru_cache
from pathlib import Path
from math import sin, cos, pi
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
W, H = 1080, 1920
INK = "#092736"
PAPER = "#fff3d3"
GOLD = "#ffcd4d"
RED = "#d94327"
MINT = "#77ead1"


def background():
    """Use the local art plate or draw a minimal pond for the standalone example."""
    plate = ROOT / "pond.png"
    if plate.exists():
        with Image.open(plate) as src:
            return src.convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (W, H), "#ffaf73")
    pen = ImageDraw.Draw(canvas)
    pen.ellipse((758, 75, 1000, 317), "#ffe5a4")
    for i, c in enumerate(("#908588", "#536673", "#244855")):
        ridge = [
            (x, 470 + i * 83 + 82 * sin(x / 130 + i) + 16 * cos(x / 14))
            for x in range(0, 1100, 5)
        ]
        pen.polygon([(0, 770)] + ridge + [(W, 770)], c)
    pen.rectangle((0, 660, W, 770), "#467d84")
    for y in range(770, H):
        k = (y - 770) / (H - 770)
        pen.line((0, y, W, y), (12, int(131 - 94 * k), int(133 - 75 * k)))
    pen.line((0, 770, W, 770), PAPER, 6)
    for j in range(20):
        x = j * 58
        pen.ellipse((x - 65, 1750 + 70 * sin(j), x + 80, 1980), "#183b47", INK, 6)
    return canvas


BACK = background()


def smooth(u):
    u = max(0, min(1, u))
    return u * u * (3 - 2 * u)


@lru_cache(None)
def font(size, kind):
    return ImageFont.truetype(
        "/System/Library/Fonts/Supplemental/"
        + [
            "Arial Black.ttf",
            "DIN Condensed Bold.ttf",
            "Arial Bold.ttf",
            "Georgia Bold Italic.ttf",
        ][kind],
        size,
    )


def text(x, y, s, size, fill=PAPER, kind=0, border=0, limit=870):
    f = font(size, kind)
    if f.getlength(s) > limit:
        f = font(int(size * limit / f.getlength(s)), kind)
    d.text(
        (x, y), s, font=f, anchor="mm", fill=fill, stroke_width=border, stroke_fill=INK
    )


def box(x, y, w, h, c=PAPER, r=22, sw=5):
    d.rounded_rectangle((x - w / 2, y - h / 2, x + w / 2, y + h / 2), r, c, INK, sw)


def pill(x, y, s, c=GOLD, size=38):
    box(x, y, font(size, 0).getlength(s) + 62, size + 42, c, 38)
    text(x, y - 2, s, size, INK)


def oval(x, y, w, h, c, line=INK, sw=4):
    d.ellipse((x - w, y - h, x + w, y + h), c, line, sw)


def line(p, c=INK, w=5):
    d.line(p, fill=c, width=w, joint="curve")


def poly(p, c, sw=3):
    d.polygon(p, c)
    line(p + [p[0]], INK, sw)


def nymph(x, y, z, t, a=0):
    # Dorsal view. Femur, tibia and tarsus pivot independently.
    def p(u, v):
        return (x + z * (u * cos(a) - v * sin(a)), y + z * (v * cos(a) + u * sin(a)))

    def dot(u, v, r, h, c, sw=3):
        oval(*p(u, v), r * z, h * z, c, INK, max(1, round(sw * z)))

    def shape(coords, c, w=3):
        poly([p(u, v) for u, v in coords], c, max(1, int(z * w)))

    for side in (-1, 1):
        for j in range(3):
            q = sin(4 * t + pi * j + side * 1.6)
            b = -58 + j * 33
            path = [
                p(side * 28, b),
                p(side * (88 + 18 * j), b - 40 + 34 * j + q * 7),
                p(side * (123 + 14 * j + q * 9), b - 93 + 81 * j + 13 * q),
                p(side * (149 + 13 * j + q * 13), b - 99 + 84 * j + 10 * q),
            ]
            for w, col in [(16, INK), (9, "#b6792e"), (3, "#ffcf67")]:
                line(path, col, max(1, round(w * z)))
            dot(side * (88 + 18 * j), b - 40 + 34 * j + q * 7, 8, 8, "#f8c560", 2)
        line(
            [
                p(side * 25, -111),
                p(side * 38, -145),
                p(side * (55 + 4 * sin(t * 3)), -162),
            ],
            INK,
            max(1, int(4 * z)),
        )
    for k in range(10):
        v = 150 - 15 * k
        r = [10, 18, 28, 36, 43, 49, 52, 54, 51, 49][k]
        shape(
            [
                (-r, v - 16),
                (0, v - 26),
                (r, v - 16),
                (r * 0.9, v + 3),
                (0, v + 12),
                (-r * 0.9, v + 3),
            ],
            ["#b07532", "#cb913d"][k % 2],
        )
        dot(0, v - 3, 4, 6, "#442e22", 1)
        for s in (-1, 1):
            dot(s * r * 0.62, v - 5, 3, 3, "#ffe389", 0)
    dot(0, -32, 55, 61, "#916635")
    for s in (-1, 1):
        for h in (0, 16):
            shape(
                [
                    (s * (39 - h), -60),
                    (s * (58 - h), -29),
                    (s * (44 - h), 47 - h),
                    (s * (23 - h), 19),
                    (s * (14 - h / 2), -35),
                ],
                "#d59c48" if h else "#967239",
            )
            line(
                [p(s * (33 - h), -40), p(s * (41 - h), 22 - h)],
                "#ffe29a",
                max(1, int(z * 3)),
            )
    shape(
        [
            (-63, -112),
            (-36, -132),
            (36, -132),
            (63, -112),
            (51, -75),
            (22, -66),
            (-22, -66),
            (-51, -75),
        ],
        "#c98c37",
        5,
    )
    for s in (-1, 1):
        dot(49 * s, -106, 21, 26, "#4d4427", 4)
        dot(51 * s, -107, 13, 17, "#12292a", 2)
        dot(51 * s - 5, -114, 5, 6, "#fff6d4", 0)
        line(
            [p(s * 8, -78), p(s * 21, -87), p(s * 19, -102)],
            "#694726",
            max(1, int(4 * z)),
        )


def adult(x, y, z, t, blue=False):
    def p(u, v):
        return (x + u * z, y + v * z)

    for s in [-1, 1]:
        for j in range(3):
            line(
                [p(0, -20 + j * 14), p(35 * s, -45 + j * 36), p(47 * s, -33 + j * 36)],
                INK,
                max(2, int(4 * z)),
            )
        for j in (1, -1):
            stretch = 0.93 + 0.07 * cos(t * 11 + j * 0.5)

            def wing(u, v, s=s, stretch=stretch, j=j):
                return p(s * u * stretch, v - 22 + j * (u * 0.25 + 14))

            path = [
                wing(u, v)
                for u, v in [
                    (8, -6),
                    (52, -23),
                    (124, -24),
                    (178, -15),
                    (192, -4),
                    (186, 9),
                    (151, 18),
                    (80, 20),
                    (20, 11),
                ]
            ]
            poly(path, "#d9f5ed", max(2, int(3 * z)))
            line(
                [wing(14, 1), wing(126, -5), wing(184, -4)],
                "#367377",
                max(1, int(2 * z)),
            )
            for u in range(38, 175, 13):
                line(
                    [wing(u, -14), wing(u - 10, 0), wing(u + 4, 14)],
                    "#649d99",
                    max(1, int(z)),
                )
            line([wing(145, -18), wing(167, -15)], INK, max(2, int(6 * z)))
    for j in range(10):
        oval(
            *p(0, 9 + j * 14),
            z * (10 - j * 0.46),
            z * 11,
            "#58bad2" if blue else "#ed5330",
            INK,
            max(1, int(2 * z)),
        )
    oval(
        *p(0, -17), z * 21, z * 34, "#288992" if blue else RED, INK, max(2, int(4 * z))
    )
    for s in [-1, 1]:
        oval(
            *p(13 * s, -52),
            z * 15,
            z * 16,
            "#187c7b" if blue else "#9e321e",
            INK,
            max(2, int(3 * z)),
        )
        oval(*p(13 * s - 3, -58), 4 * z, 4 * z, PAPER, None, 1)


def duck(x, y, z, t):
    def p(a, b):
        return x + z * a, y + z * b

    def e(a, b, w, h, c):
        oval(*p(a, b), w * z, h * z, c, INK, 3)

    for s in (-1, 1):
        k = sin(5 * t + s * 1.6)
        line(
            [p(s * 15, 0), p(14 * k + 10 * s, 18), p(24 * k + 15 * s, 30)], "#91472c", 5
        )
        poly(
            [
                p(24 * k + 15 * s, 30),
                p(24 * k + 15 * s - 15, 37),
                p(24 * k + 15 * s + 12, 38),
            ],
            "#ff943a",
            2,
        )
    poly([p(-35, -22), p(-104, -53), p(-83, -15)], "#50392e")
    e(0, -21, 82, 34, "#d9c5a0")
    e(44, -31, 36, 39, "#904729")
    e(52, -58, 24, 17, PAPER)
    e(52, -81, 33, 32, "#175b50")
    poly([p(73, -83), p(112, -74), p(107, -68), p(73, -68)], GOLD)
    e(63, -89, 5, 5, INK)
    e(-17, -26, 51, 20, "#866c52")
    line([p(-43, -20), p(-12, -19), p(14, -28)], "#243b5d", 9)
    line([p(-108, 2), p(100, 2)], "#fff6c2", 4)


def world(t):
    global im, d
    im = BACK.copy()
    d = ImageDraw.Draw(im, "RGBA")
    for j in range(50):
        x = (j * 173 + 17 * t) % 1100
        y = 661 + (j * 73) % 102
        line([(x, y), (x + 18 + 14 * sin(t * 2 + j), y)], (255, 233, 157, 115), 2)
    for j in range(52):
        x = 40 + j * 173 % 1000 + 12 * sin(j + t)
        y = 1800 - ((j * 129 + t * (23 + j % 10 * 3)) % 1018)
        r = 2 + j % 7
        oval(x, y, r, r, None, (184, 255, 235, 88), 2)
        if r > 5:
            oval(x - 2, y - 3, 1, 1, (250, 255, 230, 144), None)
    duck(-120 + (340 + t * 48) % 1370, 764 + 3 * sin(t * 3), 1.22, t)
    for j in range(3):
        x = 500 + ((t * 26 + 130 * j) % 790) - 385
        y = 166 + 32 * j + 14 * sin(j + t)
        h = 10 * sin(5 * t + j)
        line([(x - 18, y - h), (x, y + 5), (x + 18, y - h)], INK, 4)


def lens(x, y, r, t):
    line([(x + r * 0.65, y + r * 0.65), (x + r * 1.11, y + r * 1.11)], INK, 66)
    line([(x + r * 0.65, y + r * 0.65), (x + r * 1.11, y + r * 1.11)], "#be612c", 41)
    oval(x, y, r, r, "#165257", INK, 15)
    oval(x, y, r - 14, r - 14, "#226b69", GOLD, 9)
    d.arc((x - r + 37, y - r + 37, x + r - 37, y + r - 37), 202, 275, "#91d7bf", 7)
    nymph(x, y, r / 226, t)


def heading(s, sub, light=False):
    pill(520, 257, sub)
    if not voice_focus:
        text(520, 389, s, 106, PAPER, 0, 9, 902)


def logbook(y, h):
    box(524, y + 13, 852, h, INK, 37)
    box(516, y, 852, h, PAPER, 37)
    for j in range(9):
        x = 175 + j * 85
        oval(x, y - h / 2 + 27, 10, 10, INK, None)
        line([(x, y - h / 2 + 26), (x, y - h / 2 - 16)], INK, 10)


def draw(i, u, t):
    global voice_focus
    voice_focus = i in (0, 1, 2, 3, 11, 12, 13, 14)
    world(t)
    # Water drag slows the descent. A leaf rolls and sweeps laterally.
    for j in range(2):
        q = (t * 0.076 + j * 0.62 + 0.24) % 1
        y = 775 + 975 * q
        x = (104 if j == 0 else 943) + 69 * sin(q * 15 + j)
        a = sin(q * 14 + j) * 0.7 + q * 4

        def leaf(u, v, x=x, y=y, a=a):
            return x + u * cos(a) - v * sin(a), y + u * sin(a) + v * cos(a)

        poly(
            [
                leaf(u, v)
                for u, v in [
                    (-7, 35),
                    (-22, 28),
                    (-19, 14),
                    (-39, 4),
                    (-24, -2),
                    (-29, -22),
                    (-12, -19),
                    (0, -52),
                    (12, -22),
                    (29, -25),
                    (26, -6),
                    (40, 1),
                    (19, 13),
                    (25, 23),
                    (6, 35),
                ]
            ],
            "#d8792c",
        )
        line([leaf(0, 61), leaf(-1, 1), leaf(0, -35)], "#713d27", 4)
        for h in (-1, 1):
            line([leaf(0, 15), leaf(22 * h, 0)], "#713d27", 3)
    if i <= 4:
        z = smooth((u - 0.22) * 1.6) if i == 1 else float(i >= 2)
        x = 229 + 271 * z
        y = 1273 - 232 * z
        if i == 4:
            pass
        elif z < 0.12:
            nymph(x, y, 0.43, t, -0.22)
        else:
            lens(x, y, 40 + 292 * z, t)
        if i == 0:
            heading("Find the dragonfly", "PORTLAND  /  DECEMBER")
            if u > 0.28:
                d.arc((465, 910, 555, 1000), -90, -90 + 360 * (1 - u) / 0.72, GOLD, 10)
        if i == 1:
            heading("Look lower…", "A HINT")
            if u < 0.48:
                for j in range(3):
                    y1 = 859 + j * 54 + 28 * sin(7 * t)
                    line([(195, y1), (233, y1 + 19), (271, y1)], GOLD, 11)
        if i == 2:
            heading("Count the legs" if u < 0.5 else "Wing pads", "LOOK CLOSER")
            if u < 0.52:
                for j in range(min(6, 1 + int(u * 14))):
                    s = (-1, 1)[j % 2]
                    k = j // 2
                    oval(500 + s * (272 + k * 11), 819 + 173 * k, 32, 32, GOLD)
                    text(500 + s * (272 + k * 11), 818 + 173 * k, str(j + 1), 35, INK)
            else:
                for s in [-1, 1]:
                    x = 500 + s * 57
                    oval(x, 1026, 43, 95, None, GOLD, 7)
        if i == 3:
            heading("Dragonfly nymph", "THE REVEAL")
            pill(490, 1454, "LIVES UNDERWATER", MINT)
        if i == 4:
            heading("Adult or nymph?", "THE CLUE")
            box(513, 1020, 875, 560, PAPER, 38)
            nymph(303, 1000, 0.98, t)
            adult(718, 949, 1.05, t)
            for x, s in [(305, "NYMPH"), (716, "ADULT")]:
                text(x, 1230, s, 43, INK)
            if u > 0.36:
                line([(515, 820), (515, 1256)], "#c7ac80", 4)
            if u > 0.42:
                for side in [-1, 1]:
                    oval(303 + side * 35, 992, 27, 61, None, RED, 5)
    elif i <= 7:
        heading(
            ["10 Decembers", "5 records", "1 nymph"][i - 5],
            ["PORTLAND AREA", "LATEST DATE", "DEC 14, 2021"][i - 5],
        )
        if i == 5:
            logbook(1070, 621)
            text(519, 858, "Dragonflies & damselflies", 53, INK)
            text(519, 931, "iNaturalist  /  photo search", 39, INK, 2)
            for j in range(10):
                k = smooth((u - j * 0.066) * 6)
                x = 211 + 152 * (j % 5)
                y = 1060 + 157 * (j // 5) + 60 * (1 - k)
                if k:
                    box(x, y, 132, 128, "#f0d8a3" if j != 5 else GOLD, 14, 3)
                    text(x, y - 26, "DEC", 30, RED)
                    text(x, y + 23, str(2016 + j), 39, INK, 1)
            pill(517, 1453, "2016 – 2025", MINT)
        else:
            for j in range(5):
                k = smooth((u - j * 0.082) * 6) if i == 6 else 1
                if k <= 0:
                    continue
                x = 185 + j * 162
                y = 877 + 80 * (1 - k)
                if j == 4:
                    s = smooth((u - 0.43) * 3.4) if i == 6 else 1
                    x += (510 - x) * s
                    y += 316 * s
                else:
                    s = 0
                box(x, y, 144 + 413 * s, 202 + 240 * s, PAPER, 15)
                if j == 4:
                    nymph(x, y - 18, 0.32 + 0.53 * s, t)
                else:
                    adult(x, y - 42, 0.34, t, j == 2)
                text(
                    x,
                    y + 63 + 107 * s,
                    "DEC 14" if j == 4 else "DEC 1",
                    27 + int(17 * s),
                    RED if j == 4 else INK,
                )
            if i == 7:
                pill(514, 1472, "4 ADULT RECORDS LEFT", MINT)
    elif i <= 9:
        heading("4 adult records" if i == 8 else "91 minutes", "DEC 1, 2021")
        logbook(1064, 660)
        text(516, 832, "ONE OBSERVER" if i == 8 else "FIRST TO LAST", 53, INK)
        for j, (name, stamp) in enumerate(
            zip(
                [
                    "Variegated Meadowhawk",
                    "Autumn Meadowhawk",
                    "Spotted Spreadwing",
                    "Autumn Meadowhawk",
                ],
                ["11:35 AM", "12:13 PM", "12:48 PM", "1:06 PM"],
            )
        ):
            k = smooth((u - j * 0.11) * 5) if i == 8 else 1
            if k:
                y = 946 + 111 * j
                x = 174 + 60 * (1 - k)
                line([(131, y - 59), (896, y - 59)], "#cfbc93", 3)
                adult(x + 22, y - 18, 0.31, t, j == 2)
                text(x + 284, y, name, 36, INK, 2, 0, 387)
                text(
                    x + 615,
                    y,
                    stamp,
                    37,
                    RED if i == 9 and j in (0, 3) else INK,
                    0,
                    0,
                    206,
                )
        if i == 8:
            pill(515, 1471, "3 DRAGONFLY  +  1 DAMSELFLY", MINT, 34)
        else:
            line([(145, 1466), (871, 1466)], PAPER, 5)
            for mins in (0, 38, 73, 91):
                if u * 123 >= mins:
                    oval(145 + 726 * mins / 91, 1466, 17, 17, GOLD)
            oval(145 + 726 * min(1, u * 1.35), 1466, 11, 11, RED)
    elif i <= 11:
        heading("No records" if i == 10 else "Did anyone look?", "THE OTHER DAYS")
        logbook(1072, 634)
        text(519, 865, "ADULTS SEEN", 52, INK)
        for j in range(3):
            y = 990 + j * 139
            text(292, y, ["DEC 2", "DEC 3", "DEC 4"][j], 50, INK)
            box(670, y, 398, 106, "#f0e0bb", 17, 3)
            if i == 11 or u > 0.4 + j * 0.14:
                text(670, y, "?" if i == 11 else "0 ?", 64, RED)
        pill(
            514,
            1461,
            "SEARCH EFFORT UNKNOWN" if i == 11 else "HOW MANY ADULTS?",
            GOLD,
            35,
        )
    else:
        heading(
            ["Walk the bank", "Count the adults", "Write down zero"][i - 12],
            "TRY IT  /  FIELD TEST",
        )
        logbook(1081, 640)
        if i == 12:
            text(512, 870, "SAME ROUTE EACH TIME", 43, INK)
            points = [
                (143 + 746 * k / 120, 1085 + 70 * sin(k * 0.074) + 18 * cos(k * 0.16))
                for k in range(121)
            ]
            poly(
                [(123, 1256), (123, 1103)] + points + [(904, 1185), (904, 1256)],
                "#76ccbf",
            )
            for j in range(0, 120, 4):
                x, y = points[j]
                oval(x, y - 40, 5, 5, INK, None)
            a = min(120, int(146 * u))
            x, y = points[a]
            line([(v, w - 40) for v, w in points[: a + 1]], RED, 8)
            oval(x, y - 40, 19, 19, GOLD)
            minutes = round(20 * a / 120)
            unit = "MINUTE" if minutes == 1 else "MINUTES"
            text(513, 1321, f"{minutes} {unit}", 58, INK)
        else:
            text(513, 877, "POND SURVEY", 56, INK)
            for j, (k, v) in enumerate([("TIME SPENT", "20 min"), ("ADULTS SEEN", "")]):
                y = 1012 + j * 180
                line([(150, y - 75), (875, y - 75)], "#beae89", 3)
                text(333, y, k, 43, INK)
                box(715, y, 273, 131, "#fae0a2", 19, 3)
                text(715, y, v, 49, INK)
            if i == 14:
                d.arc((679, 1140, 751, 1242), -86, -86 + 360 * smooth(u * 3.7), RED, 15)
                if u > 0.31:
                    pill(513, 1332, "SEARCH RECORDED", MINT, 35)
            else:
                text(520, 1331, "Didn’t see any?", 46, RED, 3)
        if i == 14 and u > 0.39:
            text(520, 1480, "A blank can’t tell us that.", 55, PAPER, 3, 5)
    return im


def main():
    beats = json.loads(Path(sys.argv[1]).read_text())["beats"]
    start = 0
    for i, b in enumerate(beats):
        n = round(30 * b["seconds"])
        for j in range(n):
            pic = draw(i, j / max(1, n - 1), (start + j) / 30)
            t = (start + j) / 30
            at, s = next(
                ((at, s) for at, s in reversed(b["words"]) if at <= t + 0.016),
                b["words"][0],
            )
            size = 98 if voice_focus else 65
            text(
                519,
                414 if voice_focus else 543,
                s,
                int(size - 6 + 6 * smooth((t - at) * 12)),
                PAPER,
                0,
                8,
                867,
            )
            sys.stdout.buffer.write(pic.tobytes())
        start += n


if __name__ == "__main__":
    main()
