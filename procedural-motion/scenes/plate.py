"""Sand on the zero contours of paired, degenerate square-plate modes."""

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter


def ramp(a, b, t):
    x = np.clip((t - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def nodes(u, v, m, n, weight):
    """Project grains onto F=0 using the analytic gradient in plate coordinates."""
    u, v = u.copy(), v.copy()
    for _ in range(38):
        mu, mv, nu, nv = [np.pi * k * x for k, x in ((m, u), (m, v), (n, u), (n, v))]
        f = np.sin(mu) * np.sin(nv) + weight * np.sin(nu) * np.sin(mv)
        du = np.pi * (
            m * np.cos(mu) * np.sin(nv) + weight * n * np.cos(nu) * np.sin(mv)
        )
        dv = np.pi * (
            n * np.sin(mu) * np.cos(nv) + weight * m * np.sin(nu) * np.cos(mv)
        )
        step = np.clip(f / (du * du + dv * dv + 1e-12), -0.12, 0.12)
        u = np.clip(u - np.clip(step * du, -0.035, 0.035), 0, 1)
        v = np.clip(v - np.clip(step * dv, -0.035, 0.035), 0, 1)
    return np.array([u, v])


class Scene:
    modes = [(1, 3, 0.83), (2, 5, -0.90), (5, 7, 0.91)]

    def __init__(self, width: int, height: int, seed: int):
        self.w, self.h = width, height
        rng = np.random.default_rng(seed)
        self.origin = np.array([width * 0.635, height * 0.492])
        self.basis = height * np.array([[0.930, -0.185], [0.13, 0.787]])
        self.background = self._make_plate(rng)
        count = int(np.clip(height * 18, 6500, 22000))
        self.loose = rng.uniform(0.012, 0.988, (2, count))
        self.targets = [nodes(*self.loose, *mode) for mode in self.modes]
        self.grit = rng.normal(0, 0.0027, (2, count))
        self.rate = rng.uniform(2.2, 5.8, (2, count))
        self.phase = rng.uniform(0, 2 * np.pi, (2, count))
        self.delay = rng.uniform(0, 0.9, count)
        self.buckets = np.array_split(rng.permutation(count), 12)
        self.halos = [self._halo(p) for p in self.targets]

    def _project(self, u, v):
        x = self.origin[0] + (u - 0.5) * self.basis[0, 0] + (v - 0.5) * self.basis[0, 1]
        y = self.origin[1] + (u - 0.5) * self.basis[1, 0] + (v - 0.5) * self.basis[1, 1]
        return x, y

    def _make_plate(self, rng):
        w, h = self.w, self.h
        y, x = np.ogrid[:h, :w]
        inv = np.linalg.inv(self.basis)
        u = inv[0, 0] * (x - self.origin[0]) + inv[0, 1] * (y - self.origin[1]) + 0.5
        v = inv[1, 0] * (x - self.origin[0]) + inv[1, 1] * (y - self.origin[1]) + 0.5
        edge = np.minimum(np.minimum(u, 1 - u), np.minimum(v, 1 - v))
        lamp = np.exp(-(((x / w - 0.54) / 0.51) ** 2) - ((y / h - 0.10) / 0.90) ** 2)
        grain = rng.normal(0, 1.65, (h, w))
        grain += 0.72 * np.sin(2.7 * y + 0.02 * x)
        body = np.zeros((h, w, 3), np.float32)
        for i, (base, light) in enumerate(zip((4, 8, 15), (9, 20, 25))):
            body[:, :, i] = base + lamp * light + grain * 0.45
        # Cast shadow, laminated lower edge and bevel follow the same four vertices.
        shadow = (edge < 0) * np.exp(-np.abs(edge + 0.009) * 48)
        body *= (1 - 0.55 * shadow)[:, :, None]
        brushed = grain + 0.55 * np.sin(v * 3600 + 1.8 * np.sin(u * 5))
        gleam = np.exp(-(((u + 0.55 * v - 0.50) / 0.40) ** 2))
        lower = (edge < 0) & (edge > -0.010)
        metal = edge >= 0
        for i, (base, beam, bevel) in enumerate(
            zip((10, 29, 39), (15, 29, 40), (44, 90, 104))
        ):
            body[:, :, i] = np.where(
                lower, bevel * (0.4 + 0.3 * (1 - v)) + grain, body[:, :, i]
            )
            surface = base + beam * gleam + brushed + 2 * np.cos(6 * u - 4 * v)
            body[:, :, i] = np.where(metal, surface, body[:, :, i])
        image = Image.fromarray(body.clip(0, 255).astype("uint8"))
        d = ImageDraw.Draw(image)

        def corners(a, b):
            return [self._project(*p) for p in ((a, a), (b, a), (b, b), (a, b), (a, a))]

        for a, col in (
            (0.000, (119, 159, 173)),
            (0.004, (36, 59, 69)),
            (0.011, (34, 68, 79)),
            (0.016, (25, 50, 60)),
        ):
            d.line(corners(a, 1 - a), fill=col, width=max(1, round(h * 0.0012)))
        # Short etched calibrations pick out the plane in grazing light.
        for i in range(1, 80):
            p = i / 80
            length = 0.012 if i % 5 == 0 else 0.005
            for start, finish in (
                ((p, 0.004), (p, 0.004 + length)),
                ((0.996, p), (0.996 - length, p)),
            ):
                d.line(
                    [self._project(*start), self._project(*finish)], fill=(75, 107, 119)
                )
        for u0, v0 in ((0.034, 0.034), (0.966, 0.034), (0.966, 0.966), (0.034, 0.966)):
            px, py = self._project(u0, v0)
            for r, col, dy in (
                (0.011, (7, 23, 28), 0.0018),
                (0.009, (114, 134, 133), 0),
                (0.0065, (51, 68, 71), 0),
            ):
                rad = r * h
                d.ellipse(
                    (
                        px - rad,
                        py - rad * 0.84 + dy * h,
                        px + rad,
                        py + rad * 0.84 + dy * h,
                    ),
                    fill=col,
                )
            d.line(
                (px - 0.0048 * h, py - 0.001 * h, px + 0.0048 * h, py + 0.001 * h),
                fill=(12, 22, 28),
                width=max(1, round(h * 0.002)),
            )
        return image

    def _halo(self, points):
        """A low-resolution dust bed under the individually drawn grains."""
        qx, qy = self._project(*(points + self.grit))
        w, h = max(1, self.w // 3), max(1, self.h // 3)
        xi, yi = (qx / self.w * w).astype(int), (qy / self.h * h).astype(int)
        valid = (xi >= 0) & (xi < w) & (yi >= 0) & (yi < h)
        counts = np.bincount(yi[valid] * w + xi[valid], minlength=w * h).reshape(h, w)
        light = Image.fromarray((np.sqrt(counts) * 36).clip(0, 180).astype("uint8"))
        return light.filter(ImageFilter.GaussianBlur(max(0.7, h * 0.003))).resize(
            (self.w, self.h), Image.Resampling.BILINEAR
        )

    def frame(self, t: float, cues: dict) -> np.ndarray:
        if t < 8:
            a, b, progress = (
                self.loose,
                self.targets[0],
                ramp(0.45 + self.delay, 6.1 + self.delay, t),
            )
            mix, agitation, halo = progress, 1 - np.mean(progress), 0
        elif t < 16:
            a, b, progress = (
                self.targets[0],
                self.targets[1],
                ramp(8.25 + self.delay, 13.7 + self.delay, t),
            )
            mix, agitation, halo = progress, np.sin(np.pi * np.mean(progress)), 1
        else:
            a, b, progress = (
                self.targets[1],
                self.targets[2],
                ramp(17.2 + self.delay, 23.45 + self.delay, t),
            )
            mix, agitation, halo = progress, np.sin(np.pi * np.mean(progress)), 2
        p = a * (1 - mix) + b * mix + self.grit
        if t >= 8:
            # Release and recollect the same grains, with their original loose bed as the midpoint.
            p += (self.loose - (a + b) * 0.5) * (4 * mix * (1 - mix)) * 0.85
        hit = np.clip(cues.get("kick", 0), 0, 1)
        shimmer = 0.00036 + 0.00042 * hit
        p += (0.0040 * agitation + shimmer) * np.sin(self.phase + self.rate * t)
        px, py = self._project(*np.clip(p, 0.001, 0.999))
        xy = np.stack([px, py], axis=1).round().astype(np.int32)
        base = self.background.copy()
        target_level = np.mean(progress)
        glow = self.halos[halo].point(lambda x: int(x * target_level**3))
        if halo > 0 and target_level < 0.998:
            previous = self.halos[halo - 1].point(
                lambda x: int(x * (1 - target_level) ** 3)
            )
            glow = ImageChops.add(previous, glow)
        base.paste((165, 207, 196), (0, 0, self.w, self.h), glow)
        d = ImageDraw.Draw(base)
        palette = [
            (63, 89, 91),
            (74, 102, 103),
            (86, 114, 115),
            (104, 135, 133),
            (124, 148, 139),
            (139, 169, 159),
            (159, 183, 166),
            (181, 195, 173),
            (198, 206, 179),
            (208, 211, 178),
            (226, 225, 199),
            (246, 236, 199),
        ]
        offset = max(1, round(self.h * 0.0012))
        for k, ids in enumerate(self.buckets):
            points = xy[ids]
            if k > 5:
                d.point((points + [offset, offset]).ravel().tolist(), fill=(39, 63, 65))
            d.point(points.ravel().tolist(), fill=palette[k])
            if k >= 6 and self.h > 650:
                d.point((points + [-1, 0]).ravel().tolist(), fill=palette[k - 3])
        # Pull off the scattered surface, then ease toward the finished figure.
        zoom = 1 + 0.27 * (1 - ramp(0, 7, t)) + 0.065 * ramp(24, 31.6, t)
        if zoom > 1.0001:
            cx, cy = self.origin
            base = base.resize(
                (self.w, self.h),
                Image.Resampling.BILINEAR,
                (
                    cx * (1 - 1 / zoom),
                    cy * (1 - 1 / zoom),
                    cx + (self.w - cx) / zoom,
                    cy + (self.h - cy) / zoom,
                ),
            )
        return np.asarray(base)
