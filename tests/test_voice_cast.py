"""Synthetic fixtures only. Never inspect or render a user's enrolled voice."""

from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from importlib.util import find_spec
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import wave

from eprs import cli, producer
from eprs.singing_score import melody_events
from eprs.vocal_prompt import validate_reference_prompt_score
from eprs.vocal_tone import render_tone, shape
from eprs.voice_cast import cast, load_reference


def phrase(**changes):
    return {
        "time": [0, 3000],
        "duration": "0.8 0.8 1 0.4",
        "text": "one two three <SP>",
        "phoneme": "en_W-AH1-N en_T-UW1 en_TH-R-IY1 <SP>",
        "note_pitch": "49 52 55 0",
        "note_type": "2 2 2 1",
        **changes,
    }


REST = {
    "time": [0, 3000],
    "text": "<SP>",
    "phoneme": "<SP>",
    "note_pitch": "0",
    "note_type": "1",
    "duration": "3",
}
BAD_SLUR = phrase(text="one privateword three <SP>", note_type="2 3 2 1")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


class VoiceScoreTests(unittest.TestCase):
    def test_timing_keeps_slur_notes_and_advances_through_rests_and_gaps(self):
        first = phrase(
            time=[400, 3400],
            text="one one <SP> two <SP>",
            phoneme="en_W-AH1-N en_W-AH1-N <SP> en_T-UW1 <SP>",
            note_type="2 3 1 2 1",
            note_pitch="45 47 0 49 0",
            duration="0.2 0.4 0.3 1.7 0.4",
        )
        second = phrase(time=[4050, 7050])
        events = melody_events([first, second])
        self.assertEqual(
            events,
            [
                {"start_seconds": start, "end_seconds": end, "midi": pitch}
                for start, end, pitch in [
                    (0.4, 0.6, 45),
                    (0.6, 1, 47),
                    (1.3, 3, 49),
                    (4.05, 4.85, 49),
                    (4.85, 5.65, 52),
                    (5.65, 6.65, 55),
                ]
            ],
        )

    def test_invalid_or_empty_melody(self):
        for score in ([], [REST], [BAD_SLUR], [phrase(), phrase()]):
            with self.subTest(score=score), self.assertRaises(ValueError):
                melody_events(score)

    def test_only_isolated_octaves_trigger_warning(self):
        for notes, expected in [
            ("50 62 50 0", True),
            ("60 45 59 0", True),
            ("50 62 63 0", False),
            ("50 61 50 0", False),
            ("50 70 56 0", False),
        ]:
            with self.subTest(notes=notes):
                warnings = validate_reference_prompt_score([phrase(note_pitch=notes)])
                self.assertEqual(any("octave" in w.lower() for w in warnings), expected)


class VoiceCastTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.roster = self.root / ".eprs-local/voice-cast.json"
        self.data = {
            "schema": "eprs.voice-cast/v1",
            "single_performer_consent": True,
            "registers": {"low": [40, 48], "mid": [49, 56], "high": [57, 67]},
            "references": {},
        }
        self.amber = self.enroll("amber")

    def save(self):
        self.roster.write_text(json.dumps(self.data))

    def enroll(self, name, *, score=None, **settings):
        folder = self.roster.parent / "private" / name
        folder.mkdir(parents=True, exist_ok=True)
        with wave.open(str(folder / "prompt.wav"), "wb") as wav:
            wav.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
            wav.writeframes(b"\x01\x00" * 72000)
        (folder / "prompt.json").write_text(json.dumps([score or phrase()]))
        (folder / "prompt-manifest.json").write_text(
            json.dumps(
                {
                    "schema": "eprs.soulx-prompt/v1",
                    "consent": True,
                    "prompt_wav_sha256": digest(folder / "prompt.wav"),
                    "prompt_json_sha256": digest(folder / "prompt.json"),
                }
            )
        )
        self.data["references"][name] = {
            "folder": f"private/{name}",
            "enabled": True,
            "preferred": ["lead"],
            "registers": ["low", "mid"],
            "tone": "smooth",
            **settings,
        }
        self.save()
        return folder

    def assert_denied(self, name="amber"):
        for action in (
            lambda: load_reference(self.roster, name),
            lambda: cast(self.root, [], 1, reference=name),
        ):
            with self.assertRaises(ValueError) as caught:
                action()
            self.assertNotIn("private", str(caught.exception))
            self.assertNotIn(str(self.root), str(caught.exception))

    def test_exact_consent_required_at_both_levels(self):
        receipt = self.amber / "prompt-manifest.json"
        meta = json.loads(receipt.read_text())
        for value in (False, 1, "yes", None):
            with self.subTest(consent=value):
                self.data["single_performer_consent"] = value
                self.save()
                self.assert_denied()
                self.data["single_performer_consent"] = True
                self.save()
                receipt.write_text(json.dumps({**meta, "consent": value}))
                self.assert_denied()
                receipt.write_text(json.dumps(meta))

    def test_revoked_and_invalid_enrollments_skipped_unless_pinned(self):
        self.enroll("off", enabled=False)
        self.enroll("invalid id")
        self.enroll("slur", score=BAD_SLUR)
        self.enroll("rest", score=REST)
        self.enroll("role", preferred=["unknown"])
        self.enroll("band", registers=[])
        self.enroll("effect", tone="unknown")
        for name in (
            "off",
            "invalid id",
            "slur",
            "rest",
            "role",
            "band",
            "effect",
            "unknown",
        ):
            with self.subTest(name=name):
                self.assert_denied(name)
        result = cast(self.root, [], 7)
        self.assertEqual(result["unavailable"], 7)
        self.assertEqual({row["reference"] for row in result["options"]}, {"amber"})
        self.assertNotIn("private", json.dumps(result))

    def test_missing_files_hash_drift_and_symlinked_files(self):
        for name in ("prompt.wav", "prompt.json", "prompt-manifest.json"):
            with self.subTest(file=name):
                path = self.amber / name
                original = path.rename(self.root / name)
                self.assert_denied()
                path.symlink_to(original)
                self.assert_denied()
                path.unlink()
                if name != "prompt-manifest.json":
                    # Still parseable. Only a hash check will catch a trailing space.
                    path.write_bytes(original.read_bytes() + b" ")
                    self.assert_denied()
                original.replace(path)
                self.assertEqual(
                    load_reference(self.roster, "amber").folder, self.amber.resolve()
                )

    def test_rejects_absolute_escaped_and_symlinked_paths_even_with_matching_hashes(
        self,
    ):
        row = self.data["references"]["amber"]
        row["folder"] = str(self.amber)
        self.save()
        self.assert_denied()
        outside = self.amber.rename(self.root / "outside")
        row["folder"] = "../outside"
        self.save()
        self.assert_denied()
        self.amber.symlink_to(outside, target_is_directory=True)
        row["folder"] = "private/amber"
        self.save()
        self.assert_denied()

    def test_roster_cannot_be_redirected(self):
        outside = self.roster.rename(self.root / "external.json")
        self.roster.symlink_to(outside)
        self.assert_denied()

    def test_missing_or_malformed_roster_fails_closed(self):
        self.roster.unlink()
        self.assert_denied()
        for invalid in (
            "privateword",
            "[]",
            json.dumps({**self.data, "schema": "unknown"}),
        ):
            self.roster.write_text(invalid)
            self.assert_denied()
        self.data["references"]["amber"]["folder"] = {"private": "invalid"}
        self.save()
        self.assert_denied()

    def test_bad_register_boundaries(self):
        for pair in ([0, 50], [50, 128], [True, 55], [50, 49], [55], {"a": 1, "b": 2}):
            self.data["registers"]["mid"] = pair
            self.save()
            with self.subTest(pair=pair), self.assertRaises(ValueError):
                cast(self.root, [], 8)

    def test_seed_replay_independent_of_roster_order_and_distinct_before_repeat(self):
        self.enroll("blue", tone="raw")
        self.enroll("coral", tone="radio")
        first = cast(self.root, [], 3)
        self.data["references"] = dict(reversed(self.data["references"].items()))
        self.save()
        self.assertEqual(first, cast(self.root, [], 3))
        self.assertEqual(
            {row["reference"]: row["tone"] for row in first["options"]},
            {"amber": "smooth", "blue": "raw", "coral": "radio"},
        )
        self.assertEqual(len(first["options"]), 3)
        self.assertTrue(
            any(cast(self.root, [], i)["options"] != first["options"] for i in range(6))
        )
        single = cast(self.root, [], 3, reference="amber", register="mid")
        self.assertEqual(len({row["treatment"] for row in single["options"]}), 3)

    def test_role_fit_and_only_recent_completed_runs_affect_ranking(self):
        self.enroll("blue", preferred=["reply"])

        def winners(role, history):
            return [
                cast(self.root, history, i, role=role, register="mid", treatment="dry")[
                    "options"
                ][0]["reference"]
                for i in range(32)
            ]

        lead = winners("lead", [])
        self.assertGreater(lead.count("amber"), 16)
        self.assertGreater(winners("reply", []).count("blue"), 16)
        run = {
            "stage": "complete",
            "concept": {"vocals": {"cast": {"reference": "amber"}}},
        }
        self.assertLess(winners("lead", [run] * 12).count("amber"), lead.count("amber"))
        self.assertEqual(winners("lead", [{**run, "stage": "mix"}] * 12), lead)
        self.assertEqual(
            winners("lead", [{"stage": "complete", "concept": {"vocals": None}}]), lead
        )
        self.assertEqual(
            winners("lead", [run] + [{"stage": "complete", "concept": {}}] * 12), lead
        )

    def test_scored_part_never_transposed_or_reassigned_to_override_a_pin(self):
        self.enroll("blue", registers=["high"])
        path = self.root / "melody.json"
        path.write_text(json.dumps([phrase(note_pitch="55 60 63 0")]))
        before = digest(path)
        result = cast(self.root, [], 24, score=path)
        self.assertEqual(result["score_median_midi"], 60)
        for row in result["options"]:
            self.assertEqual((row["reference"], row["register"]), ("blue", "high"))
        for pins in ({"reference": "amber"}, {"register": "mid"}):
            with self.subTest(pins=pins), self.assertRaises(ValueError):
                cast(self.root, [], 24, score=path, **pins)
        self.assertEqual(digest(path), before)
        path.write_text(json.dumps([BAD_SLUR]))
        with self.assertRaises(ValueError) as caught:
            cast(self.root, [], 24, score=path)
        self.assertNotIn("privateword", str(caught.exception))

    def test_cli_brief_opt_in_pins_and_prompt_warning(self):
        self.enroll("blue", score=phrase(note_pitch="50 65 51 0"))
        automatic = cast(self.root, [], 7)
        self.assertEqual(automatic["unavailable"], 1)
        self.assertEqual({row["reference"] for row in automatic["options"]}, {"amber"})
        config = self.root / "config"
        config.mkdir()
        (config / "producer.json").write_text(
            json.dumps(
                {
                    "schema": "eprs.producer-policy/v1",
                    "quality": {},
                    "lanes": [{"id": "test", "engine": "beat", "idea": "test"}],
                }
            )
        )
        score = self.root / "part.json"
        score.write_text(json.dumps([phrase()]))
        parser = cli.parser()
        base = [
            "produce",
            "brief",
            "--key",
            "cast",
            "--seed",
            "7",
            "--root",
            str(self.root),
        ]
        self.assertNotIn("voice", producer.run(parser.parse_args(base))["exploration"])
        pins = [
            "--voice-role",
            "double",
            "--voice-reference",
            "blue",
            "--voice-register",
            "mid",
            "--voice-treatment",
            "dry",
            "--voice-tone",
            "radio",
            "--voice-score",
            str(score),
        ]
        voice = producer.run(parser.parse_args(base + pins))["exploration"]["voice"]
        self.assertEqual((voice["seed"], voice["score_median_midi"]), (7, 52))
        (option,) = voice["options"]
        self.assertTrue(
            any("octave" in warning.lower() for warning in option["warnings"])
        )
        self.assertEqual(option["median_midi_target"], [49, 56])
        expected = dict(
            role="double",
            reference="blue",
            register="mid",
            treatment="dry",
            tone="radio",
        )
        self.assertEqual({key: option[key] for key in expected}, expected)
        with self.assertRaises(ValueError):
            producer.run(
                parser.parse_args(
                    ["produce", "status", "--root", str(self.root), *pins]
                )
            )

    def test_cli_rejects_competing_correction_targets(self):
        parser = cli.parser()
        args = [
            "autotune",
            "a.wav",
            "--out",
            "b.wav",
            "--intent",
            "test",
            "--score",
            "part.json",
        ]
        self.assertEqual(parser.parse_args(args).score, "part.json")
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            parser.parse_args([*args, "--melody", "events.json"])

    def test_cli_passes_only_validated_note_events_to_correction(self):
        score = self.root / "part.json"
        out = self.root / "b.wav"
        args = [
            "autotune",
            str(self.root / "a.wav"),
            "--out",
            str(out),
            "--intent",
            "fixture",
            "--score",
            str(score),
        ]
        with patch.object(cli, "render_autotune") as render:
            score.write_text(json.dumps([BAD_SLUR]))
            with redirect_stderr(StringIO()) as errors:
                self.assertEqual(cli.main(args), 2)
            self.assertNotIn("privateword", errors.getvalue())
            render.assert_not_called()
            score.write_text(json.dumps([phrase()]))
            render.return_value = (
                out,
                out.with_suffix(".json"),
                dict(settings={}, analysis={}, review={}),
            )
            with redirect_stdout(StringIO()):
                self.assertEqual(cli.main(args), 0)
            render.assert_called_once()
            self.assertEqual(
                render.call_args.kwargs["melody"], melody_events([phrase()])
            )


@unittest.skipUnless(
    all(find_spec(mod) for mod in ("numpy", "scipy", "soundfile")),
    "Optional vocal processing dependencies required",
)
class VocalToneTests(unittest.TestCase):
    rate = 24000

    def tone(self, hz):
        import numpy as np

        return np.sin((2 * np.pi * hz / self.rate) * np.arange(self.rate))

    def test_smooth_cuts_voiced_edge_only_and_preserves_stereo(self):
        import numpy as np

        body, edge = self.tone(240), self.tone(3100)
        x = 0.2 * (body + edge)
        x[10800:15600] = 0  # gap
        x[15600:] = 0.05 * edge[15600:]  # isolated high-frequency consonant
        samples = np.column_stack((x, -0.45 * x))
        raw, _ = shape(samples.copy(), self.rate, "raw")
        np.testing.assert_array_equal(raw, samples)
        y, stats = shape(samples.copy(), self.rate, "smooth")
        self.assertEqual(y.shape, samples.shape)
        np.testing.assert_allclose(y[:, 1], -0.45 * y[:, 0], atol=1e-9)
        # Project the sustained part onto each component separately, clear of transitions.
        sustained = slice(2400, 9600)
        for component, lower, upper in [(body, 0.99, 1.01), (edge, 0.30, 0.56)]:
            gain = np.dot(y[sustained, 0], component[sustained]) / np.dot(
                x[sustained], component[sustained]
            )
            self.assertTrue(lower < gain < upper, gain)
        np.testing.assert_allclose(y[12000:14400], samples[12000:14400], atol=1e-9)
        np.testing.assert_allclose(y[18000:21600], samples[18000:21600], atol=1e-9)
        self.assertGreater(
            stats["upper_mid_to_body_db"] - stats["output_upper_mid_to_body_db"], 5
        )
        self.assertLessEqual(stats["peak_band_cut_db"], 10)

    def test_radio_limits_bandwidth(self):
        import numpy as np

        low, mid, air = (self.tone(hz) for hz in (150, 1000, 6500))
        x = 0.1 * (low + mid + air)
        y, _ = shape(x[:, None], self.rate, "radio")
        for component, max_gain in [(low, 0.2), (air, 0.2), (mid, 1.01)]:
            gain = np.dot(y[:, 0], component) / np.dot(x, component)
            self.assertLess(abs(gain), max_gain)
            if component is mid:
                self.assertGreater(gain, 0.9)

    def test_invalid_inputs_rejected(self):
        import numpy as np

        mono = self.tone(240)[:, None]
        for samples, rate, tone in [
            (mono[:100], self.rate, "smooth"),
            (mono[:, 0], self.rate, "smooth"),
            (np.tile(mono, (1, 3)), self.rate, "smooth"),
            (mono, 8000, "smooth"),
            (mono, self.rate, "unknown"),
            (np.zeros_like(mono), self.rate, "smooth"),
            (np.full_like(mono, np.nan), self.rate, "raw"),
        ]:
            with (
                self.subTest(shape=samples.shape, rate=rate, tone=tone),
                self.assertRaises(ValueError),
            ):
                shape(samples, rate, tone)

    def test_cli_render_preserves_source_writes_auditable_wav_and_refuses_overwrite(
        self,
    ):
        import soundfile as sf

        with TemporaryDirectory() as tmp:
            src = Path(tmp) / "private.wav"
            dst = Path(tmp) / "new" / "shaped.wav"
            sidecar = dst.with_suffix(".wav.json")
            sf.write(src, 0.2 * (self.tone(240) + self.tone(3100)), self.rate)
            before = digest(src)
            with redirect_stdout(StringIO()) as stdout:
                self.assertEqual(
                    cli.main(
                        ["vocal-tone", str(src), "--tone", "smooth", "--out", str(dst)]
                    ),
                    0,
                )
            report = json.loads(stdout.getvalue())
            self.assertEqual(report, json.loads(sidecar.read_text()))
            self.assertNotIn("private", stdout.getvalue())
            self.assertEqual(report["schema"], "eprs.vocal-tone/v1")
            self.assertEqual(
                (report["tone"], report["source_sha256"]), ("smooth", before)
            )
            self.assertEqual(report["output_sha256"], digest(dst))
            self.assertEqual(
                (report["sample_rate"], report["frames"]), (self.rate, self.rate)
            )
            self.assertEqual(sf.info(dst).subtype, "PCM_24")
            with self.assertRaises(FileExistsError):
                render_tone(src, dst, "radio")
            self.assertEqual(report["output_sha256"], digest(dst))
            dst.unlink()
            with self.assertRaises(FileExistsError):
                render_tone(src, dst, "radio")
            self.assertFalse(dst.exists())
            self.assertEqual(report, json.loads(sidecar.read_text()))
            self.assertEqual(before, digest(src))

    def test_no_partial_render_on_clipping_or_dangling_links(self):
        import soundfile as sf

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dst, receipt = (
                root / "src.wav",
                root / "out.wav",
                root / "out.wav.json",
            )
            sf.write(src, 1.2 * self.tone(240), self.rate, subtype="FLOAT")
            with self.assertRaisesRegex(ValueError, "clip"):
                render_tone(src, dst, "raw")
            self.assertFalse(dst.exists() or receipt.exists())
            sf.write(src, 0.2 * self.tone(240), self.rate)
            for link in (dst, receipt):
                link.symlink_to(root / "absent")
                with self.subTest(link=link.name), self.assertRaises(FileExistsError):
                    render_tone(src, dst, "raw")
                self.assertFalse(dst.exists() or receipt.exists())
                link.unlink()
