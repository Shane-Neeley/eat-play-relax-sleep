"""Two coherent point sources, lit as a slab of dark volcanic glass."""

import math

import numpy as np
from PIL import Image


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def roughness(seed, size=1024):
    """A tile of fine pores and broad mineral veins in material coordinates."""
    rng = np.random.default_rng(seed)
    tile = np.zeros((size, size), np.float32)
    for grid, weight in ((6, 0.24), (20, 0.18), (60, 0.18), (180, 0.13), (size, 0.27)):
        noise = rng.uniform(-1, 1, (grid, grid)).astype(np.float32)
        tile += weight * np.asarray(
            Image.fromarray(noise).resize((size, size), Image.Resampling.BICUBIC)
        )
    return tile


def ramp(stops):
    points, colors = zip(*stops)
    return np.stack(
        [np.interp(np.arange(256), points, channel) for channel in zip(*colors)],
        axis=-1,
    )


class Scene:
    # Center, followed by screen-space basis vectors for the rock's local u,v.
    VIEWS = (
        (0.73, 0.43, 0.58, -0.11, -0.15, 0.46),
        (0.58, 0.45, 0.38, -0.106, -0.126, 0.346),
        (0.59, 0.448, 0.404, -0.040, -0.074, 0.421),
    )
    SOURCES = ((-0.435, -0.07), (0.435, 0.07))
    WAVE_NUMBER = 2 * math.pi / 0.18
    SPEED = 0.234

    def __init__(self, width, height, seed):
        self.width, self.height = width, height
        self.grain = roughness(seed)
        self.act = None
        self.copper = ramp(
            [
                (0, (0, 0, 0)),
                (47, (9, 5, 3)),
                (97, (63, 24, 9)),
                (156, (164, 76, 30)),
                (205, (229, 150, 71)),
                (255, (255, 229, 165)),
            ]
        ).astype(np.int16)
        self.cool = ramp(
            [
                (0, (0, 0, 0)),
                (58, (2, 5, 6)),
                (109, (10, 30, 32)),
                (177, (33, 89, 87)),
                (220, (93, 157, 143)),
                (255, (158, 209, 189)),
            ]
        ).astype(np.int16)

    def setup(self, act):
        self.act = act
        h, w = self.height, self.width
        sy, sx = np.mgrid[:h, :w].astype(np.float32)
        sx = (sx + 0.5) / w
        sy = (sy + 0.5) / h
        cx, cy, ux, uy, vx, vy = self.VIEWS[act]
        det = ux * vy - uy * vx

        def coordinates(x, y):
            return ((x - cx) * vy - (y - cy) * vx) / det, (
                (y - cy) * ux - (x - cx) * uy
            ) / det

        # A cut wafer with fractures around its perimeter and split layers beneath.
        def slab(u, v):
            a = np.arctan2(v, u)
            chipped = (
                0.015 * np.sin(8 * a + 0.3)
                + 0.012 * np.sin(13 * a)
                + 0.007 * np.cos(29 * a)
            )
            chipped += 0.004 * np.sin(55 * a) + 0.0017 * np.sin(107 * a)
            return (
                (np.abs(u) ** 3.6 + np.abs(v / 0.835) ** 3.6) ** (1 / 3.6) - 1 + chipped
            )

        u, v = coordinates(sx, sy)
        edge = slab(u, v)
        thickness = (0.075, 0.060, 0.054)[act]
        bu, bv = coordinates(sx, sy - thickness)
        bottom = slab(bu, bv)
        side = (edge >= 0) & (bottom < 0)
        grain = self.grain[
            ((v + 2) * 440).astype(int) % 1024, ((u + 2) * 440).astype(int) % 1024
        ]
        backdrop = 6 + 11 * np.exp(-((sx - 0.72) ** 2 * 3 + (sy - 0.15) ** 2 * 2.8))
        shadow = smooth((bottom + 0.015) / 0.18)
        backdrop *= 0.32 + 0.68 * shadow
        self.base = np.stack(
            (backdrop * 0.66, backdrop * 0.89, backdrop * 0.9 + 2), axis=-1
        )
        face_depth = np.clip(edge / np.maximum(0.001, edge - bottom), 0, 1)
        bedding = (
            np.cos(face_depth * 66 + 1.9 * np.sin(u * 21) + 1.5 * np.sin(u * 6.8)) * 0.5
            + 0.5
        ) ** 5
        facet = np.clip(0.50 + 0.25 * np.sin(13 * u) + 0.23 * np.cos(27 * u + v), 0, 1)
        side_light = (0.53 + 0.5 * facet) * (1 - 0.55 * face_depth)
        for ch, (ambient, light) in enumerate(((19, 9), (22, 13), (21, 12))):
            self.base[:, :, ch][side] = (
                (ambient + light * bedding + 34 * grain) * side_light
            )[side]
        self.base = np.uint8(np.clip(self.base, 0, 255))
        # Perform animated work only on the visible top face.
        self.mask = np.where(edge < 0)
        u, v, edge, grain = (a[self.mask] for a in (u, v, edge, grain))
        rim = np.exp(-np.abs(edge) * 300) * (0.45 + 0.55 * (v + 1) / 2)
        stone = 11 + 18 * grain + 6.5 * (v + 1) + 5 * u + 3.5 * np.sin(5 * u - 6 * v)
        self.surface = np.stack(
            (stone * 0.78 + 38 * rim, stone * 1.13 + 48 * rim, stone * 1.17 + 46 * rim),
            axis=1,
        )
        self.surface = np.clip(self.surface, 0, 255).astype(np.int16)
        self.light = np.clip(0.89 + 0.39 * grain + 0.09 * u - 0.07 * v, 0.5, 1.15)
        self.fields, self.pins = [], []
        for px, py in self.SOURCES:
            du, dv = u - px, v - py
            radius = np.hypot(du, dv)
            decay = 1 / np.sqrt(1 + 2.55 * radius)
            phase = radius * self.WAVE_NUMBER
            self.fields.append((radius, np.sin(phase) * decay, np.cos(phase) * decay))
            # The brushed brass contact has a raised bezel and a convex cap.
            pr = 0.032
            pin_mask = np.where(radius < pr * 1.9)[0]
            ru, rv, rr = du[pin_mask] / pr, dv[pin_mask] / pr, radius[pin_mask] / pr
            dome = np.sqrt(np.maximum(0, 1 - rr * rr))
            spec = np.maximum(0, -0.48 * ru - 0.46 * rv + 0.72 * dome)
            metal = 23 + 83 * spec + 135 * spec**10
            bezel = np.exp(-(((rr - 1.15) / 0.083) ** 2))
            alpha = np.maximum(smooth((1.08 - rr) * 12), bezel * 0.86)
            pin = np.stack(
                (
                    metal * 1.27 + 145 * bezel,
                    metal * 0.92 + 95 * bezel,
                    metal * 0.47 + 47 * bezel,
                ),
                axis=1,
            )
            self.pins.append((pin_mask, alpha[:, None], pin))
        _, sin1, cos1 = self.fields[0]
        _, sin2, cos2 = self.fields[1]
        # Root sum of squares of the sine and cosine coefficients. For a common
        # temporal frequency this is exactly the summed wave's peak amplitude.
        self.envelope = np.hypot(sin1 - sin2, cos1 - cos2)
        self.trace = np.exp(-((self.envelope / 0.22) ** 2))
        self.node_strength = np.exp(-((self.envelope / 0.105) ** 2))
        self.vignette = np.clip(1.03 - 0.15 * (u * u + v * v), 0.64, 1)

    def frame(self, t, cues):
        act = 0 if t < 8 else (1 if t < 20 else 2)
        if self.act != act:
            self.setup(act)
        angle = self.WAVE_NUMBER * self.SPEED * t
        ct, st = math.cos(angle), math.sin(angle)
        _, s1, c1 = self.fields[0]
        r2, s2, c2 = self.fields[1]
        first = s1 * ct - c1 * st
        phase_slope = c1 * ct + s1 * st
        if act:
            second = 1.0 if t >= 18 else smooth((t - 8 - r2 / self.SPEED) / 0.85)
            # At 24 s the second driver reverses. The change travels at the
            # same speed as the crests, reaching the midpoint about 1.9 s later.
            if act == 2 and t >= 24:
                reversal = 1 - 2 * smooth((t - 24 - r2 / self.SPEED) / 0.35)
                second = second * reversal
            first = first + second * (s2 * ct - c2 * st)
            phase_slope = phase_slope + second * (c2 * ct + s2 * st)
        # Copper denotes positive displacement, sea glass the negative half-cycle.
        # Opposing displacements cancel before the material is lit.
        gain = 1.20 if not act else 0.94
        exposure = self.light * self.vignette
        warm = np.clip((first * gain + 0.10 * phase_slope) * exposure, 0, 1)
        cool = np.clip((-first * gain + 0.12 * phase_slope) * exposure, 0, 1)
        reveal = float(smooth((t - 26.2) / 3.0)) if act == 2 else 0
        settle = float(smooth((t - 28.0) / 3.3)) if act == 2 else 0
        warm *= (0.98 + 0.12 * cues["kick"] + 0.05 * cues["bass"]) * (1 - 0.68 * settle)
        cool *= (1.06 + 0.10 * cues["hook"]) * (1 - 0.58 * settle)
        rgb = self.surface + self.copper[(255 * np.minimum(warm, 1)).astype(np.uint8)]
        rgb += self.cool[(255 * np.minimum(cool, 1)).astype(np.uint8)]
        if reveal:
            # An exposure of the low-amplitude bands gradually stays on the glass.
            ink = (
                (23 * self.trace + 89 * self.node_strength)
                * exposure
                * reveal
                * (1 + 0.09 * cues["snare"])
            ).astype(np.int16)
            rgb[:, 0] += ink
            rgb[:, 1] += ink
            rgb[:, 2] += ink * 4 // 5
        for idx in range(2 if act else 1):
            mask, alpha, pin = self.pins[idx]
            visibility = 1 if idx == 0 else float(smooth((t - 8) / 0.6))
            a = alpha * visibility
            rgb[mask] = rgb[mask] * (1 - a) + pin * a
        frame = self.base.copy()
        frame[self.mask] = np.clip(rgb, 0, 255).astype(np.uint8)
        return frame
