"""A chestnut in section. Rewind the same drawing to change one condition."""

from functools import cache
from math import cos, pi, sin
from random import Random

from PIL import Image, ImageDraw, ImageFont

INK = "#32132a"
PAPER = "#fff2c8"
BLUE = "#91f6ec"
RED = "#fb5737"
GOLD = "#ffc24e"


def ease(x, start, stop):
    f = max(0, min(1, (x - start) / (stop - start)))
    return f * f * (3 - 2 * f)


def curve(start, *segments):
    """Each segment is a quadratic control point and end point."""
    path = [start]
    for cx, cy, x, y in segments:
        a, b = path[-1]
        for i in range(1, 25):
            t = i / 24
            s = 1 - t
            path.append(
                (
                    a * s * s + 2 * cx * s * t + x * t * t,
                    b * s * s + 2 * cy * s * t + y * t * t,
                )
            )
    return path


def shape(d, path, color, width=0, outline=INK):
    d.polygon(path, color)
    if width:
        d.line([*path, path[0]], outline, width, joint="curve")


def dot(d, x, y, r, color):
    d.ellipse((x - r, y - r, x + r, y + r), color)


@cache
def face(size, serif):
    for family in (
        ("Georgia Bold.ttf", "DejaVuSerif-Bold.ttf", "georgiab.ttf")
        if serif
        else ("Arial Bold.ttf", "DejaVuSans-Bold.ttf", "arialbd.ttf")
    ):
        try:
            return ImageFont.truetype(family, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


def label(d, x, y, text, size, fill=PAPER, serif=False):
    d.text((x, y), text, fill, face(size, serif), anchor="mm")


def backdrop():
    im = Image.new("RGB", (1080, 1920), "#101e36")
    d = ImageDraw.Draw(im)
    for i in range(820, 0, -4):
        k = (820 - i) / 820
        dot(d, 540, 776, i, (16, 30 + int(k * 74), 54 + int(k * 49)))
    rng = Random(91)
    for _ in range(24000):
        x, y = rng.randrange(1080), rng.randrange(1540)
        d.point((x, y), "#28606b" if y < 1230 else "#253249")
    for side in (1, -1):
        for i in range(3):
            x = 540 + side * (198 + 60 * i)
            y = 156 - 4 * i
            for direction in (-1, 1):
                shape(
                    d,
                    curve(
                        (x, y),
                        (
                            x + side * 10,
                            y + direction * 30,
                            x + side * 62,
                            y + direction * 32,
                        ),
                        (x + side * 46, y + direction * 4, x, y),
                    ),
                    "#5ab59f",
                )
        d.line((540 + side * 185, 164, 540 + side * 385, 144), BLUE, 3)
    label(d, 540, 156, "C H E S T N U T", 40, BLUE)
    d.ellipse((64, 1135, 1016, 1219), "#0b182c")
    return im


def specimen(inside):
    """Two registered plates. Shell, skin and kernel have separate contours."""
    im = Image.new("RGBA", (1080, 1240))
    d = ImageDraw.Draw(im)
    rng = Random(27)
    hull = curve(
        (535, 455),
        (551, 500, 676, 540),
        (944, 627, 949, 884),
        (961, 1180, 549, 1181),
        (120, 1188, 132, 898),
        (138, 666, 388, 555),
        (498, 507, 535, 455),
    )
    shape(d, hull, "#773232", 15)
    # Fine dry styles at the point and a pale basal scar.
    for j in range(-4, 5):
        hair = curve(
            (534 + j * 5, 494), (543 + j * 6, 467, 539 + j * 9, 439 + 7 * cos(j * 12.4))
        )
        d.line(hair, INK, 9)
        d.line(hair, "#ffa75b", 4)
    base = curve(
        (222, 1072),
        (325, 1036, 472, 1091),
        (615, 1131, 845, 1080),
        (747, 1176, 530, 1170),
        (302, 1168, 222, 1072),
    )
    shape(d, base, "#df9151", 6)
    for _ in range(250):
        x = rng.randrange(282, 789)
        y = rng.randrange(1119, 1160)
        if abs(x - 530) ** 2 / 265**2 + (y - 1110) ** 2 / 54**2 < 1:
            d.line((x, y, x + 4, y + 2), "#9c4c36", 3)

    if inside:
        skin = curve(
            (533, 532),
            (591, 561, 672, 586),
            (902, 673, 905, 891),
            (909, 1127, 541, 1127),
            (172, 1136, 177, 890),
            (180, 695, 401, 603),
            (480, 572, 533, 532),
        )
        shape(d, skin, "#f19050", 9)
        kernel = curve(
            (531, 564),
            (575, 586, 660, 613),
            (886, 702, 879, 898),
            (862, 1093, 616, 1099),
            (489, 1103, 394, 1090),
            (211, 1078, 200, 905),
            (196, 717, 410, 625),
            (477, 594, 531, 564),
        )
        shape(d, kernel, "#efaa4a", 6)
        shape(
            d,
            curve(
                (539, 577),
                (591, 604, 662, 627),
                (850, 699, 840, 867),
                (830, 1030, 669, 1043),
                (180, 1098, 211, 892),
                (205, 707, 539, 577),
            ),
            "#ffe387",
        )
        for _ in range(950):
            x, y = rng.randrange(216, 868), rng.randrange(650, 1085)
            if ((x - 539) / 310) ** 2 + ((y - 868) / 210) ** 2 < 1:
                dot(d, x, y, rng.uniform(1, 3), rng.choice(("#ebad54", PAPER)))
        # Folded cotyledons.
        shape(
            d,
            curve(
                (521, 566),
                (564, 684, 514, 729),
                (486, 770, 542, 843),
                (513, 764, 543, 742),
                (595, 680, 544, 571),
            ),
            "#ca7c37",
        )
        shape(
            d,
            curve(
                (530, 1104),
                (481, 1018, 573, 993),
                (635, 959, 596, 881),
                (616, 961, 560, 966),
                (456, 1001, 478, 1100),
            ),
            "#c17633",
        )
        d.line(curve((246, 829), (286, 711, 433, 651)), PAPER, 16)
    else:
        shape(
            d,
            curve(
                (529, 495),
                (554, 530, 687, 578),
                (923, 668, 891, 884),
                (865, 1101, 585, 1076),
                (146, 1047, 152, 889),
                (167, 674, 529, 495),
            ),
            "#af4932",
        )
        shape(
            d,
            curve(
                (521, 519),
                (573, 567, 687, 605),
                (842, 676, 795, 833),
                (765, 959, 548, 942),
                (137, 934, 217, 778),
                (290, 651, 521, 519),
            ),
            "#cd6036",
        )
        # Curved grain, following the walls from tip to scar.
        for j in range(-19, 20):
            path = curve(
                (535 + j, 516 + abs(j) * 1.6),
                (542 + 29 * j, 761, 535 + 17 * j, 1053 + sin(j) * 20),
            )
            a = rng.randint(1, 11)
            d.line(
                path[a : a + rng.randint(5, 13)],
                rng.choice(("#e9793c", "#a34134")),
                rng.randrange(2, 5),
            )
        shape(
            d,
            curve(
                (248, 817),
                (283, 688, 451, 613),
                (364, 673, 305, 796),
                (278, 843, 248, 817),
            ),
            "#ffb564",
        )
        d.line(curve((261, 793), (288, 734, 324, 706)), PAPER, 11)
        dot(d, 248, 851, 16, PAPER)
        d.line(curve((833, 656), (976, 831, 892, 972)), "#ee8540", 9)
    return im


def cross(d, a, b, spread):
    # The lips of the cut lift apart as the shell peels.
    for sign, amount in ((1, a), (-1, b)):
        if amount <= 0:
            continue
        end = 123 * (2 * amount - 1)
        path = [(516 + sign * t, 790 + t) for t in (-123, end)]
        for col, w in ((INK, 42), ("#f28e49", 25), (PAPER, 12)):
            d.line(path, col, int(w + 42 * spread))
    if spread:
        r = 138 * spread
        dot(d, 516, 790, r + 4, INK)
        dot(d, 516, 790, r, GOLD)
        dot(d, 508, 781, r * 0.84, "#ffe387")
        d.arc(
            (516 - r * 0.72, 790 - r * 0.72, 516 + r * 0.72, 790 + r * 0.72),
            190,
            271,
            PAPER,
            12,
        )
        for j in range(4):
            angle = j * pi / 2

            def local(x, y, angle=angle):
                return 516 + x * cos(angle) - y * sin(angle), 790 + y * cos(
                    angle
                ) + x * sin(angle)

            tip = 27 + spread * (154 + 14 * sin(j * 5))
            a = local(122, -109)
            b = local(122, 109)
            ridge = curve(a, (*local(tip, -56), *local(tip, 9)), (*local(tip, 74), *b))
            base = curve(b, (*local(tip * 0.63, 0), *a))
            shape(d, ridge + base, "#ffa753", 7)
            d.line(ridge[6:32], PAPER, 4)


def arrow(d, x, y, angle, length):
    def p(u, v):
        return (
            x + u * cos(angle) - v * sin(angle),
            y + u * sin(angle) + v * cos(angle),
        )

    shape(
        d,
        [
            p(0, -10),
            p(length - 25, -10),
            p(length - 25, -25),
            p(length, 0),
            p(length - 25, 25),
            p(length - 25, 10),
            p(0, 10),
        ],
        RED,
        5,
    )


def heat_waves(d, t, heat):
    for i in range(9):
        x = 220 + 80 * i
        path = [(x + 9 * sin(0.12 * j + 6 * t), 1356 - j * heat) for j in range(84)]
        d.line(path, RED, 21)
        d.line(path, GOLD, 8)


def steam(d, t, vent, force, pressure):
    for i in range(32):
        u = (i / 32 + t * 0.75) % 1
        x = 526 + 201 * sin(i * 5.5) * (1 - u) + 165 * u + 22 * sin(11 * u + i) * u
        y = 953 - 289 * u + 51 * cos(i * 1.72) * (1 - u)
        if not vent:
            x = 540 + 202 * cos(i * 2.4 + 3 * t) * sin(pi * u)
            y = 986 - 288 * u
        r = force * (8 + 9 * sin(pi * u))
        dot(d, x, y, r + 3, "#166984")
        dot(d, x, y, r, BLUE)
    if vent:
        for i in range(26):
            u = (i / 26 + t * 0.97) % 1
            x = 686 + 160 * u + u * 43 * sin(10 * u + i * 3.71)
            y = 666 - 311 * u
            r = force * (11 + 6 * sin(i + 3 * t)) * sin(pi * u) ** 0.4
            dot(d, x, y, r, BLUE)
        for i in range(3):
            path = [
                (733 + i * 24 + 40 * sin(7 * u + 3 * t) * u + 99 * u, 540 - 169 * u)
                for u in (j / 40 for j in range(41))
            ]
            d.line(path, PAPER, 7)
    elif pressure > 0.37:
        for i in range(6):
            a = i * pi / 3
            arrow(
                d,
                542 + 174 * cos(a),
                855 + 96 * sin(a),
                a,
                32 + 85 * pressure + 10 * sin(t * 8),
            )


def frames(plan):
    back, shell, section = backdrop(), specimen(False), specimen(True)
    tick = 0
    for beat in plan["beats"]:
        count = round(beat["seconds"] * 30)
        scene = beat["scene"]
        for frame in range(count):
            f = frame / count
            t = tick / 30
            tick += 1
            # Drive motion from the local beat, even when speech changes its length.
            reveal = 1
            a = b = spread = heat = pressure = vent = burst = 0
            if scene == "cross":
                title = "Just for peeling?"
                reveal = 0
                a = 1
                b = 1
                spread = ease(f, 0.13, 0.79)
            elif scene == "whole":
                title = "Uncut" if f < 0.46 else "40–60% water"
                a = b = spread = 1 - ease(f, 0, 0.17)
                reveal = ease(f, 0.34, 0.65)
            elif scene == "pressure":
                title = "Trapped steam"
                heat = ease(f, 0, 0.18)
                pressure = ease(f, 0.16, 0.83)
                burst = ease(f, 0.86, 0.96)
            elif scene == "score":
                title = "Rewind" if f < 0.24 else "Through both layers"
                heat = pressure = 1 - ease(f, 0, 0.21)
                burst = 1 - ease(f, 0, 0.11)
                vent = ease(f, 0.34, 0.53)
            elif scene == "vent":
                title = "Steam escapes"
                vent = 1
                heat = ease(f, 0, 0.18)
            elif scene == "peel":
                title = "One slit" if f < 0.42 else "Two slits"
                reveal = heat = 1 - ease(f, 0, 0.21)
                vent = reveal
                a = 1
                b = ease(f, 0.4, 0.51)
                spread = ease(f, 0.64, 0.88)
            else:
                raise ValueError(f"Unknown chestnut scene: {scene}")

            im = back.copy()
            d = ImageDraw.Draw(im)
            label(d, 540, 271, title, 83 if len(title) < 17 else 74, PAPER, True)

            nut = shell.copy() if reveal < 1 else section.copy()
            pen = ImageDraw.Draw(nut)
            cross(pen, a, b, spread)
            if 0 < reveal < 1:
                x = round(1080 * (1 - reveal))
                nut.paste(section.crop((x, 0, 1080, 1240)), (x, 0))
            if reveal and scene in ("whole", "pressure"):
                water = reveal if scene == "whole" else 1 - ease(f, 0, 0.25)
                for j in range(9):
                    x = 345 + 182 * (j % 3) + 12 * sin(j * 4 + t * 3)
                    y = 727 + 122 * (j // 3) + 9 * cos(j * 3 + t * 4)
                    r = water * (28 + 4 * sin(j + t * 4))
                    if r > 1 and x - r >= 1080 * (1 - reveal):
                        shape(
                            pen, [(x - r, y), (x, y - 1.8 * r), (x + r, y)], "#145673"
                        )
                        dot(pen, x, y, r, "#145673")
                        dot(pen, x, y, 0.8 * r, "#43d7ed")
                        dot(pen, x - 0.26 * r, y - 0.09 * r, 0.31 * r, PAPER)

            opening = max(vent, burst * 2.8)
            if opening:
                w = opening * 28
                gap = [
                    (686 - w, 614 - w * 0.53),
                    (743 - w, 501 - w * 0.53),
                    (743 + w, 501 + w * 0.53),
                    (686 + w, 614 + w * 0.53),
                ]
                shape(pen, gap, (0, 0, 0, 0))
                pen.line([gap[0], (714 - w, 554 - w * 0.45)], INK, 6)
                pen.line([gap[3], (714 + w, 554 + w * 0.45)], INK, 6)
            if scene == "score" and f > 0.34:
                pen.line([(718, 410), (703, 410), (647, 548)], PAPER, 5)
                dot(pen, 647, 548, 9, PAPER)
                label(pen, 790, 410, "shell", 52)
                if f > 0.63:
                    pen.line([(284, 567), (356, 540), (466, 583)], PAPER, 5)
                    dot(pen, 466, 583, 9, PAPER)
                    label(pen, 191, 567, "skin", 52)

            if heat and (pressure or scene == "vent"):
                steam(pen, t, vent or burst, heat, pressure)
            if burst:
                for j in range(7):
                    x = 719 + (149 + 108 * sin(j * 17)) * burst
                    y = 548 - (99 + 79 * cos(j * 19)) * burst
                    r = (20 + 9 * sin(j)) * burst
                    shape(
                        pen,
                        [(x - r, y), (x + 7, y - 2 * r), (x + r, y + r)],
                        "#df794a",
                        6,
                    )
            shift = round(7 * sin(71 * t) * pressure * (1 - burst))
            im.paste(nut, (shift, 0), nut)
            # Push toward the vent during the rerun, keeping the title still.
            zoom = 0
            if scene == "score":
                zoom = ease(f, 0.14, 0.86)
            elif scene == "vent":
                zoom = 1 - ease(f, 0.63, 1)
            if zoom:
                crop = (44 * zoom, 340, 1080 - 7 * zoom, 1350 - 47 * zoom)
                im.paste(
                    im.resize((1080, 1010), Image.Resampling.BILINEAR, box=crop),
                    (0, 340),
                )
            if heat:
                heat_waves(d, t, heat)
            yield im
