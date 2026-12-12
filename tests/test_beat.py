from pathlib import Path
from array import array
import math
import random
import tempfile
import unittest
import wave

from eprs.audio import SAMPLE_RATE, _hit, _load_sample, render
from eprs.beat import dumps, load, mutate, parse, track_active
from eprs.visualize import svg


BEAT = """\
title "Test Pocket"
tempo 100
meter 4/4
resolution 16
bars 2
swing 0.55
seed 42
track kick | X... .... x... .... | ; gain=0.7
track snare | .... x... .... x... |
notes bass | C2 . . . G1 . . . | ; voice=bass length=1.2
"""


class BeatTests(unittest.TestCase):
    def test_parse_musical_properties(self):
        beat = parse(BEAT)
        self.assertEqual(beat.title, "Test Pocket")
        self.assertEqual(beat.total_steps, 32)
        self.assertAlmostEqual(beat.duration, 4.8)
        self.assertEqual(beat.tracks[0].steps[0], "X")

    def test_dump_round_trip(self):
        first = parse(BEAT)
        second = parse(dumps(first))
        self.assertEqual(second.title, first.title)
        self.assertEqual(second.tracks[2].steps, first.tracks[2].steps)

    def test_mutation_is_deterministic_and_preserves_downbeat(self):
        beat = parse(BEAT)
        a = mutate(beat, 9, 0.3)
        b = mutate(beat, 9, 0.3)
        self.assertEqual(dumps(a), dumps(b))
        self.assertEqual(a.tracks[0].steps[0], "X")

    def test_render_has_expected_format_and_duration(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "test.wav"
            beat = parse(BEAT)
            render(beat, target)
            with wave.open(str(target), "rb") as wav:
                self.assertEqual(wav.getframerate(), SAMPLE_RATE)
                self.assertEqual(wav.getnchannels(), 2)
                self.assertGreater(wav.getnframes(), beat.duration * SAMPLE_RATE)

    def test_synthetic_drum_hits_are_damped_not_wire_bright(self):
        """Guard the human-ear fix against reintroducing full-band scratch."""
        for kind in ("hat", "snare", "clap", "stick"):
            with self.subTest(kind=kind):
                hit = _hit(kind, 0.15, random.Random(42))
                zero_crossing_rate = sum(
                    1 for left, right in zip(hit, hit[1:]) if (left < 0) != (right < 0)
                ) / len(hit)
                self.assertLess(zero_crossing_rate, 0.20)

    def test_pluck_voice_is_rounded_and_decays(self):
        """Keep guitar-like chord hits from becoming triangle-wave fuzz."""
        hit = _hit("pluck", 0.34, random.Random(42), 164.81)
        zero_crossing_rate = sum(
            1 for left, right in zip(hit, hit[1:]) if (left < 0) != (right < 0)
        ) / len(hit)
        self.assertLess(zero_crossing_rate, 0.025)
        early = math.sqrt(sum(value * value for value in hit[:SAMPLE_RATE // 20]) / (SAMPLE_RATE // 20))
        late_start = len(hit) - SAMPLE_RATE // 20
        late = math.sqrt(sum(value * value for value in hit[late_start:]) / (len(hit) - late_start))
        self.assertGreater(early, late * 1.8)

    def test_render_accepts_lossless_24_bit_voice_samples(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            sample = root / "voice.wav"
            rate = 24_000
            values = [round(math.sin(2 * math.pi * 220 * frame / rate) * 1_000_000) for frame in range(rate // 10)]
            payload = b"".join(value.to_bytes(3, "little", signed=True) for value in values)
            with wave.open(str(sample), "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(3)
                wav.setframerate(rate)
                wav.writeframes(payload)
            source = root / "sample.beat"
            source.write_text(BEAT.replace(
                "track kick | X... .... x... .... | ; gain=0.7",
                "track voice | X... .... .... .... | ; sample=voice.wav gain=0.7",
            ))
            target = root / "render.wav"
            render(load(source), target)
            with wave.open(str(target), "rb") as wav:
                self.assertEqual(wav.getframerate(), SAMPLE_RATE)
                self.assertGreater(wav.getnframes(), 0)

    def test_render_protects_score_and_sample_aliases_but_allows_rerenders(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "source.beat"
            sample = root / "raw.wav"
            source.write_text("tempo 400\nbars 1\ntrack call X... ; sample=raw.wav\n")
            with wave.open(str(sample), "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(SAMPLE_RATE)
                wav.writeframes(bytes([1, 1]) * 800)
            beat = load(source)
            for original in (source, sample):
                before = original.read_bytes()
                hardlink = root / (original.name + "-linked.wav")
                hardlink.hardlink_to(original)
                symlink = root / (original.name + "-alias.wav")
                symlink.symlink_to(original)
                for output in (original, hardlink, symlink):
                    with self.subTest(output=output.name), self.assertRaisesRegex(
                        ValueError, "overwrite a BeatScript input"
                    ):
                        render(beat, output)
                    self.assertEqual(original.read_bytes(), before)
            destination = root / "mix.wav"
            destination.write_bytes(b"previous render")
            self.assertEqual(render(beat, destination), destination)
            with wave.open(str(destination), "rb") as wav:
                self.assertEqual(wav.getnchannels(), 2)

    def test_sample_rms_leveling_matches_sources_and_honors_peak_ceiling(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            samples = []
            for name, amplitude in (("quiet.wav", 0.18), ("loud.wav", 0.72)):
                path = root / name
                values = [
                    amplitude * math.sin(2 * math.pi * 220 * frame / SAMPLE_RATE)
                    for frame in range(SAMPLE_RATE // 10)
                ]
                with wave.open(str(path), "wb") as wav:
                    wav.setnchannels(1)
                    wav.setsampwidth(2)
                    wav.setframerate(SAMPLE_RATE)
                    wav.writeframes(bytes().join(
                        int(value * 32767).to_bytes(2, "little", signed=True)
                        for value in values
                    ))
                samples.append(_load_sample(path, {
                    "sample_level": "rms",
                    "sample_target_rms": "0.16",
                    "sample_peak_ceiling": "0.88",
                })[0])
            rms_values = [
                math.sqrt(sum(value * value for value in values) / len(values))
                for values in samples
            ]
            self.assertAlmostEqual(rms_values[0], rms_values[1], places=3)
            self.assertLessEqual(max(abs(value) for value in samples[0]), 0.88)
            self.assertLessEqual(max(abs(value) for value in samples[1]), 0.88)

    def test_quiet_render_is_raised_to_safe_peak(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "quiet.wav"
            quiet = parse(BEAT.replace("gain=0.7", "gain=0.08"))
            render(quiet, target)
            with wave.open(str(target), "rb") as wav:
                payload = wav.readframes(wav.getnframes())
            values = array("h")
            values.frombytes(payload)
            self.assertGreater(max(abs(value) for value in values) / 32767, 0.85)

    def test_visualization_contains_tracks(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "test.svg"
            svg(parse(BEAT), target)
            text = target.read_text()
            self.assertIn("Test Pocket", text)
            self.assertIn("kick", text)
            self.assertIn("<circle", text)

    def test_invalid_symbol_has_line_context(self):
        with self.assertRaisesRegex(ValueError, r"<beat>:8"):
            parse(BEAT.replace("X...", "?..."))

    def test_sharp_notes_are_not_comments(self):
        beat = parse(BEAT.replace("C2 . . . G1", "C#2 . . . G#1"))
        self.assertEqual(beat.tracks[-1].steps[0], "C#2")

    def test_arrangement_options_scope_tracks_to_bars(self):
        arranged = BEAT.replace(
            "track kick | X... .... x... .... | ; gain=0.7",
            "track kick | X... .... x... .... | ; gain=0.7 start_bar=1 end_bar=2 every_bars=2",
        )
        beat = parse(arranged)
        kick = beat.tracks[0]
        self.assertTrue(track_active(kick, 0, beat.steps_per_bar))
        self.assertFalse(track_active(kick, beat.steps_per_bar, beat.steps_per_bar))

    def test_invalid_arrangement_range_is_rejected(self):
        arranged = BEAT.replace("; gain=0.7", "; gain=0.7 start_bar=3")
        with self.assertRaisesRegex(ValueError, "bar range"):
            parse(arranged)

    def test_nonfinite_and_unsafe_arrangement_options_are_rejected(self):
        for option, value, message in (
            ("gain", "nan", "gain must be finite"),
            ("pan", "2", "pan must be between"),
            ("humanize_ms", "-1", "humanize_ms must not be negative"),
            ("length", "0", "length must be positive"),
        ):
            text = (
                'title "Unsafe"\ntempo 100\nmeter 4/4\nresolution 16\n'
                f'bars 1\ntrack kick X... ; {option}={value}\n'
            )
            with self.subTest(option=option), self.assertRaisesRegex(ValueError, message):
                parse(text)


class ExampleTests(unittest.TestCase):
    def test_all_examples_parse(self):
        examples = Path(__file__).parents[1] / "examples" / "beats"
        for path in examples.glob("*.beat"):
            with self.subTest(path=path):
                self.assertGreater(load(path).duration, 0)


if __name__ == "__main__":
    unittest.main()
