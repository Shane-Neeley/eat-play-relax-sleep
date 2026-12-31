from array import array
from importlib.util import find_spec
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import wave

from eprs.delivery import _has_drawtext, _pillow_card, approve_youtube_video, render_youtube
from eprs.master import approve_master, render_master
from eprs.mix import render_mix, review_mix
from eprs.selection import select_audio
from eprs.system import new_song, sha256, song_status


def title_cards_available() -> bool:
    ffmpeg = shutil.which("ffmpeg")
    return bool(ffmpeg and shutil.which("ffprobe") and (_has_drawtext(ffmpeg) or find_spec("PIL")))


def tone_wav(path: Path, seconds: float = 0.2) -> None:
    rate = 48_000
    samples = array(
        "h",
        (
            round(math.sin(2 * math.pi * 220 * frame / rate) * 0.2 * 32767)
            for frame in range(round(seconds * rate))
        ),
    )
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(samples.tobytes())


def lossless_master(root: Path, song: Path) -> Path:
    source = root / "family-take.wav"
    tone_wav(source)
    selected, _ = select_audio(source, song, "Family phrase", 0, 0.18)
    mix_spec = root / "mix.json"
    mix_spec.write_text(json.dumps({
        "schema": "eprs.mix/v1",
        "title": "Family phrase mix",
        "intent": "Keep the short source intact for delivery testing.",
        "tracks": [{
            "id": "family",
            "path": str(selected.relative_to(song)),
            "duration_seconds": 0.18,
        }],
    }))
    mix, _ = render_mix(mix_spec, song)
    review_mix(
        song,
        mix,
        "Listened end to end: the fixture balance, headroom, and edges are ready for mastering.",
        "keep",
    )
    master_spec = root / "master.json"
    master_spec.write_text(json.dumps({
        "schema": "eprs.master/v1",
        "title": "Family delivery master",
        "intent": "Preserve the approved balance and dynamics.",
        "destination": "YouTube source",
        "source": str(mix.relative_to(song)),
        "gain_db": 0,
        "true_peak_ceiling_dbfs": -1,
    }))
    master, _ = render_master(master_spec, song)
    return master


class TitleCardDependencyTests(unittest.TestCase):
    def test_missing_pillow_explains_how_to_enable_the_fallback(self):
        with patch.dict("sys.modules", {"PIL": None}):
            with self.assertRaisesRegex(RuntimeError, "--extra titles"):
                _pillow_card("Test", 640, 360, "000000", "ffffff", 36, None)


@unittest.skipUnless(title_cards_available(), "FFmpeg, FFprobe and either drawtext or Pillow required")
class YouTubeDeliveryTests(unittest.TestCase):
    def test_youtube_requires_approval_then_renders_and_records_review(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            song = new_song(root, "Safe Video")
            master = lossless_master(root, song)
            master_digest = sha256(master)
            spec = root / "youtube.json"
            spec.write_text(json.dumps({
                "schema": "eprs.youtube/v1",
                "title": "Family: 'Yes' [Live]",
                "intent": "A restrained title card that keeps attention on the performance.",
                "master": str(master.relative_to(song)),
                "visual": {
                    "kind": "title-card",
                    "background_color": "#15151a",
                    "text_color": "#ffffff",
                    "font_size": 48,
                },
                "output": {"width": 640, "height": 360, "fps": 24},
            }))

            with self.assertRaisesRegex(ValueError, "full-listen approval"):
                render_youtube(spec, song)

            approve_master(song, master, "Test listener reviewed the complete generated fixture.")
            video, sidecar = render_youtube(spec, song)

            self.assertTrue(video.is_file())
            self.assertEqual(sha256(master), master_digest)
            metadata = json.loads(sidecar.read_text())
            self.assertEqual(metadata["schema"], "eprs.youtube-render/v1")
            self.assertTrue(all(metadata["verification"].values()))
            self.assertEqual(metadata["output"]["probe"]["streams"][0]["codec_name"], "h264")
            self.assertEqual(metadata["approval"]["visual_and_sync_review"], "not recorded by renderer")
            self.assertFalse(metadata["publication"]["uploaded"])
            self.assertFalse(metadata["publication"]["published"])

            repeated_video, repeated_sidecar = render_youtube(spec, song)
            self.assertEqual(repeated_video, video)
            self.assertEqual(repeated_sidecar, sidecar)

            video_digest = sha256(video)
            approved_sidecar = approve_youtube_video(
                song,
                video,
                "Reviewed the full title card, first and last frames, and audio sync.",
            )
            self.assertEqual(approved_sidecar.resolve(), sidecar.resolve())
            self.assertEqual(sha256(video), video_digest)
            approved = json.loads(sidecar.read_text())
            self.assertEqual(approved["approval"]["visual_and_sync_review"], "approved")
            self.assertFalse(approved["publication"]["published"])

            status = song_status(song, verify=True)
            self.assertEqual(status["inventory"]["videos"], 1)
            self.assertEqual(status["inventory"]["youtube_videos"], 1)
            self.assertEqual(status["inventory"]["videos_pending_review"], 0)
            self.assertEqual(status["inventory"]["videos_approved"], 1)
            self.assertEqual(status["attention"], [])

    @unittest.skipUnless(find_spec("PIL"), "Pillow required for the title fallback")
    @patch("eprs.delivery._has_drawtext", return_value=False)
    def test_fallback_encodes_readable_centered_text_with_margins(self, _drawtext):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            song = new_song(root, "Portable Title")
            master = lossless_master(root, song)
            approve_master(song, master, "Delivery test fixture.")
            spec = root / "youtube.json"
            title = "100% of the frogs showed up for the bass audition"
            spec.write_text(json.dumps({
                "schema": "eprs.youtube/v1", "title": title, "intent": "Exercise fallback layout.",
                "master": str(master.relative_to(song)),
                "visual": {"background_color": "000000", "font_size": 52},
                "output": {"width": 640, "height": 360, "fps": 24},
            }))
            video, sidecar = render_youtube(spec, song)
            recipe = json.loads(sidecar.read_text())["recipe"]
            raster = recipe["visual"]["raster"]
            self.assertEqual(raster["renderer"], "Pillow")
            self.assertGreater(len(raster["lines"]), 1)
            self.assertEqual(" ".join(raster["lines"]), title)
            self.assertEqual(render_youtube(spec, song), (video, sidecar))
            frame = subprocess.check_output([
                "ffmpeg", "-nostdin", "-v", "error", "-i", str(video), "-frames:v", "1",
                "-f", "rawvideo", "-pix_fmt", "gray", "pipe:1",
            ])
            lit = [divmod(i, 640) for i, value in enumerate(frame) if value > 180]
            self.assertGreater(len(lit), 1000)
            self.assertTrue(all(30 < x < 610 and 30 < y < 330 for y, x in lit))
            self.assertFalse(list(video.parent.glob(".*.title.*")))

    def test_youtube_rejects_master_outside_song(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            song = new_song(root, "Path Guard")
            outside = root / "outside.wav"
            tone_wav(outside)
            spec = root / "youtube.json"
            spec.write_text(json.dumps({
                "schema": "eprs.youtube/v1",
                "title": "Unsafe source",
                "intent": "Exercise the delivery boundary.",
                "master": str(outside),
            }))
            with self.assertRaisesRegex(ValueError, "inside the song masters"):
                render_youtube(spec, song)

    def test_aac_encoder_prefers_aac_at_and_falls_back_cleanly(self):
        from eprs.system import aac_encoder

        aac_encoder.cache_clear()
        try:
            with patch(
                "eprs.system.subprocess.run",
                return_value=subprocess.CompletedProcess(
                    ["ffmpeg"], 0, stdout=" A....D aac  AAC\n A..... aac_at  AudioToolbox\n", stderr=""
                ),
            ):
                self.assertEqual(aac_encoder("ffmpeg-macos"), "aac_at")
            with patch(
                "eprs.system.subprocess.run",
                return_value=subprocess.CompletedProcess(
                    ["ffmpeg"], 0, stdout=" A....D aac  AAC\n", stderr=""
                ),
            ):
                self.assertEqual(aac_encoder("ffmpeg-linux"), "aac")
            with patch("eprs.system.subprocess.run", side_effect=OSError("missing")):
                self.assertEqual(aac_encoder("ffmpeg-missing"), "aac")
        finally:
            aac_encoder.cache_clear()


if __name__ == "__main__":
    unittest.main()
