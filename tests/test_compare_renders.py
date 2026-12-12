from importlib.util import find_spec
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from scripts.compare_renders import decode, nearest, sample_times


class RenderComparisonTests(unittest.TestCase):
    def test_hook_check_rejects_invalid_windows_before_loading_models(self):
        script = Path(__file__).resolve().parents[1] / "scripts" / "check_hook_words.py"
        for flag, value in [("--seconds", "31"), ("--seconds", "nan"), ("--start", "-1")]:
            result = subprocess.run(
                [sys.executable, str(script), "--model", ".", flag, value, "missing.wav"],
                text=True, capture_output=True, timeout=10,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("up to 30 seconds", result.stderr)

    def test_samples_stay_inside_clip(self):
        for length in (.25, 19, 20, 31.5, 400):
            frames, starts = sample_times(length)
            self.assertTrue(all(0 <= t < length for t in frames))
            self.assertEqual(starts, [0] if length < 20 else [0, length * .5])
        for invalid in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                sample_times(invalid)

    def test_decode_is_bounded_and_file_only(self):
        with patch("scripts.compare_renders.subprocess.run") as run:
            decode(Path("test.mov"), 3, "-frames:v", "1", "-f", "rawvideo")
        cmd = run.call_args.args[0]
        self.assertEqual(cmd[0], "ffmpeg")
        self.assertIn("-nostdin", cmd)
        self.assertEqual(cmd[cmd.index("-protocol_whitelist") + 1], "file")
        self.assertEqual(cmd[-1], "pipe:1")
        self.assertGreater(run.call_args.kwargs["timeout"], 0)

    @unittest.skipUnless(find_spec("numpy"), "optional NumPy")
    def test_nearest_excludes_self_and_checks_input(self):
        rows = nearest([[1, 0], [0, 1], [2, 0]])
        self.assertEqual(rows[0], {"index": 2, "cosine": 1.0})
        self.assertEqual(rows[2], {"index": 0, "cosine": 1.0})
        self.assertNotEqual(rows[1]["index"], 1)
        for bad in ([[0, 0], [1, 2]], [[1], [float("nan")]], [[1]]):
            with self.assertRaises(ValueError):
                nearest(bad)
