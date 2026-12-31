import argparse
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest
import wave

from eprs.cli import parser
from eprs.learning import clock, run, subtitles
from eprs.manifest import command_path, should_record_command

ROOT = Path(__file__).resolve().parents[1] / "examples" / "learning"


class LearningTests(unittest.TestCase):
    def setUp(self):
        self.path = ROOT / "chestnut" / "plan.json"
        self.plan = json.loads(self.path.read_text())

    def test_quick_captions_use_local_frames_and_keep_original_cues(self):
        beat = self.plan["beats"][1]
        words = beat["caption"].split()
        beat["phrases"] = [words[0], words[1], " ".join(words[2:])]
        beat["starts"] = [0, 0.5] + [i / 30 for i in range(29, 29 + len(words) - 2)]
        report = clock(self.plan)
        flags = [v for v in report["quick_captions"] if v["scene"] == beat["scene"]]
        self.assertEqual(flags, [{"scene": beat["scene"], "text": words[1], "frames": 14}])
        self.assertEqual(report["cues"][-1]["end"], report["frames"])

    def test_plans_cover_all_frames_and_all_words(self):
        for topic in ("turbo", "chestnut", "metal"):
            plan = json.loads((ROOT / topic / "plan.json").read_text())
            report = clock(plan)
            self.assertEqual(report["estimated_timing"], [])
            cues = report["cues"]
            self.assertEqual(cues[-1]["end"], report["frames"])
            self.assertTrue(all(a["end"] < b["end"] for a, b in zip(cues, cues[1:])))
            self.assertEqual(
                " ".join(c["text"] for c in cues),
                " ".join(b["caption"] for b in plan["beats"]),
            )
            self.assertIn("00:00:00,000 --> ", subtitles(cues))

    def test_validation_precedes_scene_loading(self):
        for key, value in (
            ("role", "fix"),
            ("role", "hook attempt"),
            ("phrases", ["a different claim"]),
            ("source", "invented"),
            ("starts", []),
            ("starts", [False] * 10),
        ):
            plan = deepcopy(self.plan)
            plan["beats"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                clock(plan)
        self.plan["sources"][0].pop("supports")
        with self.assertRaises(ValueError):
            clock(self.plan)

    def test_open_shape_still_needs_a_surprise(self):
        beats = self.plan["beats"][:3]
        self.plan.update(shape="open", beats=beats)
        for middle, valid in (("turn", True), ("failure", True), ("look", False)):
            for beat, role in zip(beats, ("hook", middle, "landing"), strict=True):
                beat["role"] = role
            with self.subTest(middle=middle):
                if valid:
                    self.assertEqual(len(clock(self.plan)["beat_frames"]), 3)
                else:
                    with self.assertRaisesRegex(ValueError, "failure or turn"):
                        clock(self.plan)
        self.plan["shape"] = "spiral"
        with self.assertRaisesRegex(ValueError, "shape must be"):
            clock(self.plan)

    def test_fit_and_mix_are_reachable_from_the_cli(self):
        fit = parser().parse_args(["learning", "fit", "p.json", "--takes", "t", "--out", "o"])
        mix = parser().parse_args(["learning", "mix", "--voice", "v", "--bed", "b", "--out", "o"])
        render = parser().parse_args(
            ["learning", "render", "p.json", "--scenes", "s.mjs", "--assets", "img", "--crf", "19", "--out", "o"]
        )
        peek = parser().parse_args(
            ["learning", "peek", "p.json", "--scenes", "s.mjs", "--assets", "img", "--out", "o.png"]
        )
        self.assertEqual(
            [command_path(a) for a in (fit, mix, render, peek)],
            ["learning fit", "learning mix", "learning render", "learning peek"],
        )
        self.assertEqual(render.assets, Path("img"))
        self.assertEqual(render.crf, 19)
        self.assertEqual(peek.assets, Path("img"))

    def test_assets_and_crf_validation(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            not_a_dir = root / "photo.jpg"
            not_a_dir.write_bytes(b"jpg")
            scene = root / "art.mjs"
            scene.write_text("export function create() { return () => []; }")
            bad_assets = argparse.Namespace(
                learning_command="render",
                plan=self.path,
                scenes=scene,
                assets=not_a_dir,
                mix=None,
                out=root / "cut-a",
            )
            with self.assertRaisesRegex(ValueError, "directory"):
                run(bad_assets)
            bad_crf = argparse.Namespace(
                learning_command="render",
                plan=self.path,
                scenes=scene,
                assets=None,
                crf=40,
                mix=None,
                out=root / "cut-b",
            )
            with self.assertRaisesRegex(ValueError, "10 and 28"):
                run(bad_crf)

    def test_check_offline_estimates_and_bad_alignment(self):
        result = parser().parse_args(["learning", "check", str(self.path)])
        self.assertFalse(should_record_command(command_path(result)))
        self.assertGreater(run(result)["frames"], 0)
        first = self.plan["beats"][0]
        starts = first.pop("starts")
        self.assertEqual(clock(self.plan)["estimated_timing"], [first["scene"]])
        first["starts"] = [0, 0, *starts[2:]]
        with self.assertRaises(ValueError):
            clock(self.plan)
        first["starts"] = [*starts[:-1], first["seconds"]]
        with self.assertRaises(ValueError):
            clock(self.plan)

    @unittest.skipUnless(
        shutil.which("ffmpeg")
        and shutil.which("ffprobe")
        and importlib.util.find_spec("PIL"),
        "requires Pillow and FFmpeg",
    )
    def test_render_review_bundle_without_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for beat in self.plan["beats"]:
                beat.pop("starts")
                beat.pop("phrases", None)
                beat.update(caption="Watch", seconds=0.1)
            plan = root / "test.json"
            plan.write_text(json.dumps(self.plan))
            scene = root / "art.py"
            scene.write_text(
                "from PIL import Image\ndef frames(plan):\n for _ in range(18): yield Image.new('RGB',(1080,1920),'orange')\n"
            )
            mix = root / "mix.wav"
            with wave.open(str(mix), "wb") as f:
                f.setparams((1, 2, 48000, 0, "NONE", ""))
                f.writeframes(bytes(16000))
            args = argparse.Namespace(
                learning_command="render",
                plan=plan,
                scenes=scene,
                mix=mix,
                out=root / "cut",
            )
            result = run(args)
            self.assertFalse(result["silent_draft"])
            self.assertFalse(result["publication_authorized"])
            self.assertEqual(result["video_packets_preserved"], 18)
            for name in (
                "plan.json",
                "captions.srt",
                "sources.txt",
                "film.mp4",
                "still.png",
            ):
                self.assertGreater((args.out / name).stat().st_size, 0)
            with self.assertRaises(FileExistsError):
                run(args)
