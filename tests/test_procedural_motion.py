"""Check the scientific comparisons and frame-addressable CPU scene contract."""

import importlib.util
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "procedural-motion"
AVAILABLE = all(importlib.util.find_spec(name) for name in ("numpy", "PIL"))


def scene_module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scenes" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@unittest.skipUnless(AVAILABLE, "requires optional NumPy and Pillow")
class ScienceMotionTests(unittest.TestCase):
    def test_reversing_one_source_quiets_the_bisector(self):
        import numpy as np

        scene = scene_module("waves").Scene(320, 180, 17)
        scene.setup(2)
        (ra, sa, ca), (rb, sb, cb) = scene.fields
        center = np.abs(ra - rb) < 0.0015
        self.assertGreater(np.count_nonzero(center), 10)
        np.testing.assert_array_less(1.0, np.hypot(sa + sb, ca + cb)[center])
        np.testing.assert_array_less(scene.envelope[center], 0.04)

    def test_plate_grains_converge_on_the_authored_zero_contours(self):
        import numpy as np

        plate = scene_module("plate").Scene(320, 180, 17)
        for (m, n, weight), (u, v) in zip(plate.modes, plate.targets):
            f = np.sin(np.pi * m * u) * np.sin(np.pi * n * v) + weight * np.sin(
                np.pi * n * u
            ) * np.sin(np.pi * m * v)
            self.assertLess(np.quantile(np.abs(f), 0.99), 1e-8)

    def test_turn_changes_seed_distribution_while_keeping_radii_and_count(self):
        import numpy as np

        seeds = scene_module("seeds").Scene(320, 180, 17)
        rational, golden = seeds.xy[seeds.rational], seeds.xy[seeds.golden]
        self.assertEqual(rational.shape, (377, 2))
        np.testing.assert_allclose(
            np.linalg.norm(golden, axis=1), np.linalg.norm(rational, axis=1)
        )
        np.testing.assert_allclose(
            np.diff(seeds.angles[seeds.rational], n=1), 2 * np.pi * 3 / 8
        )
        for points, expected in ((rational, 8), (golden, 376)):
            unit = points[1:] / np.linalg.norm(points[1:], axis=1)[:, None]
            self.assertEqual(len(np.unique(unit.round(5), axis=0)), expected)

    def test_seeking_reproduces_frames_and_cues_reach_the_picture(self):
        import numpy as np

        quiet = dict.fromkeys(("kick", "snare", "hook", "bass"), 0.0)
        accent = dict.fromkeys(quiet, 1.0)
        for name in ("waves", "plate", "seeds"):
            with self.subTest(scene=name):
                scene = scene_module(name).Scene(320, 180, 17)
                a = scene.frame(3.5, quiet)
                scene.frame(31.0, accent)
                b = scene.frame(3.5, quiet)
                self.assertEqual(a.shape, (180, 320, 3))
                self.assertEqual(a.dtype, np.uint8)
                np.testing.assert_array_equal(a, b)
                self.assertFalse(np.array_equal(b, scene.frame(3.5, accent)))
