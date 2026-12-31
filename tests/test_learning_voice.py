import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import wave

import numpy as np

from eprs.learning_voice import RATE, SAMPLES, after_pauses, fit, match_starts, mix
from eprs.system import probe


def tone(path, seconds, volume=0.2):
    subprocess.run(
        ["ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i",
         f"sine=frequency=330:duration={seconds}:sample_rate={RATE}",
         "-af", f"volume={volume}", str(path)],
        check=True,
    )


class MatchStartsTests(unittest.TestCase):
    def test_words_move_off_the_pause_before_them(self):
        audio = np.zeros(3 * RATE, dtype="<i2")
        audio[int(0.2 * RATE) : RATE] = 9000
        audio[int(1.6 * RATE) : 2 * RATE] = 9000
        heard = [("Try", 0.0, 0.5), ("this.", 0.5, 1.0), ("Great", 1.0, 1.9)]
        self.assertEqual(
            after_pauses(heard, audio.tobytes()), [("Try", 0.2), ("this.", 0.5), ("Great", 1.6)]
        )

    def test_a_short_word_before_a_pause_stays_put(self):
        audio = np.zeros(2 * RATE, dtype="<i2")
        audio[: int(1.1 * RATE)] = 9000
        audio[int(1.5 * RATE) :] = 9000
        self.assertEqual(
            after_pauses([("it.", 1.0, 1.2), ("Missed", 1.2, 1.9)], audio.tobytes()),
            [("it.", 1.0), ("Missed", 1.5)],
        )

    def test_exact_words_keep_their_times(self):
        starts, missed = match_starts(["Hello,", "you."], [("hello", 0.5), ("you", 1.0)], 60)
        self.assertEqual((starts, missed), ([0.5, 1.0], []))

    def test_numerals_fall_between_heard_neighbours(self):
        words = "In eighteen eighty-one, Bell".split()
        starts, missed = match_starts(words, [("In", 0.2), ("1881,", 0.5), ("Bell", 1.4)], 60)
        self.assertEqual(missed, ["eighteen", "eighty-one,"])
        self.assertEqual((starts[0], starts[3]), (0.2, 1.4))
        self.assertTrue(starts[0] < starts[1] < starts[2] < starts[3])

    def test_crowded_words_get_distinct_frames_inside_the_beat(self):
        words = ["a", "b", "c", "d"]
        starts, _ = match_starts(words, [(w, 0.98) for w in words], 30)
        self.assertEqual(len(set(starts)), 4)
        self.assertEqual(starts, sorted(starts))
        self.assertLess(starts[-1], 1)

    def test_silence_still_yields_a_clock(self):
        starts, missed = match_starts(["one", "two"], [], 30)
        self.assertEqual(len(missed), 2)
        self.assertLess(starts[0], starts[1])

    def test_too_many_words_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "more words"):
            match_starts(["a", "b"], [], 1)


@unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg required")
class FitAndMixTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.takes = self.root / "takes"
        self.takes.mkdir()
        for i in (1, 2):
            tone(self.takes / f"line-0{i}.wav", 1)
        self.plan = {
            "title": "Test",
            "sources": [{"id": "s", "url": "https://example.org"}],
            "beats": [
                {"scene": "a", "caption": "One two", "seconds": 9, "source": "s", "starts": [0, 1]},
                {"scene": "b", "caption": "Three", "seconds": 9, "source": "s", "hold": 1.5},
            ],
        }

    def test_speech_and_holds_set_the_picture_clock(self):
        fit(self.plan, self.takes, self.root / "out")
        beats = json.loads((self.root / "out/plan.json").read_text())["beats"]
        self.assertNotIn("starts", beats[0])
        self.assertAlmostEqual(beats[1]["seconds"] - beats[0]["seconds"], 1.5, places=2)
        with wave.open(str(self.root / "out/voice.wav")) as f:
            self.assertEqual(
                f.getnframes(), sum(round(b["seconds"] * 30) for b in beats) * SAMPLES
            )
        self.assertEqual(self.plan["beats"][0]["seconds"], 9)

    def test_take_count_must_match_and_output_is_never_replaced(self):
        (self.takes / "line-02.wav").unlink()
        with self.assertRaisesRegex(ValueError, "1 takes for 2 beats"):
            fit(self.plan, self.takes, self.root / "out")
        self.assertFalse((self.root / "out").exists())

    def test_mix_keeps_the_voice_length(self):
        voice, bed = self.root / "v.wav", self.root / "b.wav"
        tone(voice, 4)
        tone(bed, 6, 0.05)
        out = self.root / "mix.wav"
        mix(voice, [bed], out)
        # The 24-bit mix has an extensible header, which Python 3.11's wave can't read.
        info = probe(out)
        self.assertEqual(float(info["format"]["duration"]) * RATE, 4 * RATE)
        self.assertEqual(info["streams"][0]["channels"], 2)
        with self.assertRaises(FileExistsError):
            mix(voice, [bed], out)


if __name__ == "__main__":
    unittest.main()
