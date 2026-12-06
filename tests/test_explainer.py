import contextlib
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest
import wave

from eprs.cli import main, parser
from eprs.explainer import check_plan, _probe
from eprs.manifest import command_path, should_record_command


class ExplainerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.plan = self.root / "scene plan.json"
        self.plan.write_text(
            json.dumps(
                {
                    "title": "Look under the surface",
                    "sources": [{"id": "pond", "url": "https://example.org/pond"}],
                    "beats": [
                        {
                            "scene": "float",
                            "caption": "Above",
                            "source": "pond",
                            "seconds": 0.12,
                        },
                        {
                            "scene": "dive",
                            "caption": "Below",
                            "source": "pond",
                            "seconds": 0.12,
                        },
                    ],
                }
            )
        )
        self.output = self.root / "film.mp4"
        self.renderer = self.root / "draw.py"

    def cli(self, *args, expected=0):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main(["explainer", *map(str, args)])
        self.assertEqual(code, expected, stderr.getvalue())
        return stderr.getvalue() if code else json.loads(stdout.getvalue())

    def test_check_rounds_each_beat_and_is_read_only(self):
        info = self.cli("check", self.plan)
        self.assertEqual(info["beat_frames"], [4, 4])
        self.assertEqual(info["frames"], 8)
        self.assertEqual(info["seconds"], 8 / 30)
        args = parser().parse_args(["explainer", "check", str(self.plan)])
        self.assertFalse(should_record_command(command_path(args)))
        self.assertEqual(list(self.root.iterdir()), [self.plan])

    def test_html_storyboard_rounds_to_frame_boundaries_and_preserves_sources(self):
        out = self.root / "fresh" / "index.html"
        info = self.cli("export-html", self.plan, "--output", out)
        self.assertEqual(info["frames"], 8)
        self.assertTrue(info["exported_only"])
        body = out.read_text()
        self.assertIn('data-composition-id="eprs-explainer" data-no-timeline', body)
        self.assertIn('data-start="0.133333333" data-duration="0.133333333"', body)
        self.assertIn('data-first-frame="4" data-frame-count="4"', body)
        self.assertEqual(body.count('data-source-url="https://example.org/pond"'), 2)
        self.assertIn("Above", body)
        self.assertIn("Below", body)

    def test_html_export_escapes_plan_text_and_never_overwrites(self):
        data = json.loads(self.plan.read_text())
        data["beats"][0]["caption"] = "<script>alert(1)</script>"
        data["sources"][0]["url"] = 'https://example.org/?q="&x=1'
        self.plan.write_text(json.dumps(data))
        out = self.root / "index.html"
        self.cli("export-html", self.plan, "--output", out)
        body = out.read_text()
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", body)
        self.assertNotIn("<script>alert(1)</script>", body)
        self.assertIn("q=&quot;&amp;x=1", body)
        self.cli("export-html", self.plan, "--output", out, expected=2)
        self.assertEqual(out.read_text(), body)

    def test_rejects_incomplete_or_inconsistent_evidence(self):
        data = json.loads(self.plan.read_text())
        beat = data["beats"][0]
        for overrides in [
            {"title": " "},
            {"fps": 60},
            {"width": 1920},
            {"height": 1080},
            {"beats": []},
            {"sources": []},
            {"sources": data["sources"] * 2},
            {"sources": [{"id": "pond", "url": "file:///tmp/local"}]},
            {"beats": [{**beat, "source": "missing"}]},
            {"beats": [{**beat, "caption": ""}]},
            {"beats": [{**beat, "scene": 1}]},
            *(
                {"beats": [{**beat, "seconds": n}]}
                for n in (True, 0.001, 0, -1, "2", float("inf"), float("nan"))
            ),
        ]:
            with self.subTest(overrides=overrides):
                self.plan.write_text(json.dumps({**data, **overrides}))
                with self.assertRaises(ValueError):
                    check_plan(self.plan)

    def render(self, *args, expected=0):
        return self.cli(
            "render",
            self.plan,
            "--renderer",
            self.renderer,
            "--output",
            self.output,
            *args,
            expected=expected,
        )

    def draw(self, frames, code=0):
        self.renderer.write_text(
            "import json, sys\n"
            "from pathlib import Path\n"
            "plan = Path(sys.argv[1])\n"
            "assert plan.is_absolute() and json.loads(plan.read_text())['title']\n"
            "frame = bytes(1080*1920*3)\n"
            f"for _ in range({frames}): sys.stdout.buffer.write(frame)\n"
            f"sys.exit({code})\n"
        )

    def test_refuses_to_overwrite_before_running_any_renderer(self):
        self.output.write_bytes(b"earlier cut")
        self.assertIn("overwrite", self.render(expected=2))
        self.assertEqual(self.output.read_bytes(), b"earlier cut")

    @unittest.skipUnless(
        shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg"
    )
    def test_silent_and_spoken_renders(self):
        self.draw(8)
        self.assertFalse(self.render()["voice"])
        streams = _probe(self.output, count=True)
        self.assertEqual([s["codec_type"] for s in streams], ["video"])
        self.assertEqual(streams[0]["nb_read_frames"], "8")
        self.output = self.root / "narrated" / "cut.mp4"
        voice = self.root / "voice.wav"
        with wave.open(str(voice), "wb") as wav:
            wav.setparams((1, 2, 24000, 0, "NONE", ""))
            wav.writeframes(bytes(2 * 1200))
        self.assertTrue(self.render("--voice", voice)["voice"])
        video, audio = _probe(self.output, count=True)
        self.assertEqual(video["nb_read_frames"], "8")
        self.assertEqual(audio["codec_name"], "aac")
        self.assertAlmostEqual(float(audio["duration"]), 8 / 30, delta=0.002)

    @unittest.skipUnless(
        shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg"
    )
    def test_external_picture_preserves_packets_and_excludes_guide_audio(self):
        self.draw(8)
        voice = self.root / "approved.wav"
        with wave.open(str(voice), "wb") as wav:
            wav.setparams((1, 2, 24000, 0, "NONE", ""))
            wav.writeframes(bytes(2 * 1200))
        self.render("--voice", voice)
        clean = self.root / "clean.mp4"
        assembled = self.cli("assemble-picture", self.plan, "--picture", self.output,
                             "--output", clean)
        self.assertEqual(assembled["video_packets_preserved"], 8)
        self.assertFalse(assembled["publication_authorized"])
        self.assertEqual([row["codec_type"] for row in _probe(clean)], ["video"])
        voiced = self.root / "voiced.mp4"
        assembled = self.cli("assemble-picture", self.plan, "--picture", clean,
                             "--voice", voice, "--output", voiced)
        self.assertEqual(assembled["video_packets_preserved"], 8)
        self.assertEqual([row["codec_type"] for row in _probe(voiced)], ["video", "audio"])
        self.assertIn("overwrite", self.cli("assemble-picture", self.plan, "--picture",
                                           clean, "--output", voiced, expected=2))

    @unittest.skipUnless(
        shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg"
    )
    def test_external_picture_can_reject_a_black_render(self):
        data = json.loads(self.plan.read_text())
        data["beats"][0]["seconds"] = 0.5
        self.plan.write_text(json.dumps(data))
        self.draw(19)
        self.render()
        invalid = self.root / "not-written.mp4"
        self.assertIn("near-black segment", self.cli(
            "assemble-picture", self.plan, "--picture", self.output, "--output", invalid,
            "--reject-black-segments", expected=2,
        ))
        self.assertFalse(invalid.exists())

    @unittest.skipUnless(
        shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg"
    )
    def test_external_picture_rejects_frame_mismatch(self):
        self.draw(8)
        self.render()
        data = json.loads(self.plan.read_text())
        data["beats"][0]["seconds"] = 0.25
        self.plan.write_text(json.dumps(data))
        invalid = self.root / "not-written.mp4"
        self.assertIn("expected 12 frames", self.cli(
            "assemble-picture", self.plan, "--picture", self.output, "--output", invalid,
            expected=2,
        ))
        self.assertFalse(invalid.exists())

    @unittest.skipUnless(
        shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg"
    )
    def test_rejects_wrong_frame_counts_and_renderer_errors(self):
        for frames, code, error in [
            (7, 0, "decoded 7"),
            (9, 0, "decoded 9"),
            (8, 3, "renderer exited"),
        ]:
            with self.subTest(frames=frames, code=code):
                self.draw(frames, code)
                self.assertIn(error, self.render(expected=2))
                self.assertFalse(self.output.exists())

    @unittest.skipUnless(
        shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg"
    )
    def test_rejects_truncated_narration_before_render(self):
        self.draw(8)
        voice = self.root / "long.wav"
        with wave.open(str(voice), "wb") as wav:
            wav.setparams((1, 2, 24000, 0, "NONE", ""))
            wav.writeframes(bytes(2 * 24000))
        self.assertIn("fit", self.render("--voice", voice, expected=2))
        self.assertFalse(self.output.exists())
