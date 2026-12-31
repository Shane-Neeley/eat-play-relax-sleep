"""A moving road and a simplified turbo flow diagram on one portrait canvas."""

from functools import cache
from math import cos, pi, radians, sin, tau

from PIL import Image, ImageDraw, ImageFont

INK, PAPER, GOLD = "#0a112b", "#fff7db", "#ffde57"
FIRE, ICE = "#ff7248", "#51e2ff"
SILVER, STEEL = "#c1d7e2", "#65739a"


def smooth(t):
    t = max(0, min(t, 1))
    return t * t * (3 - 2 * t)


@cache
def font(size):
    for name in (
        "Arial Bold.ttf",
        "DejaVuSans-Bold.ttf",
        "LiberationSans-Bold.ttf",
        "arialbd.ttf",
    ):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def label(d, x, y, title, size, color=PAPER, stroke=4):
    d.text(
        (x, y),
        title,
        color,
        font(size),
        anchor="mm",
        stroke_width=stroke,
        stroke_fill=INK,
    )


def circle(d, x, y, radius, color, outline=None, width=1):
    d.ellipse((x - radius, y - radius, x + radius, y + radius), color, outline, width)


def polar(x, y, r, a):
    return x + r * cos(a), y + r * sin(a)


def sedan(phase):
    """Side elevation. Draw each wheel on its axle before rotating the car uphill."""
    body = Image.new("RGBA", (1000, 340))
    d = ImageDraw.Draw(body)
    d.ellipse((21, 279, 988, 328), "#0c1126")
    d.polygon(
        [
            (35, 131),
            (183, 120),
            (299, 46),
            (345, 29),
            (550, 29),
            (605, 49),
            (748, 136),
            (949, 156),
            (978, 180),
            (984, 254),
            (947, 271),
            (105, 278),
            (21, 250),
        ],
        "#ec364a",
        INK,
        11,
    )
    d.polygon(
        [
            (32, 176),
            (615, 176),
            (975, 191),
            (974, 253),
            (907, 266),
            (98, 271),
            (31, 246),
        ],
        "#ae1e43",
    )
    d.polygon([(168, 130), (320, 45), (555, 41), (606, 62), (745, 147)], INK)
    d.polygon([(230, 123), (334, 56), (439, 54), (449, 128)], "#48799d")
    d.polygon([(478, 55), (549, 55), (584, 67), (698, 136), (483, 130)], "#48799d")
    d.polygon([(235, 124), (336, 57), (401, 55), (343, 75), (336, 125)], "#233657")
    d.polygon([(529, 57), (550, 57), (585, 69), (695, 135), (641, 134)], "#a3d9df")
    d.polygon([(478, 64), (539, 64), (495, 80), (484, 126)], "#233657")
    d.line((302, 82, 342, 55, 552, 55, 598, 79), "#ffe5ac", 5)
    d.line((36, 141, 162, 134, 742, 151, 967, 177), "#ff9f75", 7)
    d.polygon([(726, 142), (789, 123), (835, 124), (835, 149)], "#fa4f4f", INK, 5)
    d.line((821, 130, 832, 131, 832, 143), INK, 7)
    d.polygon(
        [(23, 135), (13, 99), (105, 101), (90, 109), (63, 110), (65, 133)],
        "#e8314b",
        INK,
        6,
    )
    for x, y in ((295, 132), (469, 137), (690, 144)):
        d.line((x, y, x + 12, 209, x + 5, 257), "#601832", 4)
    d.line((511, 127, 541, 127, 555, 136, 511, 136), INK, 10)
    d.rounded_rectangle((644, 119, 689, 149), 10, "#24304b", INK, 6)
    d.line((651, 123, 679, 123), SILVER, 4)
    for x in (320, 496):
        d.rounded_rectangle((x, 153, x + 44, 164), 3, INK)
    d.line((35, 204, 978, 215), INK, 14)
    d.line((40, 200, 974, 212), "#8190ac", 3)
    d.line((43, 243, 95, 260, 918, 257, 975, 250), "#4b233f", 15)
    d.polygon([(31, 148), (122, 151), (110, 184), (31, 183)], "#fe7f53", INK, 5)
    d.line((33, 165, 114, 167), "#ff3442", 10)
    d.polygon([(894, 181), (971, 186), (978, 212), (915, 208)], "#fff6bf", INK, 5)
    d.line((909, 188, 920, 203), "#ffaa43", 7)
    d.line((937, 230, 964, 230), GOLD, 9)
    d.line((10, 257, 64, 256), SILVER, 9)
    for x in (213, 787):
        y = 244
        for radius, color in (
            (89, INK),
            (77, "#25334b"),
            (69, INK),
            (52, SILVER),
            (44, INK),
        ):
            circle(d, x, y, radius, color)
        for i in range(6):
            a = phase + tau * i / 6
            d.line((x, y, *polar(x, y, 46, a)), SILVER, 15)
        circle(d, x, y, 17, STEEL, INK, 4)
        circle(d, x, y, 7, PAPER)
    return body


def road(frame, t, zoom, grade):
    """Slide the diagram into view as the car recedes into the upper third."""
    d = ImageDraw.Draw(frame)
    ground = round(1030 - zoom * 674)
    scale = 1 - zoom * 0.5
    x = round(540 - zoom * 205)
    tilt = radians(grade)
    for y in range(0, ground, 3):
        f = y / ground
        d.rectangle(
            (0, y, 1080, y + 2),
            (int(36 + 218 * f), int(40 + 100 * f), int(100 + 20 * f)),
        )
    sun_x = round(770 - 346 * zoom)
    sun_y = ground - round(350 * scale)
    r = round(202 * scale)
    circle(d, sun_x, sun_y, r, "#ffd668")
    for i in range(1, 7):
        y = sun_y + round(i * r / 7)
        half = int((r * r - (y - sun_y) ** 2) ** 0.5)
        d.line((sun_x - half, y, sun_x + half, y), "#f98966", i + 3)
    for j, col in enumerate(("#974369", "#462d60", "#211f45")):
        ridge = []
        for u in range(0, 1101, 10):
            k = u / scale + (12 + j * 20) * t
            h = (
                304
                - 77 * j
                + 86 * sin(k * 0.009 + j * 7)
                + 20 * sin(k * 0.04)
                + 9 * cos(k * 0.1)
            )
            ridge.append((u, ground - int(h * scale)))
        d.polygon([(0, ground), *ridge, (1100, ground)], col)
    for j in range(17):
        u = (92 * j - t * 170) % 1420 - 180
        y = ground + (x - u) * tilt
        h = scale * (80 + 75 * (1 + sin(j * 5.7)))
        d.polygon([(u - h * 0.22, y), (u, y - h), (u + h * 0.22, y)], INK)
    left, right = ground + x * tilt, ground + (x - 1080) * tilt
    d.polygon([(0, left - 17), (1080, right - 17), (1080, 1920), (0, 1920)], INK)
    d.line((0, left - 8, 1080, right - 8), STEEL, 6)
    for j in range(7):
        u = j * 190 - (t * 900) % 190
        y = ground + (x - u) * tilt + 24
        d.line((u, y, u + 100, y - 100 * tilt), GOLD, round(11 * scale))
    car = sedan(t * 5.3)
    w = round(950 - zoom * 444)
    car = car.resize((w, round(0.34 * w)), Image.Resampling.BICUBIC)
    if grade:
        car = car.rotate(grade, Image.Resampling.BICUBIC, expand=True)
    frame.paste(
        car,
        (
            x - car.width // 2,
            ground - round(w * 0.14) - car.height // 2 + round(2 * sin(t * 9)),
        ),
        car,
    )
    offset = round(-1050 * zoom)
    if zoom < 1:
        label(d, 540, 163 + offset, "1 9 9 4     /     S U B A R U", 48, GOLD)
        label(d, 540, 286 + offset, "LEGACY", 188, PAPER, 9)
        label(d, 540, 407 + offset, "S P O R T    S E D A N", 45)
        label(d, 540, 1176 - offset, "2.2 L     /     TURBO     /     160 HP", 54, GOLD)


def gauge(d, boost, zoom):
    x, y = 817, 213 - round(820 * (1 - zoom))

    def tick(a, r):
        return polar(x, y, r, radians(150 + 240 * a))

    for r, c in ((166, INK), (157, SILVER), (150, STEEL), (140, INK)):
        circle(d, x, y, r, c)
    for low, high, c in (
        (0, 0.52, SILVER),
        (0.53, 0.67, "#71f8af"),
        (0.68, 1, "#ff4450"),
    ):
        d.arc(
            (x - 126, y - 126, x + 126, y + 126),
            150 + 240 * low,
            150 + 240 * high,
            c,
            17,
        )
    for k in range(21):
        d.line((*tick(k / 20, 104), *tick(k / 20, 90 if k % 5 else 80)), PAPER, 4)
    d.polygon([tick(boost, 122), tick(boost + 0.42, 29), tick(boost - 0.42, 29)], GOLD)
    circle(d, x, y, 16, PAPER, INK, 5)
    label(d, x, y + 71, "BOOST", 38, FIRE if boost > 0.68 else PAPER)


def wheel(d, x, y, angle, hot):
    light, mid, dark = (
        ("#ffd98a", FIRE, "#8e2936") if hot else ("#e3ffff", ICE, "#18518c")
    )
    for r, c in ((137, INK), (129, SILVER), (121, STEEL), (110, INK), (99, dark)):
        circle(d, x, y, r, c)
    for i in range(8):
        a = tau * i / 8 + angle
        p = [
            polar(x, y, r, a + shift)
            for r, shift in ((12, 0), (68, 0.16), (99, 0.48), (82, 0.76), (17, 0.51))
        ]
        d.polygon(p, mid, INK, 4)
        d.line(p[:3], light, 6)
    circle(d, x, y, 32, SILVER, INK, 6)
    d.regular_polygon((x, y, 18), 6, rotation=angle * 180 / pi, fill=INK)
    circle(d, x, y, 8, PAPER)


def diagram(frame, phase, rpm, gate, reveal, step):
    d = ImageDraw.Draw(frame)
    hot, cold, axle = 350, 773, 902
    # Both paths meet the engine above. Only the shaft crosses the air gap.
    bypass = [
        (hot - 25, 621),
        (148, 621),
        (102, 667),
        (102, 1118),
        (148, 1164),
        (hot - 25, 1164),
    ]
    exhaust = [(hot, 501), (hot, 1238)]
    intake = [(cold, 1238), (cold, 501)]
    for width, base, a, b in (
        (90, STEEL, STEEL, STEEL),
        (78, SILVER, SILVER, SILVER),
        (68, INK, INK, INK),
        (55, "#672535", "#672535", "#12487e"),
    ):
        d.line(exhaust, a, width)
        if reveal:
            d.line(bypass, base, width, joint="curve")
        d.line(intake, b, width)
    for x, sign, color in ((hot, 1, FIRE), (cold, -1, ICE)):
        for i in range(11):
            y = 870 + sign * ((i * 65 + phase) % 715 - 357)
            d.line(
                (x - 18, y - 10 * sign, x, y + 9 * sign, x + 18, y - 10 * sign),
                color,
                10,
                joint="curve",
            )
    if reveal:
        if gate:
            # Arrows travel the bypass in order, with a delay after the valve opens.
            distance = 0
            for (x0, y0), (x1, y1) in zip(bypass, bypass[1:]):
                length = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
                dx, dy = (x1 - x0) / length, (y1 - y0) / length
                s = (phase - distance) % 74
                while s < length and distance + s < gate * 1140:
                    x, y = x0 + s * dx, y0 + s * dy
                    d.line(
                        (
                            x - 11 * dx - 14 * dy,
                            y - 11 * dy + 14 * dx,
                            x + 9 * dx,
                            y + 9 * dy,
                            x - 11 * dx + 14 * dy,
                            y - 11 * dy - 14 * dx,
                        ),
                        GOLD,
                        9,
                    )
                    s += 74
                distance += length
        circle(d, 102, axle, 59, None, GOLD, 6)
        a = gate * 1.34
        d.line((*polar(102, axle, 45, a), *polar(102, axle, -45, a)), INK, 28)
        d.line((*polar(102, axle, 45, a), *polar(102, axle, -45, a)), GOLD, 17)
        circle(d, 102, axle, 10, PAPER, INK, 4)
        d.line((142, 855, 191, 806, 191, 742), GOLD, 6)
        label(d, 166, 709, "WASTEGATE", 38, GOLD)
    d.rounded_rectangle((hot - 68, 432, cold + 68, 514), 26, "#273655", SILVER, 5)
    label(d, 560, 470, "ENGINE", 45)
    label(d, hot, 553, "EXHAUST", 41, FIRE)
    label(d, cold, 553, "BOOSTED AIR", 41, ICE)
    for width, c in ((65, INK), (51, STEEL), (30, SILVER), (9, PAPER)):
        d.line((hot, axle, cold, axle), c, width)
    for x in (507, 613):
        d.rounded_rectangle((x - 10, axle - 41, x + 10, axle + 41), 6, GOLD, INK, 4)
    if step >= 1.36:
        label(d, 560, 820, "SHAFT", 34, GOLD if step < 2 else PAPER)
    wheel(d, hot, axle, rpm, True)
    wheel(d, cold, axle, rpm, False)
    if step >= 1.16:
        label(d, hot, 1082, "TURBINE", 40, FIRE)
    if step >= 1.55:
        label(d, cold, 1082, "COMPRESSOR", 40, ICE)
    label(d, hot, 1286, "TAILPIPE", 41)
    label(d, cold, 1286, "FRESH AIR", 41)


def frames(plan):
    """A shared animation clock keeps the shaft and two wheels in phase."""
    t = phase = angle = 0
    for step, beat in enumerate(plan["beats"]):
        count = round(beat["seconds"] * 30)
        for i in range(count):
            progress = i / count
            zoom = smooth((progress - 0.83) / 0.17) if step == 0 else 1
            grade = (
                0,
                0,
                smooth(progress / 0.3),
                1 - smooth(progress / 0.3),
                smooth(progress / 0.3),
                1,
            )[step]
            boost = (
                0.13,
                0.13 + 0.07 * smooth(progress),
                0.20 + 0.73 * smooth((progress - 0.09) / 0.77),
                0.93 - 0.73 * smooth(progress / 0.27),
                0.20
                + 0.45 * smooth((progress - 0.09) / 0.42)
                - 0.05 * smooth((progress - 0.61) / 0.27),
                0.60,
            )[step]
            gate = (0, 0, 0, 0, smooth((progress - 0.34) / 0.24), 1)[step]
            frame = Image.new("RGB", (1080, 1920), INK)
            road(frame, t, zoom, grade * 10)
            if zoom:
                gauge(ImageDraw.Draw(frame), boost, zoom)
                layer = frame if zoom == 1 else Image.new("RGB", (1080, 1350), INK)
                diagram(
                    layer,
                    phase,
                    angle,
                    gate,
                    step >= 4 or (step == 3 and progress > 0.23),
                    step + progress,
                )
                if zoom < 1:
                    frame.paste(
                        layer.crop((0, 425, 1080, 1350)),
                        (0, 425 + round(1495 * (1 - zoom))),
                    )
                    ImageDraw.Draw(frame).rectangle((0, 1350, 1080, 1920), INK)
            yield frame
            phase += (170 + 340 * boost) / 30
            angle += (1.8 + 5.4 * boost) / 30
            t += 1 / 30
