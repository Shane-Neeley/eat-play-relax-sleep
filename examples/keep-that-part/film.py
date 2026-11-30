"""Draw the silent pencil-band animation against its authored 108 BPM score."""

import argparse
from bisect import bisect_right
from functools import lru_cache
import json
import math
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont

PAPER = (241, 229, 198)
PINE = (22, 55, 45)
INK = (13, 34, 29)
EMBER = (216, 77, 40)
ORANGE = (235, 126, 65)
GOLD = (250, 194, 46)
SUN = (255, 226, 113)
OLIVE = (130, 148, 119)
METAL = (182, 191, 159)
FPS = 30
TAU = math.tau
HERE = Path(__file__).resolve().parent


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


@lru_cache(maxsize=8)
def font(small=False):
    names = (
        ("Arial Bold.ttf", "LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf")
        if small
        else (
            "Impact.ttf",
            "Anton-Regular.ttf",
            "ArchivoBlack-Regular.ttf",
            "DejaVuSans-Bold.ttf",
        )
    )
    for name in names:
        try:
            return ImageFont.truetype(name, 320)
        except OSError:
            continue
    return ImageFont.load_default(size=320)


@lru_cache(maxsize=256)
def letter_block(text, small=False):
    f = font(small)
    box = f.getbbox(text)
    im = Image.new("L", (box[2] - box[0], box[3] - box[1]))
    ImageDraw.Draw(im).text((-box[0], -box[1]), text, font=f, fill=255)
    return im


@lru_cache(maxsize=320)
def glyph(text, height, width, small=False):
    return letter_block(text, small).resize((width, height), Image.Resampling.LANCZOS)


class Score:
    def __init__(self, path):
        self.data = json.loads(path.read_text())
        self.beat = 60 / self.data["bpm"]
        self.starts = [(p["bar"] - 1) * 4 * self.beat for p in self.data["phrases"]]
        self.lanes = {
            k: ([p[0] for p in events], [p[1] for p in events])
            for k, events in self.data["hits"].items()
        }

    def hit(self, k, t):
        times, velocities = self.lanes[k]
        i = bisect_right(times, t) - 1
        if i < 0:
            return 0.0
        return velocities[i] * math.exp(
            -(t - times[i]) / (0.12 if k in ("pencil", "edge", "hat") else 0.20)
        )


class Stage:
    def __init__(self, score, portrait, height):
        self.score = score
        self.portrait = portrait
        self.w, self.h = (900, 1600) if portrait else (1600, 900)
        self.scale = height / self.h
        self.size = (round(self.w * self.scale), height)
        rng = np.random.default_rng(1936)
        # One fixed sheet of paper keeps the ink steady between frames.
        wh = self.size[::-1]
        fine = rng.normal(0, 1.55, wh)
        coarse = rng.normal(0, 1, (37, 55)).astype(np.float32)
        coarse = np.asarray(
            Image.fromarray(coarse).resize(self.size, Image.Resampling.BICUBIC)
        )
        texture = (fine + 1.3 * coarse).astype(np.float32)
        self.background = {}
        for color in (PAPER, PINE, EMBER):
            self.background[color] = Image.fromarray(
                np.clip(
                    np.array(color)[None, None, :] + texture[:, :, None], 0, 255
                ).astype(np.uint8)
            )
        # Sparse pinholes over all ink, including moving silhouettes.
        pin = np.where(rng.random(wh) < 0.009, rng.integers(15, 54, wh), 0).astype(
            np.uint8
        )
        self.pinholes = Image.fromarray(pin)

    def xy(self, points):
        return [(round(x * self.scale), round(y * self.scale)) for x, y in points]

    def polygon(self, pts, color):
        self.d.polygon(self.xy(pts), fill=color)

    def line(self, pts, color, thick=2):
        self.d.line(
            self.xy(pts),
            fill=color,
            width=max(1, round(thick * self.scale)),
            joint="curve",
        )

    def bar(self, x, y, w, h, color):
        self.d.rectangle(self.xy(((x, y), (x + w, y + h))), fill=color)

    def ellipse(self, x, y, rx, ry, color):
        self.d.ellipse(self.xy(((x - rx, y - ry), (x + rx, y + ry))), fill=color)

    def lettering(self, text, x, y, h, color, wmax=None, small=False):
        master = letter_block(text, small)
        w = h * master.width / master.height
        if wmax is not None:
            w = min(w, wmax)
        g = glyph(
            text, max(1, round(h * self.scale)), max(1, round(w * self.scale)), small
        )
        self.im.paste(color, (round(x * self.scale), round(y * self.scale)), g)

    def pencil(self, x, y, length, angle, reverse=False):
        """Place the active tip at (x,y); reverse makes the eraser the tip."""
        c, s = math.cos(angle), math.sin(angle)
        if reverse:
            x, y = x + length * c, y + length * s
            c, s = -c, -s

        def points(uv):
            return [
                (x + length * (c * u - s * v), y + length * (s * u + c * v))
                for u, v in uv
            ]

        def part(uv, col):
            self.polygon(points(uv), col)

        hull = [
            (0, 0),
            (0.104, -0.035),
            (0.984, -0.035),
            (1, -0.023),
            (1, 0.023),
            (0.984, 0.035),
            (0.104, 0.035),
        ]
        part([(u, v + 0.008) for u, v in hull], INK)
        part(hull, INK)
        part([(0, 0), (0.123, -0.031), (0.118, 0.032)], (211, 152, 91))
        part([(0.012, 0), (0.117, -0.013), (0.12, 0.018)], (243, 196, 130))
        part([(0, 0), (0.034, -0.009), (0.036, 0.009)], INK)
        part(
            [
                (0.104, -0.033),
                (0.835, -0.033),
                (0.835, 0.033),
                (0.107, 0.033),
                (0.121, 0.019),
                (0.102, 0),
                (0.118, -0.015),
            ],
            GOLD,
        )
        part([(0.104, -0.033), (0.835, -0.033), (0.835, -0.014), (0.118, -0.015)], SUN)
        part(
            [(0.12, 0.018), (0.835, 0.018), (0.835, 0.032), (0.107, 0.033)],
            (221, 151, 28),
        )
        part([(0.835, -0.035), (0.918, -0.035), (0.918, 0.035), (0.835, 0.035)], METAL)
        part([(0.835, 0.014), (0.918, 0.014), (0.918, 0.035), (0.835, 0.035)], OLIVE)
        for u in (0.842, 0.851, 0.901, 0.91):
            part(
                [(u, -0.035), (u + 0.003, -0.035), (u + 0.003, 0.035), (u, 0.035)], PINE
            )
        part(
            [
                (0.919, -0.033),
                (0.982, -0.033),
                (0.997, -0.021),
                (0.997, 0.021),
                (0.982, 0.033),
                (0.919, 0.033),
            ],
            EMBER,
        )
        part(
            [(0.924, -0.026), (0.981, -0.026), (0.991, -0.019), (0.924, -0.014)], ORANGE
        )

    def burst(self, x, y, k, col):
        if k < 0.09:
            return
        for direction in (-2.9, -2.4, -1.92, -1.56, -0.5, -0.16):
            r = 15 + 35 * k
            a = direction
            self.polygon(
                [
                    (x + math.cos(a - 0.07) * 12, y + math.sin(a - 0.07) * 12),
                    (x + math.cos(a) * r, y + math.sin(a) * r),
                    (x + math.cos(a + 0.12) * 16, y + math.sin(a + 0.12) * 16),
                ],
                col,
            )

    def snare(self, cx, cy, rx, ry, depth, k, tilt=-0.12):
        def rim(a, scale=1, drop=0):
            dx = rx * scale * math.cos(a)
            return cx + dx, cy + tilt * dx + ry * scale * math.sin(a) + drop

        def loop(scale):
            return [rim(TAU * i / 100, scale) for i in range(101)]

        front = [i * math.pi / 75 for i in range(76)]
        self.polygon(
            [rim(a) for a in front] + [rim(a, 1, depth) for a in reversed(front)], PINE
        )
        for lo, hi, col in (
            (0.03, 0.28, (34, 73, 57)),
            (0.30, 0.65, (25, 62, 50)),
            (0.66, 0.93, (36, 76, 58)),
        ):
            angles = [(lo + (hi - lo) * j / 20) * math.pi for j in range(21)]
            self.polygon(
                [rim(a, 1, 6) for a in angles]
                + [rim(a, 1, depth - 8) for a in reversed(angles)],
                col,
            )
        for drop, col, width in (
            (depth, INK, 10),
            (depth - 6, METAL, 4),
            (depth - 12, EMBER, 5),
        ):
            self.line([rim(a, 1, drop) for a in front], col, width)
        for a in (0.13, 0.34, 0.58, 0.82, 0.94):
            px, py = rim(a * math.pi)
            wide = rx * 0.019
            self.polygon(
                [
                    (px - wide, py),
                    (px + wide, py),
                    (px + wide * 0.5, py + depth - 9),
                    (px - wide * 0.7, py + depth - 9),
                ],
                INK,
            )
            self.line([(px, py + 6), (px, py + depth - 14)], PAPER, max(2, rx * 0.009))
            self.bar(px - wide, py + depth * 0.32, 2 * wide, depth * 0.21, METAL)
        for m, col in ((1, INK), (0.985, EMBER), (0.958, PINE), (0.94, ORANGE)):
            self.polygon(loop(m), col)
        for sc in (0.86, 0.775):
            self.line(loop(sc), (181, 87, 48), 2)
        if k > 0.08:
            self.line(loop(0.53 + 0.19 * (1 - k)), (244, 162, 82), 3 + k * 5)
        self.line([rim(a, 1, 7) for a in front], PAPER, 4)

    def cymbal(self, x, y, r, h, pulse):
        self.line([(x, y), (x, y + h)], METAL, 6)
        for dx in (-0.20, 0, 0.21):
            self.line([(x, y + h - 31), (x + dx * r, y + h + 11)], INK, 6)
        wobble = 6 * pulse
        for q, col in ((1, INK), (0.972, (217, 150, 49)), (0.895, GOLD)):
            pts = [
                (
                    x + r * q * math.cos(t * TAU / 72),
                    y
                    + r * 0.095 * q * math.sin(t * TAU / 72)
                    + (9 + wobble) * math.cos(t * TAU / 72),
                )
                for t in range(73)
            ]
            self.polygon(pts, col)
        self.ellipse(x, y - 4, r * 0.14, r * 0.055, ORANGE)
        self.ellipse(x, y - 8, 4, 6, INK)

    def keys(self, x, y, w, h, pulse):
        tilt = -0.13

        def pt(u, v):
            return (x + u * w + v * h * 0.19, y + u * w * tilt + v * h)

        def box(u, v, a, b, col):
            self.polygon([pt(u, v), pt(a, v), pt(a, b), pt(u, b)], col)

        box(0, 0, 1, 1.13, INK)
        box(0.016, 0.04, 0.984, 0.97, PAPER)
        for j in range(1, 10):
            self.line([pt(j / 10, 0.04), pt(j / 10, 0.96)], PINE, 2.5)
            if j % 7 not in (3, 0):
                box(j / 10 - 0.034, 0.03, j / 10 + 0.034, 0.58, INK)
        j = int(self.t / self.score.beat * 2) % 9
        if pulse > 0.13:
            box(j / 10 + 0.014, 0.65, (j + 1) / 10 - 0.014, 0.94, EMBER)

    def hero(self, t, kind):
        v = self.portrait
        cx, cy, rx = (585, 1120, 362) if v else (1280, 716, 437)
        if kind == "snare":
            cx += 42
            rx *= 1.15
        if kind == "closing":
            cx -= 15
            cy += 12
        pulse = self.hits["snare"]
        wood = self.wood
        self.snare(cx, cy + 3 * pulse, rx, 0.236 * rx, 0.34 * rx, pulse)
        px, py = cx - rx * 0.41, cy - 0.04 * rx
        lift = (
            0
            if t > 88.67
            else (1 - wood) * (0.055 * rx) + (0.016 * rx) * (1 + math.sin(self.b * TAU))
        )
        angle = -1.12 + 0.09 * math.cos(self.b * math.pi) - 0.14 * wood
        length = (538 if v else 671) * (1.10 if kind == "snare" else 1)
        self.pencil(px, py - lift, length, angle)
        self.burst(px, py, wood, INK)
        if kind == "closing":
            # A pencilled signature line, drawn once under the final title.
            start = (88, 720) if v else (90, 792)
            limit = (550 if v else 596) * ease((t - 85.5) / 1.8)
            if limit > 0:
                pts = [
                    (
                        start[0] + limit * i / 50,
                        start[1] + 8 * math.sin(i / 13) - i * 0.04,
                    )
                    for i in range(51)
                ]
                self.line(pts, EMBER, 8)

    def desk(self, local):
        v = self.portrait
        x, y = (425, 1112) if v else (1130, 675)
        span = 630 if v else 860
        self.polygon(
            [
                (x - span * 0.56, y + 21),
                (x + span * 0.58, y - 83),
                (x + span * 0.70, y + 99),
                (x - span * 0.28, y + 186),
            ],
            PINE,
        )
        self.polygon(
            [
                (x - span * 0.56, y + 21),
                (x - span * 0.28, y + 186),
                (x - span * 0.28, y + 211),
                (x - span * 0.56, y + 47),
            ],
            INK,
        )
        self.line(
            [
                (x - span * 0.56, y + 48),
                (x - span * 0.28, y + 210),
                (x + span * 0.70, y + 126),
            ],
            EMBER,
            7,
        )
        for j in range(4):
            self.line(
                [
                    (x - span * 0.38 + 8 * j, y + 26 + 16 * j),
                    (x + span * 0.38, y - 42 + 16 * j),
                ],
                (57, 83, 63),
                2,
            )
        pencil_y = y + 47 - 125 * (1 - ease(local / 0.92)) - (1 - self.wood) * 22
        angle = -0.68 - ease(local / 1.5) * 0.51 + 0.14 * math.sin(self.b * math.pi)
        self.pencil(x - 95, pencil_y, 490 if v else 630, angle)
        self.burst(x - 95, y + 46, self.wood, PAPER)

    def erase(self, local, hole):
        v = self.portrait
        cx, cy = (448, 982) if v else (1198, 514)
        w, h = (684, 395) if v else (672, 395)

        def pt(a, b):
            return (cx + a * w + 0.065 * b * w, cy + b * h - 0.074 * a * w)

        self.polygon(
            [pt(-0.49, -0.47), pt(0.51, -0.47), pt(0.51, 0.54), pt(-0.49, 0.54)], INK
        )
        self.polygon(
            [pt(-0.5, -0.5), pt(0.5, -0.5), pt(0.5, 0.5), pt(-0.5, 0.5)],
            (245, 233, 203),
        )
        for j in range(6):
            self.line(
                [pt(-0.48, -0.36 + j * 0.14), pt(0.48, -0.36 + j * 0.14)],
                (171, 170, 140),
                2,
            )
        self.line([pt(-0.36, -0.48), pt(-0.36, 0.47)], ORANGE, 3)
        sweep = 0.13 + 0.70 * ease(local / 2.16) if not hole else 1.0
        for j in range(9):
            a = -0.36 + j * 0.085
            if j not in (3, 4, 5) or (not hole and j / 10 > sweep):
                x, y = pt(a, 0.045 + (0.023 if j % 2 else 0))
                self.ellipse(x, y, 10, 8, INK)
                self.line([(x + 6, y), (x + 10, y - 42)], INK, 4)
        px, py = pt(-0.35 + 0.66 * sweep, 0.02)
        if hole:
            growth = 0.32 + 0.68 * ease(local / 0.8)
            radius = 72 * growth
            pts = [
                (
                    cx
                    + radius
                    * (
                        1
                        + 0.052 * math.sin(i * TAU * 7 / 106)
                        + 0.018 * math.cos(i * TAU * 17 / 106)
                    )
                    * math.cos(i * TAU / 106),
                    cy
                    + 0.78
                    * radius
                    * (1 + 0.044 * math.cos(i * TAU * 6 / 106))
                    * math.sin(i * TAU / 106),
                )
                for i in range(107)
            ]
            self.polygon([(x + 7, y + 4) for x, y in pts], EMBER)
            self.polygon(pts, INK)
            self.line(
                [(cx - 19, cy - 19), (cx - 4, cy - 25), (cx + 15, cy - 29)],
                (71, 86, 64),
                2.5,
            )
            self.pencil(cx + 70, cy - 106 - 5 * math.sin(self.b * math.pi), 350, -0.87)
        else:
            self.pencil(
                px,
                py - 3 + 4 * math.sin(self.b * TAU),
                434,
                -1.03 + 0.08 * math.sin(local * 16),
                True,
            )
            for j in range(8):
                dx = (j * 37) % 63 - 50
                dy = (j * 19) % 48 - 8
                self.line([(px + dx, py + dy), (px + dx + 5, py + dy - 3)], EMBER, 3)

    def graph(self, local, shot):
        v = self.portrait
        x, y, w, h = (91, 868, 660, 255) if v else (791, 343, 696, 275)
        for j in range(17):
            a = j / 16
            self.line(
                [(x + a * w, y - 36), (x + a * w, y + h + 48)],
                (96, 119, 94) if j % 4 == 0 else (54, 83, 65),
                3 if j % 4 == 0 else 1.6,
            )
        for j in range(5):
            self.line(
                [(x - 15, y + j * h / 4), (x + w + 15, y + j * h / 4)], (70, 99, 78), 2
            )
        count = 8
        offset = (
            0
            if shot == "grid"
            else (
                -0.035
                if shot == "slide"
                else -0.036 * (0.45 + 0.55 * ease(local / 0.9))
            )
        )
        if shot == "slide":
            offset *= 1 - ease(local / 2.1)
        bob = 11 * math.sin(self.b * TAU) * (0.08 if shot == "grid" else 1)
        for j in range(count):
            xx = x + (j / 8 + 0.0625 + offset) * w
            yy = y + h * 0.66 + bob * (1 if j % 2 else -0.48)
            r = 15 if j != int(self.b * 2) % 8 else 22
            self.ellipse(xx, yy, r, r * 0.73, ORANGE if j % 2 == 0 else PAPER)
            self.line([(xx + 0.7 * r, yy), (xx + 0.7 * r, yy - 52)], PAPER, 4)
        beat = int(self.b)
        phase = self.b - beat
        glide = ease(phase / 0.32)
        step = ((beat - 1) % 4) * (1 - glide) + (beat % 4) * glide
        px = x + (0.0625 + 0.25 * step + offset) * w
        py = y + 0.57 * h - 32 * math.sin(glide * math.pi)
        self.pencil(
            px,
            py - 15 * (1 - self.wood),
            355 if v else 440,
            -1.15 + 0.12 * math.sin(self.b * math.pi),
        )
        self.burst(px, py, self.wood, SUN)
        if shot == "dance":
            # The heel and toe move as a pair; each leaves its own flat ink print.
            for j in range(6):
                fx = x + 55 + j * w * 0.14
                fy = y + h + 80 + (j % 2) * 19
                self.ellipse(fx, fy, 11, 6, EMBER)
                self.ellipse(fx + 15, fy - 8, 8, 5, GOLD)

    def playback(self, local):
        """The percussionist turns into the needle on its own rotating 45."""
        v = self.portrait
        cx, cy, radius = (448, 1070, 340) if v else (1227, 580, 362)

        def groove(a, r):
            return cx + radius * r * math.cos(a), cy + radius * 0.68 * r * math.sin(a)

        self.ellipse(cx + 7, cy + 10, radius, radius * 0.68, INK)
        self.ellipse(cx, cy, radius, radius * 0.68, PINE)
        for j in range(19):
            r = 0.38 + j * 0.032
            self.line(
                [groove(TAU * i / 126, r) for i in range(127)],
                (42, 73, 58) if j % 4 else (77, 98, 73),
                1.8 if j % 4 else 3.2,
            )
        for a in (-2.45, 0.49):
            for j in range(3):
                r = 0.47 + j * 0.20
                self.line(
                    [groove(a + i * 0.008, r) for i in range(51)], (102, 119, 83), 2
                )
        self.ellipse(cx, cy, radius * 0.337, radius * 0.68 * 0.337, EMBER)
        angle = local * TAU * 0.75
        wedge = [(cx, cy)] + [groove(angle + i * 0.022, 0.32) for i in range(32)]
        self.polygon(wedge, ORANGE)
        self.ellipse(cx, cy, radius * 0.055, radius * 0.039, PAPER)
        self.ellipse(cx, cy, 6, 4, INK)
        # As the label rotates, the cut inches inward under the graphite tip.
        px, py = groove(-2.18, 0.85 - 0.12 * ease(local / 4))
        self.pencil(
            px,
            py - 3 * self.hits["snare"],
            405 if v else 480,
            -0.78 + 0.032 * math.cos(self.b * math.pi),
        )

    def band(self, local, shot):
        v = self.portrait
        x, y = (70, 1029) if v else (756, 595)
        width = 700 if v else 800
        self.cymbal(x + 0.79 * width, y - 62, width * 0.20, 205, self.hits["hat"])
        self.keys(x + 0.44 * width, y + 112, width * 0.47, 73, self.hits["keys"])
        self.snare(
            x + 0.285 * width,
            y + 69,
            width * 0.258,
            width * 0.060,
            width * 0.12,
            self.hits["snare"],
        )
        w = self.wood
        self.pencil(
            x + 0.22 * width,
            y + 49 - 24 * (1 - w),
            328 if v else 450,
            -1.10 + 0.135 * math.cos(self.b * math.pi) - 0.15 * w,
        )
        self.burst(x + 0.22 * width, y + 51, w, INK)
        if self.t > 66 or shot == "brand":
            self.pencil(
                x + 0.76 * width,
                y - 78 - 18 * (1 - self.hits["hat"]),
                217 if v else 237,
                -1.35 + 0.18 * math.sin(self.b * TAU),
            )
        if self.t > 70:
            self.pencil(
                x + 0.58 * width,
                y + 116 - 17 * (1 - self.hits["keys"]),
                170 if v else 198,
                -1.62 + 0.23 * math.cos(self.b * math.pi),
            )

    def spotlight(self, local):
        v = self.portrait
        cx, cy = (443, 1175) if v else (1144, 726)
        self.polygon(
            [(cx - 94, 0), (cx + 92, 0), (cx + 292, cy), (cx - 290, cy)], (39, 73, 54)
        )
        self.ellipse(cx, cy, 292, 57, (86, 104, 72))
        self.ellipse(cx, cy + 3, 239, 40, (109, 117, 75))
        self.pencil(
            cx,
            cy - 8 - (1 - self.wood) * 25,
            518,
            -1.57 + 0.31 * math.sin(self.b * math.pi / 2),
        )
        self.burst(cx, cy - 5, self.wood, PAPER)

    def lyrics(self, phrase, local, shot, background):
        v = self.portrait
        dark = background == PINE
        primary = PAPER if dark else PINE
        rows = phrase["rows"]
        opening = shot == "opening" and self.t < 2.08
        if opening:
            rows = ["KEEP", "THAT", "PART."]
        duration = self.score.beat
        title = shot in ("opening", "chorus", "closing") and (
            shot != "opening" or opening
        )
        cap = (128 if v else 181) if title else (118 if v else 146)
        maxwidth = 665 if v else 680
        letters = [letter_block(s) for s in rows]
        # Keep a shared cap height. A long line is allowed a slight condensed cut.
        longest = max(im.width / im.height for im in letters)
        cap = min(cap, maxwidth * 1.12 / longest)
        cap = max(45, cap)
        gap = cap * 0.095
        total = len(rows) * cap + (len(rows) - 1) * gap
        left = 70 if v else 84
        top = 385 - total / 2 if v else 463 - total / 2
        if title:
            self.lettering(
                "FORT ROCK MEDIA",
                left,
                top - 55,
                30 if v else 34,
                ORANGE if dark else EMBER,
                small=True,
            )
        for j, s in enumerate(rows):
            enter = (
                1.0
                if opening or (shot == "closing" and local > 2.1)
                else ease((local - phrase["attacks"][j] * duration + 0.12) / 0.21)
            )
            # A ghosted lyric remains in place ahead of the voice; each entrance inks it.
            pre = (80, 104, 80) if dark else (177, 170, 140)
            ink = tuple(
                round(pre[k] * (1 - enter) + primary[k] * enter) for k in range(3)
            )
            if shot == "brand" and j == 1:
                ink = ORANGE if dark else EMBER
            self.lettering(
                s, left + 14 * (1 - enter), top + j * (cap + gap), cap, ink, maxwidth
            )
        if shot == "again":
            # Two return strokes echo the shape of a reel reversing.
            for i in range(2):
                xx = left + 53 * i
                yy = top + total + 40
                self.polygon([(xx, yy + 17), (xx + 26, yy), (xx + 26, yy + 34)], EMBER)

    def frame(self, t):
        self.t = t
        self.b = t / self.score.beat
        i = max(0, bisect_right(self.score.starts, t) - 1)
        phrase = self.score.data["phrases"][i]
        local = t - self.score.starts[i]
        shot = phrase["shot"]
        self.hits = {k: self.score.hit(k, t) for k in self.score.lanes}
        self.wood = max(self.hits[k] for k in ("edge", "pencil", "eraser"))
        back = PINE if shot in ("slide", "grid", "dance", "solo") else PAPER
        if shot == "erase":
            back = EMBER
        self.im = self.background[back].copy()
        self.d = ImageDraw.Draw(self.im)
        if shot in ("opening", "snare", "chorus", "closing"):
            self.hero(t, shot)
        elif shot == "desk":
            self.desk(local)
        elif shot in ("erase", "hole"):
            self.erase(local, shot == "hole")
        elif shot in ("slide", "grid", "dance"):
            self.graph(local, shot)
        elif shot == "again":
            self.playback(local)
        elif shot == "solo":
            self.spotlight(local)
        else:
            self.band(local, shot)
        if not (shot == "solo" and t >= 1867 / FPS):
            self.lyrics(phrase, local, shot, back)
        self.im.paste(PAPER, (0, 0, *self.size), self.pinholes)
        return self.im


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("format", choices=("landscape", "portrait"))
    parser.add_argument("--score", type=Path, default=HERE / "cues.json")
    parser.add_argument(
        "--height",
        type=int,
        help="even 16:9 or 9:16 output height; defaults to full HD",
    )
    parser.add_argument(
        "--still", type=float, help="save one PNG at a local edit time in seconds"
    )
    parser.add_argument("--out", type=Path, required=True)
    a = parser.parse_args()
    portrait = a.format == "portrait"
    score = Score(a.score)
    height = a.height or (1920 if portrait else 1080)
    if height <= 0:
        parser.error("height must be positive")
    stage = Stage(score, portrait, height)
    if any(size % 2 for size in stage.size):
        parser.error("use dimensions with even width and height")
    start = (score.data["short_bar"] - 1) * 4 * score.beat if portrait else 0
    duration = score.data["short_seconds" if portrait else "full_seconds"]
    a.out.parent.mkdir(parents=True, exist_ok=True)
    if a.still is not None:
        if not 0 <= a.still < duration:
            parser.error("still is outside the selected cut")
        stage.frame(start + a.still).save(a.out)
        return
    with tempfile.TemporaryDirectory(dir=a.out.parent) as work:
        movie = Path(work) / "plate.mp4"
        size = "x".join(map(str, stage.size))
        command = [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            size,
            "-r",
            str(FPS),
            "-i",
            "pipe:0",
            "-an",
            "-vf",
            "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=limited",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-threads",
            "4",
            "-crf",
            "16",
            "-movflags",
            "+faststart",
            str(movie),
        ]
        with subprocess.Popen(command, stdin=subprocess.PIPE) as proc:
            try:
                for i in range(math.ceil(duration * FPS)):
                    proc.stdin.write(stage.frame(start + i / FPS).tobytes())
                proc.stdin.close()
                if proc.wait():
                    raise RuntimeError("FFmpeg failed")
            finally:
                if proc.poll() is None:
                    proc.kill()
        movie.replace(a.out)


if __name__ == "__main__":
    main()
