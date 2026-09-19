from pathlib import Path
import tempfile
import unittest
import wave

from eprs.audio import render
from eprs.beat import dumps, load
from eprs.jev_json import QUESTIONS, build_beat, conduct


class JevJsonTests(unittest.TestCase):
    def test_questions_cover_typed_json_conductor_fields(self):
        self.assertEqual(
            set(QUESTIONS),
            {"event", "note", "tone", "voice", "lyric", "energy", "wild"},
        )
        self.assertEqual(
            {question["type"] for question in QUESTIONS.values()},
            {"choice", "score", "noul"},
        )

    def test_offline_conduct_records_bounded_json_and_usage_shape(self):
        decisions, evidence = conduct(
            duration_seconds=2,
            tempo=120,
            decision_hz=2,
            seed=4,
        )
        self.assertEqual(len(decisions), 4)
        self.assertEqual(evidence["provider"], "local-fallback")
        self.assertEqual(evidence["decision_mode"], "mid-roll")
        self.assertEqual(decisions[0]["state"]["decision"]["controller"], "jev")
        self.assertEqual(evidence["requests_attempted"], 0)
        self.assertIn("voice_choices", evidence)
        self.assertIn("estimated_cost_usd", evidence["billing"])
        self.assertTrue(all(set(("event", "note", "tone", "voice", "lyric")) <= set(item) for item in decisions))

    def test_beat_with_typed_events_round_trips_and_renders(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "jev-json.beat"
            decisions, _ = conduct(duration_seconds=4, tempo=120, decision_hz=2, seed=8)
            beat = build_beat(
                title="JEV JSON Test",
                tempo=120,
                bars=2,
                seed=8,
                decisions=decisions,
                source=source,
                voice_samples={},
                animal_sample=None,
            )
            source.write_text(dumps(beat), encoding="utf-8")
            self.assertEqual(load(source).title, "JEV JSON Test")
            output = root / "render.wav"
            render(beat, output)
            with wave.open(str(output), "rb") as wav:
                self.assertEqual(wav.getframerate(), 48_000)
                self.assertEqual(wav.getnchannels(), 2)
                self.assertGreater(wav.getnframes(), 0)


if __name__ == "__main__":
    unittest.main()
