from contextlib import redirect_stderr, redirect_stdout
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from eprs.singing_score import validate_score
from eprs.voice_reference import main, pitch_summary, score_notes


class ReferenceTests(unittest.TestCase):
    def test_unvoiced_gaps_break_runs_and_missing_notes_stay_missing(self):
        report = pitch_summary([220, 220, 0, 220, 220, 220, 440], [69, 57, 57, 45])
        self.assertEqual(report["pitch_hz"]["p50"], 220)
        self.assertEqual(report["voiced_ratio"], round(6 / 7, 4))
        missing, found, high = report["within_one_semitone"]
        self.assertIsNone(missing["run_start_ms"])
        self.assertEqual(found, {
            "midi": 57, "total_ms": 50, "longest_run_ms": 30, "run_start_ms": 30,
        })
        self.assertEqual(high["run_start_ms"], 60)

    def test_no_default_register_for_unpitched_audio(self):
        for pitches in ([], [0, 0, 0], [120, float("nan"), float("inf")]):
            with self.assertRaisesRegex(ValueError, "voiced frames"):
                pitch_summary(pitches, [])

    def test_targets_from_validated_score_exclude_rests_and_duplicates(self):
        score = [{
            "time": [0, 1300], "duration": "0.5 0.5 0.3",
            "text": "oh oh <SP>", "phoneme": "en_OW1 en_OW1 <SP>",
            "note_pitch": "55 55 0", "note_type": "2 2 1",
        }]
        self.assertEqual(score_notes(score), [55])
        score[0]["note_pitch"] = "55 55 60"
        with self.assertRaises(ValueError):
            score_notes(score)

    def test_target_validation(self):
        for bad in (-1, 128, True, 45.5):
            with self.assertRaisesRegex(ValueError, "MIDI"):
                pitch_summary([220, 220], [bad])

    def test_cli_needs_consent_before_reading(self):
        errors = io.StringIO()
        with self.assertRaises(SystemExit), redirect_stderr(errors):
            main(["unread.wav"])
        self.assertIn("--consent", errors.getvalue())

    @unittest.skipUnless(
        all(importlib.util.find_spec(m) for m in ("numpy", "pyworld", "soundfile")),
        "Optional voice-processing environment",
    )
    def test_real_stereo_decode_and_silence(self):
        import numpy as np
        import soundfile as sf

        with TemporaryDirectory() as folder:
            source = Path(folder) / "private-voice.wav"
            rate = 24000
            tone = 0.5 * np.sin(2 * np.pi * np.arange(rate) * 220 / rate)
            sf.write(source, np.column_stack((tone * 0.5, -tone)), rate)
            original = hashlib.sha256(source.read_bytes()).hexdigest()
            output = io.StringIO()
            with redirect_stdout(output):
                main([str(source), "--consent", "--target-midi", "57"])
            self.assertNotIn(str(source), output.getvalue())
            report = json.loads(output.getvalue())
            self.assertEqual(report["analysis_channel"], 1)
            self.assertEqual(report["sha256"], original)
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), original)
            self.assertAlmostEqual(report["pitch_hz"]["p50"], 220, delta=2)
            self.assertGreater(report["within_one_semitone"][0]["longest_run_ms"], 900)
            silent = source.with_name("silence.wav")
            sf.write(silent, np.zeros(rate), rate)
            with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
                main([str(silent), "--consent"])


    @unittest.skipUnless(
        all(importlib.util.find_spec(m) for m in ("numpy", "scipy", "pyworld", "soundfile")),
        "Optional SoulX prompt environment",
    )
    def test_prepare_prompt_rejects_invalid_timing_and_fabricated_pitch(self):
        import numpy as np
        import soundfile as sf

        with TemporaryDirectory() as folder:
            root = Path(folder)
            source, words, phones = root / "input.wav", root / "words.json", root / "phones.json"
            out = root / "prompt"
            script = Path(__file__).resolve().parents[1] / "scripts" / "prepare_soulx_prompt.py"
            phones.write_text(json.dumps({"oh": "en_OW1"}))

            def prepare(spec, tail="0.30"):
                words.write_text(json.dumps(spec))
                return subprocess.run([
                    sys.executable, str(script), "--source", str(source), "--words-json", str(words),
                    "--custom-phonemes", str(phones), "--consent", "--out-dir", str(out),
                    "--tail-rest", tail,
                ], capture_output=True, text=True)

            rate = 24000
            t = np.arange(rate * 4) / rate
            sf.write(source, 0.1 * np.sin(2 * np.pi * 2100 * t), rate)
            first = {"word": "oh", "start": 0.1, "end": 2}
            second = {"word": "oh", "start": 3, "end": 3.9}
            for result, reason in (
                (prepare([first], "0.25"), "--tail-rest"),
                (prepare([first, first]), "non-overlapping"),
                (prepare([first]), "voiced pitch"),
            ):
                self.assertEqual(result.returncode, 2)
                self.assertIn(reason, result.stderr)
                self.assertFalse(out.exists())

            clean = root / "clean.wav"
            signal = 0.1 * np.sin(2 * np.pi * 220 * t) * (t < 2.5)
            sf.write(clean, np.column_stack((np.zeros_like(signal), signal)), rate)
            source = clean
            result = prepare([first, second])
            self.assertEqual(result.returncode, 0, result.stderr)
            manifest = json.loads(result.stdout)
            self.assertEqual(manifest["analysis_channel"], 1)
            self.assertEqual(manifest["measured_word_count"], 1)
            self.assertEqual(manifest["estimated_word_count"], 1)
            self.assertAlmostEqual(manifest["measured_median_midi"], 57, delta=0.1)
            self.assertTrue(any("phrase median" in w for w in manifest["warnings"]))
            score = json.loads((out / "prompt.json").read_text())
            validate_score(score)
            duration = sum(map(float, score[0]["duration"].split()))
            self.assertAlmostEqual(duration, sf.info(out / "prompt.wav").duration, places=3)


if __name__ == "__main__":
    unittest.main()
