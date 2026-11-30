"""Place the same 377 seed forms by a rational turn, then by the golden angle."""

import numpy as np
from PIL import Image, ImageDraw


def ramp(a, b, t):
    x = float(np.clip((t - a) / (b - a), 0, 1))
    return x * x * (3 - 2 * x)


class Scene:
    count = 377
    golden = (3 - np.sqrt(5)) / 2
    rational = 3 / 8

    def __init__(self, width: int, height: int, seed: int):
        self.w, self.h = width, height
        self.center = np.array([0.647 * width, 0.493 * height])
        self.radius = 0.430 * height
        self.inset = np.array([0.185 * width, 0.408 * height])
        self.inset_radius = 0.165 * height
        rng = np.random.default_rng(seed)
        k = np.arange(self.count)
        self.frac_r = np.sqrt(k / (self.count - 1))
        self.angles = {
            a: -np.pi * 0.5 + k * 2 * np.pi * a for a in (self.golden, self.rational)
        }
        self.xy = {
            a: self.frac_r[:, None] * np.column_stack((np.cos(v), np.sin(v)))
            for a, v in self.angles.items()
        }
        # A small, hand-shaped profile, pointed at the tip and cleft along one side.
        hull = np.array(
            [
                [-0.52, 0.01],
                [-0.40, -0.25],
                [-0.14, -0.37],
                [0.20, -0.30],
                [0.58, -0.03],
                [0.24, 0.24],
                [-0.05, 0.33],
                [-0.31, 0.27],
            ]
        )
        ridge = np.array(
            [[-0.48, 0.02], [-0.26, -0.21], [0.00, -0.23], [0.45, -0.08], [0.08, -0.12]]
        )
        crease = np.array([[-0.34, 0.07], [-0.09, 0.00], [0.22, -0.03]])
        self.shapes = {}
        length = rng.uniform(0.062, 0.071, self.count)
        for a in self.angles:
            angle = self.angles[a] + 0.45 + 0.18 * np.sin(k * 1.8)
            axis = np.array([np.cos(angle), np.sin(angle)]).T
            normal = np.array([-np.sin(angle), np.cos(angle)]).T

            def rotate(points, axis=axis, normal=normal):
                return length[:, None, None] * (
                    axis[:, None, :] * points[None, :, 0, None]
                    + normal[:, None, :] * points[None, :, 1, None]
                )

            self.shapes[a] = (rotate(hull), rotate(ridge), rotate(crease))
        hue = rng.normal(0, 1, self.count)
        height_light = -self.xy[self.golden][:, 1]
        self.color = []
        for i in k:
            mix = np.clip(0.52 + hue[i] * 0.16 + height_light[i] * 0.12, 0, 1)
            base = np.array([154, 103, 51]) + mix * np.array([88, 87, 48])
            self.color.append(tuple(np.round(base).astype(int)))
        self.background = self._background(rng)
        self.reference = self.background.copy()
        self._reference(ImageDraw.Draw(self.reference), self.inset, self.inset_radius)

    def _background(self, rng):
        h, w = self.h, self.w
        y, x = np.ogrid[:h, :w]
        dx, dy = (x - self.center[0]) / self.radius, (y - self.center[1]) / self.radius
        r = np.hypot(dx, dy)
        light = np.exp(-(((x / w - 0.35) / 0.65) ** 2) - ((y / h - 0.18) / 0.87) ** 2)
        grain = rng.normal(0, 1.45, (h, w))
        grain += 0.65 * np.sin(y * 0.86 + x * 0.08) + 0.45 * np.cos(x * 0.59 - y * 0.5)
        shade = np.exp(-np.maximum(0, r - 1.09) * 15) * (r > 1.09)
        fiber = 0.8 * np.sin(112 * dx + 5 * np.sin(dy * 3)) + 1.4 * np.sin(
            6 * dx - 7 * dy
        )
        face = r < 1.083
        result = np.empty((h, w, 3), np.uint8)
        for i, (low, high, face_low, face_high) in enumerate(
            zip((17, 8, 20), (28, 11, 17), (33, 17, 28), (31, 16, 18))
        ):
            outside = low + high * light + grain - 8 * shade
            surface = (
                face_low
                + face_high * light
                + fiber
                + grain
                + 5 * (1 - np.minimum(r, 1))
            )
            result[:, :, i] = np.clip(np.where(face, surface, outside), 0, 255)
        image = Image.fromarray(result)
        draw = ImageDraw.Draw(image)
        cx, cy = self.center
        for frac, color, lw in (
            (1.095, (35, 18, 29), 0.008),
            (1.088, (89, 55, 49), 0.003),
            (1.078, (139, 90, 68), 0.0018),
            (1.063, (75, 43, 43), 0.0017),
            (1.021, (92, 57, 51), 0.0015),
        ):
            rad = self.radius * frac
            draw.ellipse(
                (cx - rad, cy - rad, cx + rad, cy + rad),
                outline=color,
                width=max(1, round(h * lw)),
            )
        for i in range(144):
            angle = i * np.pi / 72
            unit = np.array([np.cos(angle), np.sin(angle)])
            outer = self.center + self.radius * 1.061 * unit
            inner = (
                self.center
                + self.radius
                * (1.032 if i % 12 == 0 else 1.047 if i % 3 == 0 else 1.055)
                * unit
            )
            draw.line(
                [tuple(outer), tuple(inner)],
                fill=(119, 76, 60) if i % 12 == 0 else (88, 53, 50),
            )
        return image

    def _reference(self, draw, center, radius):
        x, y = center
        for frac, col in ((1.10, (76, 44, 46)), (1.055, (117, 70, 53))):
            r = radius * frac
            draw.ellipse(
                (x - r, y - r, x + r, y + r),
                outline=col,
                width=max(1, round(self.h * 0.0013)),
            )
        self._kernels(draw, self.rational, center, radius, self.count, miniature=True)

    def _kernels(
        self, draw, turn, center, radius, amount, miniature=False, tint=None, attack=0
    ):
        n = min(self.count, int(np.ceil(amount)))
        if n <= 0:
            return
        xy = center + self.xy[turn][:n] * radius
        growth = np.clip((amount - np.arange(n)) / 0.85, 0, 1)
        scale = growth[:, None, None] * radius
        hull, ridge, crease = [
            np.rint(xy[:, None, :] + s[:n] * scale).astype(int)
            for s in self.shapes[turn]
        ]
        shadow = hull + [max(1, round(radius * 0.003)), max(1, round(radius * 0.005))]
        for i in range(n):
            col = self.color[i]
            if miniature:
                fill = (int(col[0] * 0.72), int(col[1] * 0.65), int(col[2] * 0.70))
                draw.polygon(hull[i].ravel().tolist(), fill=fill)
                continue
            if tint and i in tint:
                col = tint[i]
            elif attack and 0 < amount - i < 5 and amount < self.count:
                lift = (1 - (amount - i) / 5) * attack
                col = tuple(
                    int(v + lift * (peak - v)) for v, peak in zip(col, (255, 238, 187))
                )
            draw.polygon(shadow[i].ravel().tolist(), fill=(21, 12, 21))
            draw.polygon(hull[i].ravel().tolist(), fill=col)
            gleam = (
                min(255, col[0] + 35),
                min(245, col[1] + 38),
                min(207, col[2] + 48),
            )
            draw.polygon(ridge[i].ravel().tolist(), fill=gleam)
            if radius > 100:
                draw.line(
                    crease[i].ravel().tolist(),
                    fill=(int(col[0] * 0.70), int(col[1] * 0.69), int(col[2] * 0.70)),
                    width=max(1, round(radius * 0.0025)),
                )

    def _tracer(self, draw, turn, amount, alpha):
        # Two successive placement directions show the fixed turn during the sparse opening.
        n = int(amount) - 1
        if n < 1 or n >= self.count - 1 or alpha < 0.015:
            return
        progress = amount - int(amount)
        a = self.angles[turn][n]
        b = a + 2 * np.pi * turn * progress
        start = self.center + self.xy[turn][n] * self.radius
        radius = self.radius * (0.19 + 0.12 * self.frac_r[n])
        end = self.center + radius * np.array([np.cos(b), np.sin(b)])
        c = tuple(int(x + alpha * y) for x, y in zip((60, 33, 40), (106, 72, 36)))
        draw.line(
            [tuple(start), tuple(self.center), tuple(end)],
            fill=c,
            width=max(1, round(self.h * 0.0015)),
        )
        axis = np.linspace(a, b, 24)
        arc = self.center + radius * np.column_stack((np.cos(axis), np.sin(axis)))
        draw.line(arc.ravel().tolist(), fill=c, width=max(1, round(self.h * 0.0015)))

    def _spirals(self, draw, t):
        # Trace two index sequences that become near neighbours for the golden angle.
        tint = {}
        for step, start, begin, end, col in (
            (21, 7, 24.0, 27.6, (129, 213, 184)),
            (34, 18, 26.2, 30.0, (250, 147, 122)),
        ):
            f = ramp(begin, end, t)
            if f == 0:
                continue
            ids = np.arange(start, self.count, step)
            p = self.center + self.xy[self.golden][ids] * self.radius
            q = f * (len(ids) - 1)
            k = int(q)
            tint.update((i, col) for i in ids[: k + 1])
            pts = list(p[: k + 1])
            if k < len(ids) - 1:
                pts.append(p[k] + (q - k) * (p[k + 1] - p[k]))
            if len(pts) < 2:
                continue
            draw.line(
                np.asarray(pts).ravel().tolist(),
                fill=col,
                width=max(1, round(self.h * 0.0035)),
            )
            for px, py in pts:
                r = self.h * 0.0024
                draw.ellipse((px - r, py - r, px + r, py + r), fill=col)
        return tint

    def frame(self, t: float, cues: dict) -> np.ndarray:
        image = (self.reference if t >= 10.8 else self.background).copy()
        draw = ImageDraw.Draw(image)
        attack = 0.35 + 0.65 * np.clip(cues.get("kick", 0), 0, 1)
        if t < 8:
            amount = np.interp(
                t, [0, 1, 2.3, 3.4, 5.6, 7.45], [3, 8, 23, 70, 224, self.count]
            )
            self._tracer(draw, self.rational, amount, 1 - ramp(2.65, 5, t))
            self._kernels(
                draw, self.rational, self.center, self.radius, amount, attack=attack
            )
        elif t < 10.8:
            move = ramp(8.1, 10.75, t)
            center = self.center * (1 - move) + self.inset * move
            radius = self.radius * (1 - move) + self.inset_radius * move
            if move > 0.998:
                self._reference(draw, center, radius)
            else:
                rr = radius * 1.055
                draw.ellipse(
                    (center[0] - rr, center[1] - rr, center[0] + rr, center[1] + rr),
                    outline=(109, 65, 53),
                )
                self._kernels(
                    draw,
                    self.rational,
                    center,
                    radius,
                    self.count,
                    miniature=move > 0.94,
                )
        if t >= 10.8:
            amount = np.interp(
                t,
                [10.8, 12, 14, 16, 19.6, 22.7, 24],
                [0, 5, 19, 57, 171, 315, self.count],
            )
            self._tracer(draw, self.golden, amount, 1 - ramp(15.1, 18, t))
            tint = self._spirals(draw, t)
            self._kernels(
                draw,
                self.golden,
                self.center,
                self.radius,
                amount,
                tint=tint,
                attack=attack,
            )
        # Closing crop keeps both comparison plates in frame as the two families appear.
        zoom = 1 + 0.055 * ramp(24, 31.6, t)
        if t < 8:
            zoom += 1.35 * (1 - ramp(0, 5.5, t))
        if zoom > 1.0001:
            cx, cy = self.center
            image = image.resize(
                (self.w, self.h),
                Image.Resampling.BILINEAR,
                (
                    cx * (1 - 1 / zoom),
                    cy * (1 - 1 / zoom),
                    cx + (self.w - cx) / zoom,
                    cy + (self.h - cy) / zoom,
                ),
            )
        return np.asarray(image)
