"""Render the illustrated room, its recorder's point of view and the duet captions."""

import argparse
import json
import math
import subprocess
import tempfile
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


HERE = Path(__file__).resolve().parent
FPS = 30
INK = (29, 40, 43)
NAVY = (32, 56, 66)
PAPER = (251, 231, 193)
PINK = (248, 149, 135)
RED = (218, 69, 55)
SKY = (139, 202, 210)
OCHRE = (225, 162, 88)
TAU = math.tau

# Coordinates refer to a 960 × 640 view of the supplied illustration.
# Each camera position defines a center and the horizontal field of view.
CAMERAS = {
    "room": ((446, 258, 899), (436, 237, 862)),
    "face": ((422, 167, 445), (445, 157, 394)),
    "elbows": ((265, 291, 561), (258, 238, 525)),
    "shirt": ((163, 391, 321), (178, 369, 343)),
    "mouse": ((559, 451, 332), (590, 450, 294)),
    "screen": ((814, 219, 344), (782, 225, 320)),
    "pad": ((595, 463, 431), (581, 454, 302)),
    "mouth": ((430, 157, 365), (472, 142, 279)),
    "record": ((184, 320, 278), (195, 330, 225)),
    "snack": ((767, 417, 306), (735, 429, 257)),
    "girl": ((176, 222, 365), (191, 218, 337)),
    "duo": ((309, 188, 605), (325, 177, 570)),
    "listen": ((635, 258, 705), (595, 244, 681)),
}

SHOTS = {
    1: "title",
    2: "face",
    3: "room",
    5: "elbows",
    7: "shirt",
    9: "drift",
    11: "whale_hook",
    12: "tape_hook",
    13: "pad",
    15: "whale_hook",
    16: "tape_hook",
    17: "sing",
    18: "mute",
    19: "hands",
    21: "snack",
    23: "listen",
    25: "spit",
    27: "keys",
    29: "whale_hook",
    30: "tape_hook",
    31: "whale_hook",
    32: "tape_hook",
    33: "question",
    35: "answer",
}


def ease(v):
    v = min(1, max(0, v))
    return v * v * (3 - 2 * v)


@lru_cache(maxsize=200)
def face(size, style):
    if style == "display":
        names = ("Impact.ttf", "ArchivoBlack-Regular.ttf", "DejaVuSans-Bold.ttf")
    elif style == "italic":
        names = (
            "Georgia Bold Italic.ttf",
            "LiberationSerif-BoldItalic.ttf",
            "DejaVuSerif-BoldItalic.ttf",
        )
    elif style == "mono":
        names = (
            "Courier New Bold.ttf",
            "LiberationMono-Bold.ttf",
            "DejaVuSansMono-Bold.ttf",
        )
    else:
        names = ("Arial Bold.ttf", "LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf")
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


class Film:
    def __init__(self, width, source, brief):
        self.w = width
        self.h = round(width * 9 / 16)
        self.s = width / 1600
        self.art = Image.open(source).convert("RGB")
        if self.art.width * 2 != self.art.height * 3:
            raise ValueError(
                "The illustrated room reference should have a 3:2 aspect ratio"
            )
        self.factor = self.art.width / 960
        self.brief = json.loads(Path(brief).read_text())
        self.music = {
            line["bar"]: line["attacks_and_release_beats"]
            for line in self.brief["lines"]
        }
        self.beat = 60 / self.brief["bpm"]
        self.bar = self.beat * 4
        self.duration = self.bar * self.brief["bars"] + self.brief["tail_seconds"]
        self.cues = {row["bar"]: row for row in self.brief["lines"]}
        self.shot_bars = sorted(SHOTS)
        rng = np.random.default_rng(7931)
        wh = (self.h, self.w)
        textile = rng.normal(0, 1.75, wh)
        cloud = rng.normal(0, 1, (44, 69)).astype(np.float32)
        textile += np.asarray(
            Image.fromarray(cloud).resize((self.w, self.h), Image.Resampling.BICUBIC)
        )
        self.stock = {}
        for color in (INK, NAVY, RED, PAPER):
            self.stock[color] = Image.fromarray(
                np.clip(np.array(color) + textile[:, :, None], 0, 255).astype(np.uint8)
            )
        # Delay each punch line until its sung word arrives. The phrases keep
        # the songwriter's wording; the second value indexes the vocal attacks.
        splits = {
            7: [(0, "Pink shirt."), (2, "Red panda."), (5, "Red means go.")],
            9: [(0, "That’s my mouse."), (3, "You just moved the ocean.")],
            19: [(0, "One hand on Dad."), (4, "One hand on record.")],
            21: [(0, "Bavarian Landjäger."), (2, "Why is it airborne?")],
            25: [(0, "Ptoo!"), (1, "Meat stick."), (3, "Didn’t like that one.")],
            27: [(0, "Right."), (1, "That’s on the keyboard now.")],
            35: [(0, "Nope."), (1, "I got you.")],
        }
        self.titles = []
        for row in self.brief["lines"]:
            nr = row["bar"]
            base = (nr - 1) * self.bar
            beats = self.music[nr]
            groups = splits.get(nr, [(0, row["text"])])
            assert " ".join(text for _, text in groups) == row["text"]
            for j, (onset, text) in enumerate(groups):
                start = base + beats[onset] * self.beat
                if j + 1 < len(groups):
                    end = base + beats[groups[j + 1][0]] * self.beat
                else:
                    end = min(
                        base + row["bars"] * self.bar,
                        base + beats[-1] * self.beat + 0.78,
                    )
                if nr == 35 and j == len(groups) - 1:
                    end = self.duration
                self.titles.append((start, end, {"role": row["role"], "text": text}))
        self.title_times = [c[0] for c in self.titles]
        self.subtitle_cache = {}
        self.keyboard_plate = None

    def pts(self, pts):
        return [(round(x * self.s), round(y * self.s)) for x, y in pts]

    def line(self, pts, col, w=2):
        self.d.line(
            self.pts(pts), fill=col, width=max(1, round(w * self.s)), joint="curve"
        )

    def box(self, x, y, w, h, col):
        self.d.rectangle(self.pts(((x, y), (x + w, y + h))), fill=col)

    def ellipse(self, x, y, rx, ry, col):
        self.d.ellipse(self.pts(((x - rx, y - ry), (x + rx, y + ry))), fill=col)

    def polygon(self, pts, col):
        self.d.polygon(self.pts(pts), fill=col)

    def text(self, text, x, y, size, col, style="sans", limit=None):
        size = max(5, round(size * self.s))
        f = face(size, style)
        if limit is not None and f.getlength(text) > limit * self.s:
            size = max(5, round(size * (limit * self.s) / f.getlength(text)))
            f = face(size, style)
        self.d.text(
            (round(x * self.s), round(y * self.s)), text, font=f, fill=col, anchor="lt"
        )

    def image_area(self, name, rect, progress, *, pose=None):
        """An independently framed and moving view of the same physical artwork."""
        x, y, w, h = rect
        a, b = CAMERAS[name]
        q = ease(progress)
        cx, cy, field = pose or tuple(a[i] * (1 - q) + b[i] * q for i in range(3))
        field = min(field, 640 * w / h, 960)
        hh = field * h / w
        cx = min(960 - field / 2, max(field / 2, cx))
        cy = min(640 - hh / 2, max(hh / 2, cy))
        left, top = cx - field / 2, cy - hh / 2
        coords = (
            left * self.factor,
            top * self.factor,
            (left + field) * self.factor,
            (top + hh) * self.factor,
        )
        sz = (
            round((x + w) * self.s) - round(x * self.s),
            round((y + h) * self.s) - round(y * self.s),
        )
        panel = self.art.resize(sz, Image.Resampling.BILINEAR, box=coords)
        self.im.paste(panel, (round(x * self.s), round(y * self.s)))
        return lambda ax, ay: (x + (ax - left) * w / field, y + (ay - top) * h / hh)

    def camera(self, name, q, rect=(0, 0, 1600, 735), pose=None):
        return self.image_area(name, rect, q, pose=pose)

    def rec(self, x, y, light=True, cream=PAPER):
        on = light and (self.t % 1.04 < 0.78)
        self.ellipse(x + 10, y + 10, 10, 10, RED if on else (135, 75, 65))
        self.text("REC", x + 33, y - 2, 30, cream, "mono")

    def corner(self, x, y, sx, sy, color):
        self.line([(x + 40 * sx, y), (x, y), (x, y + 31 * sy)], color, 3)

    def viewfinder(self, rect):
        x, y, w, h = rect
        for px, py, sx, sy in [
            (x + 31, y + 32, 1, 1),
            (x + w - 31, y + 32, -1, 1),
            (x + 31, y + h - 31, 1, -1),
            (x + w - 31, y + h - 31, -1, -1),
        ]:
            self.corner(px, py, sx, sy, PAPER)

    def light(self, transform):
        # The illustration's recorder has a physical red button below its display.
        x, y = transform(196, 364)
        if 10 < x < 1590 and 10 < y < 715:
            self.ellipse(x, y, 7, 7, RED)
            self.ellipse(x - 2, y - 3, 3, 3, PINK)

    def caption(self, row):
        if not row:
            return
        role = row["role"]
        key = (role, row["text"])
        width = self.w
        if key not in self.subtitle_cache:
            bandheight = self.h - round(735 * self.s)
            im = self.stock[INK].crop((0, 0, width, bandheight))
            draw = ImageDraw.Draw(im)
            accent = PINK if role == "girl" else SKY

            def ix(v):
                return round(v * self.s)

            draw.rectangle((0, 0, width, ix(5)), fill=accent)
            role_name = "DAUGHTER" if role == "girl" else "DAD"
            draw.rounded_rectangle(
                (ix(57), ix(52), ix(57 + 178), ix(109)), radius=ix(3), fill=accent
            )
            f = face(ix(24), "mono")
            draw.text((ix(146), ix(82)), role_name, font=f, fill=INK, anchor="mm")
            # Leave enough room for the longest complete line at phone size.
            size = ix(67)
            f = face(size, "sans")
            avail = ix(1272)
            if f.getlength(row["text"]) > avail:
                f = face(int(size * avail / f.getlength(row["text"])), "sans")
            draw.text((ix(276), ix(83)), row["text"], font=f, fill=PAPER, anchor="lm")
            self.subtitle_cache[key] = im
        self.im.paste(self.subtitle_cache[key], (0, round(735 * self.s)))

    def title(self, q, thumb=False):
        stageh = 900 if thumb else 735
        w = 945 if thumb else 950
        self.camera("duo", q, (0, 0, w, stageh), pose=(289, 239, 577))
        self.box(w, 0, 1600 - w, stageh, NAVY)
        self.box(w, 0, 12, stageh, RED)
        left = w + 51
        self.rec(left, 91, True)
        self.text("DAD", left - 3, 171, 283, PAPER, "display", 585)
        self.text("ON TAPE", left, 464, 154, PAPER, "display", 558)
        self.line([(left, stageh - 66), (1528, stageh - 66)], PINK, 4)
        if thumb:
            self.text("Fort Rock Media", left, 709, 42, PINK, "italic", 540)

    def hooks(self, shot, q, row):
        dark = shot == "whale_hook"
        field = NAVY if dark else RED
        view = "screen" if dark else "duo"
        rect = (0, 0, 885, 735)
        if dark:
            self.camera(view, q, rect, pose=(734 + q * 13, 207, 217 - q * 12))
        else:
            self.camera(view, q, rect, pose=(337 + q * 12, 201, 516 - q * 17))
        self.box(884, 0, 716, 735, field)
        self.box(884, 0, 10, 735, PAPER)
        left = 937
        top = 137
        if dark:
            self.text("WHALE", left, top, 168, PAPER, "display", 610)
            self.text("ON THE", left, top + 174, 111, SKY, "display", 610)
            self.text("SCREEN,", left, top + 292, 146, PAPER, "display", 615)
        else:
            self.rec(left, 85, True)
            self.text("DAD", left, top + 32, 229, PAPER, "display", 600)
            self.text(
                "ON TAPE" + ("!" if "!" in row["text"] else "."),
                left,
                top + 286,
                140,
                PAPER,
                "display",
                600,
            )
        self.viewfinder(rect)

    def shirt(self, local):
        # Hold on the actual printed name and character through the first two
        # phrases, then cut across to the red physical record button.
        switch = self.music[7][5] * self.beat
        if local < switch:
            move = ease(local / switch)
            self.camera(
                "shirt", move, pose=(212 - 13 * move, 433 + 14 * move, 463 - 91 * move)
            )
        else:
            move = ease((local - switch) / (2 * self.bar - switch))
            self.camera(
                "shirt", move, (0, 0, 851, 735), pose=(184, 442, 278 - 13 * move)
            )
            tr = self.camera(
                "record", move, (862, 0, 738, 735), pose=(195, 340, 188 - 14 * move)
            )
            self.box(850, 0, 12, 735, PAPER)
            self.light(tr)

    def drift(self, local, q):
        if local < 1.07:
            self.camera("mouse", local / 1.07)
            return
        tr = self.camera("screen", q, pose=(795 + 20 * ease(q), 216, 331))
        p = ease((local - 1.07) / 2.00)

        def pos(f):
            return tr(728 + 130 * f, 237 - 30 * f + 12 * math.sin(4.7 * f))

        for j in range(3):
            f = max(0, p - j * 0.03)
            x, y = pos(f)
            if j:
                self.line([(x - 22, y - 4), (x - 6, y + 1)], PAPER, 2)
        x, y = pos(p)
        shape = [
            (x, y),
            (x + 8, y + 49),
            (x + 19, y + 34),
            (x + 34, y + 55),
            (x + 44, y + 48),
            (x + 30, y + 28),
            (x + 49, y + 28),
        ]
        self.polygon([(xx + 3, yy + 3) for xx, yy in shape], INK)
        self.polygon(shape, PAPER)

    def mute(self, local):
        # A black shutter on the missing syllable cuts into a held close-up.
        if local < 0.13:
            self.im.paste(self.stock[INK])
            self.d = ImageDraw.Draw(self.im)
            return
        self.camera(
            "mouth", min(local / 1.5, 1), (0, 0, 1068, 735), pose=(461, 146, 264)
        )
        self.box(1068, 0, 532, 735, NAVY)
        x, y = 1135, 340
        self.line([(x - 9, y), (1544, y)], SKY, 4)
        self.text("MUTE", x, 155, 112, PAPER, "display", 393)
        self.text("DAD", x, 440, 44, SKY, "mono", 360)

    def hand_pair(self, q):
        self.camera("mouth", q, (0, 0, 850, 735), pose=(465, 160, 297 - 12 * q))
        tr = self.camera("record", q, (859, 0, 741, 735), pose=(189, 332, 209 - 10 * q))
        self.box(848, 0, 12, 735, PAPER)
        self.light(tr)
        self.rec(1371, 47)

    def keyboard(self):
        if self.keyboard_plate is not None:
            self.im.paste(self.keyboard_plate)
            return
        # Overhead cutaway drawn in the colors of the illustrated wooden desk.
        wood_src = tuple(n * self.factor for n in (705, 531, 805, 548))
        wood = self.art.resize(
            (self.w, round(735 * self.s)), Image.Resampling.BICUBIC, box=wood_src
        )
        self.im.paste(wood, (0, 0))
        for j in range(74):
            y = j * 11
            pts = [
                (
                    u * 22,
                    y
                    + 2.7 * math.sin(u * 0.20 + j * 1.3)
                    + 1.7 * math.sin(u * 0.61 + j),
                )
                for u in range(75)
            ]
            self.line(pts, (167 + int(11 * math.sin(j)), 106, 63), 1.1 if j % 4 else 2)

        def proj(x, y):
            return (193 + x * 1.20 + y * 0.16, 144 + y * 0.83 - x * 0.059)

        def poly(x, y, w, h, col):
            self.polygon(
                [proj(x, y), proj(x + w, y), proj(x + w, y + h), proj(x, y + h)], col
            )

        # A continuous cloth-covered cable exits the space between screen and keys.
        cable = [(864 - 67 * math.sin(i / 18), 182 - i * 4) for i in range(61)]
        self.line(cable, (69, 52, 41), 13)
        self.line(cable, (108, 98, 78), 5)
        poly(-15, -16, 1048, 534, (92, 59, 41))
        poly(-19, -30, 1048, 533, INK)
        poly(-8, -20, 1024, 510, (64, 73, 71))
        for j, (letters, off) in enumerate(
            [("1234567890", 1), ("QWERTYUIOP", 20), ("ASDFGHJKL", 43), ("ZXCVBNM", 81)]
        ):
            for i, ch in enumerate(letters):
                ux = off + i * 95
                uy = j * 96
                poly(ux, uy + 5, 83, 77, (21, 33, 35))
                shade = int(5 * math.sin(i * 0.86 + j * 0.55))
                poly(ux, uy, 83, 72, (185 + shade, 172 + shade, 142 + shade))
                poly(ux + 4, uy + 3, 72, 61, (220 + shade, 208 + shade, 177 + shade))
                self.line(
                    [proj(ux + 3, uy + 67), proj(ux + 77, uy + 67)], (149, 139, 116), 2
                )
                tx, ty = proj(ux + 15, uy + 11)
                self.text(ch, tx, ty, 25, NAVY, "mono")
        poly(199, 386, 543, 73, (24, 38, 38))
        poly(197, 381, 541, 70, (223, 208, 167))
        self.line([proj(218, 437), proj(713, 437)], (166, 153, 123), 2)
        # Keep the same flecked paper grain as the art on the isolated keyboard.
        rng = np.random.default_rng(512)
        img = np.asarray(self.im).astype(np.int16)
        noise = rng.normal(0, 2.1, (self.h, self.w, 1)).astype(np.int16)
        self.keyboard_plate = Image.fromarray(
            np.clip(img + noise, 0, 255).astype(np.uint8)
        )
        self.im.paste(self.keyboard_plate)

    def sausage(self, x, y, size, angle):
        c, s = math.cos(angle), math.sin(angle)

        def pt(u, v):
            return (x + size * (c * u - s * v), y + size * (s * u + c * v))

        def shape(points, col):
            self.polygon([pt(u, v) for u, v in points], col)

        hull = [
            (-0.49, -0.046),
            (-0.44, -0.063),
            (0.38, -0.067),
            (0.49, -0.039),
            (0.51, 0.032),
            (0.43, 0.064),
            (-0.39, 0.062),
            (-0.50, 0.031),
        ]
        shape([(u + 0.01, v + 0.02) for u, v in hull], (69, 43, 35))
        shape(hull, (113, 52, 39))
        shape(
            [
                (-0.43, -0.043),
                (0.37, -0.047),
                (0.46, -0.016),
                (0.38, 0.027),
                (-0.43, 0.029),
            ],
            (169, 76, 50),
        )
        shape(
            [(-0.4, -0.043), (0.34, -0.049), (0.41, -0.031), (-0.35, -0.021)],
            (224, 132, 79),
        )
        shape(
            [
                (0.42, -0.051),
                (0.497, -0.025),
                (0.506, 0.026),
                (0.457, 0.055),
                (0.399, 0.032),
            ],
            (204, 134, 85),
        )
        for j in range(15):
            u = -0.34 + (j * 19 % 69) / 100
            v = -0.032 + (j * 13 % 54) / 1000
            self.line([pt(u, v), pt(u + 0.005, v + 0.003)], (225, 158, 100), 2)
        for u in (-0.32, -0.11, 0.09, 0.23):
            self.line([pt(u, -0.030), pt(u + 0.024, 0.02)], (129, 62, 43), 2.5)

    def spit(self, local):
        tr = self.camera("room", 0.5, pose=(454, 261, 886))
        s = ease((local - 0.23) / 1.06)
        a = tr(249, 212)
        b = tr(696, 448)
        if local < 1.65:
            x = a[0] + (b[0] - a[0]) * s
            y = a[1] + (b[1] - a[1]) * s - 259 * 4 * s * (1 - s)
            if local > 0.23:
                for j in range(3):
                    dz = 17 + j * 8
                    self.line(
                        [
                            (x - 113 - dz, y + 12 + j * 12),
                            (x - 57 - j * 14, y + 7 + j * 9),
                        ],
                        PAPER,
                        5 - j,
                    )
                self.sausage(x, y, 126 + 0.30 * 126 * s, -0.49 + 2.2 * s)
        else:
            self.keyboard()
            self.sausage(
                889,
                371
                + 14 * math.exp(-(local - 1.65) * 7) * math.cos((local - 1.65) * 27),
                219,
                0.35,
            )
        if 0.27 < local < 0.94:
            xx, yy = tr(271, 135)
            self.text("PTOO!", xx, yy, 98, PAPER, "display", 361)

    def answer(self, local):
        if local < self.music[35][1] * self.beat:
            self.camera("girl", ease(local), (0, 0, 1600, 735), pose=(232, 228, 414))
        else:
            self.camera(
                "duo", ease((local - 1) / 2.4), (0, 0, 906, 735), pose=(322, 228, 584)
            )
            tr = self.camera("record", 1, (915, 0, 685, 735), pose=(195, 329, 161))
            self.box(905, 0, 11, 735, PAPER)
            self.box(943, 36, 197, 62, INK)
            if self.t < 35 * self.bar:
                self.light(tr)
                self.rec(961, 56)
            else:
                # The recorder plays Dad's muted performance back in bar 36,
                # then mechanically stops at 76.6 seconds.
                playing = self.t < 76.6
                state = "PLAY" if playing else "STOP"
                x, y = tr(196, 364)
                self.ellipse(x, y, 7, 7, (99, 70, 63))
                # Change the small status line on the illustrated LCD as well.
                self.polygon(
                    [
                        tr(182.4, 320.9),
                        tr(218.0, 322.0),
                        tr(217.5, 330.2),
                        tr(181.8, 328.8),
                    ],
                    (173, 184, 201),
                )
                lcd_icon = (
                    [(184.0, 322.2), (188.4, 324.7), (184.0, 327.0)]
                    if playing
                    else [
                        (184.1, 322.5),
                        (188.3, 322.7),
                        (188.0, 326.9),
                        (183.8, 326.6),
                    ]
                )
                self.polygon([tr(x, y) for x, y in lcd_icon], (54, 61, 71))
                tx, ty = tr(189.6, 322.2)
                self.text(state, tx, ty, 23, (59, 66, 78), "mono", 95)
                if playing:
                    self.polygon([(960, 53), (984, 66), (960, 79)], SKY)
                else:
                    self.box(960, 55, 20, 20, (135, 148, 144))
                self.text(state, 995, 53, 30, PAPER, "mono")

    def picture(self, t):
        self.t = t
        bar = 1 + int(t / self.bar)
        idx = max(0, bisect_right(self.shot_bars, bar) - 1)
        first = self.shot_bars[idx]
        shot = SHOTS[first]
        local = t - (first - 1) * self.bar
        end = self.shot_bars[idx + 1] if idx + 1 < len(self.shot_bars) else 37
        q = ease(local / ((end - first) * self.bar))
        self.im = self.stock[INK].copy()
        self.d = ImageDraw.Draw(self.im)
        row = self.cues.get(first)
        if shot == "title":
            self.title(q)
        elif shot.endswith("_hook"):
            self.hooks(shot, q, row)
        elif shot == "shirt":
            self.shirt(local)
        elif shot == "drift":
            self.drift(local, q)
        elif shot == "sing":
            cut = self.music[17][-1] * self.beat
            if local < cut:
                self.camera("face", q, pose=(426 + q * 18, 136, 359 - q * 34))
            else:
                self.mute(local - cut)
        elif shot == "mute":
            self.mute(local + self.bar - self.music[17][-1] * self.beat)
        elif shot == "hands":
            self.hand_pair(q)
        elif shot == "spit":
            self.spit(local)
        elif shot == "keys":
            self.keyboard()
            self.sausage(889, 371, 219, 0.35)
            zoom = 1 + 0.22 * ease(local / 3.8)
            focusx, focusy = 885 * self.s, 365 * self.s
            sh = round(735 * self.s)
            left = focusx * (1 - 1 / zoom)
            top = focusy * (1 - 1 / zoom)
            panel = self.im.resize(
                (self.w, sh),
                Image.Resampling.BILINEAR,
                box=(left, top, left + self.w / zoom, top + sh / zoom),
            )
            self.im.paste(panel, (0, 0))
        elif shot == "listen":
            if local < self.bar:
                self.camera("listen", q, (0, 0, 1600, 900))
            else:
                tr = self.camera(
                    "record", q, (0, 0, 1600, 900), pose=(192, 330, 247 - q * 18)
                )
                self.light(tr)
                self.viewfinder((0, 0, 1600, 900))
            self.box(61, 43, 183, 56, INK)
            self.rec(78, 59)
        elif shot == "question":
            self.camera("face", q, pose=(426 + q * 17, 128, 331 - q * 18))
        elif shot == "answer":
            self.answer(local)
        else:
            self.camera(shot, q)
        if shot != "listen":
            ci = bisect_right(self.title_times, t) - 1
            if ci >= 0 and t < self.titles[ci][1]:
                self.caption(self.titles[ci][2])
        return self.im

    def thumbnail(self):
        self.t = 0.2
        self.im = self.stock[NAVY].copy()
        self.d = ImageDraw.Draw(self.im)
        self.title(0.2, True)
        return self.im

    def subtitle_file(self, path):
        def clock(t):
            msec = round(t * 1000)
            return f"{msec // 3600000:02}:{msec // 60000 % 60:02}:{msec // 1000 % 60:02},{msec % 1000:03}"

        cues = []
        for i, (t, end, row) in enumerate(self.titles, 1):
            role = "Daughter" if row["role"] == "girl" else "Dad"
            cues.append(f"{i}\n{clock(t)} --> {clock(end)}\n[{role}] {row['text']}\n")
        path.write_text("\n".join(cues))

    def render(self, out):
        with tempfile.TemporaryDirectory(dir=out.parent) as td:
            candidate = Path(td) / "film.mp4"
            cmd = [
                "ffmpeg",
                "-v",
                "error",
                "-nostdin",
                "-y",
                "-f",
                "rawvideo",
                "-pixel_format",
                "rgb24",
                "-video_size",
                f"{self.w}x{self.h}",
                "-framerate",
                str(FPS),
                "-i",
                "pipe:0",
                "-an",
                "-vf",
                "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=limited",
                "-c:v",
                "libx264",
                "-threads",
                "4",
                "-preset",
                "veryfast",
                "-crf",
                "16",
                "-movflags",
                "+faststart",
                str(candidate),
            ]
            with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
                try:
                    for frame in range(math.ceil(self.duration * FPS)):
                        proc.stdin.write(self.picture(frame / FPS).tobytes())
                    proc.stdin.close()
                    if proc.wait():
                        raise RuntimeError("FFmpeg failed")
                finally:
                    if proc.poll() is None:
                        proc.kill()
            candidate.replace(out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=("film", "thumb", "captions", "still", "sheet"))
    p.add_argument("--width", type=int, default=1920)
    p.add_argument("--time", type=float, default=0)
    p.add_argument("--art", type=Path, required=True)
    p.add_argument("--brief", type=Path, default=HERE / "duet.json")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    f = Film(args.width, args.art, args.brief)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    if args.command == "film":
        f.render(args.out)
    elif args.command == "captions":
        f.subtitle_file(args.out)
    elif args.command == "thumb":
        f.thumbnail().save(args.out, quality=94, optimize=True)
    elif args.command == "still":
        f.picture(args.time).save(args.out, quality=93)
    else:
        samples = (0.5, 7, 17.9, 22.2, 36.6, 40.6, 44.3, 48.5, 52.2, 56.5, 69.5, 76.3)
        sheet = Image.new("RGB", (1200, 900), INK)
        for i, t in enumerate(samples):
            im = f.picture(t).resize((400, 225), Image.Resampling.LANCZOS)
            sheet.paste(im, ((i % 3) * 400, (i // 3) * 225))
        sheet.save(args.out, quality=92, optimize=True)


if __name__ == "__main__":
    main()
