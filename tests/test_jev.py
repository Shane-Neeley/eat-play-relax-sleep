import json
import os
from pathlib import Path
import random
import tempfile
import unittest
import wave

from eprs.beat import dumps, load
from eprs.jev import (
    ACTION_OPTIONS,
    DECISION_MODES,
    QUESTIONS,
    build_beat,
    conduct,
    decision_mode_info,
    load_api_key,
    musical_state,
    render_jev_song,
    resolve_decision,
)
from eprs.audio import render
from eprs.system import new_song


class FakeJev:
    model = "jev-test"
    endpoint = "https://example.invalid"

    def __init__(self):
        self.calls = []

    def system_one(self, state, questions):
        self.calls.append((state, questions))
        return {
            "model": self.model,
            "answers": {
                "next_move": {
                    "type": "choice",
                    "choice": "noise",
                    "confidence": 0.91,
                    "probabilities": {name: (0.9 if name == "noise" else 0.1 / 6) for name in ACTION_OPTIONS},
                },
                "energy_move": {"type": "score", "score": 2.0, "confidence": 0.8},
                "include_call": {"type": "noul", "noul": 0.75},
            },
            "usage": {"input_tokens": 10, "output_tokens": 4},
        }


class JevTests(unittest.TestCase):
    def test_decision_modes_explain_when_mid_roll_is_appropriate(self):
        self.assertEqual(DECISION_MODES, ("preplanned", "mid-roll"))
        preplanned = decision_mode_info("preplanned")
        mid_roll = decision_mode_info("mid-roll")
        self.assertEqual(preplanned["controller"], "authored-score")
        self.assertEqual(mid_roll["controller"], "jev")
        self.assertIn("uncertain", " ".join(mid_roll["best_when"]))
        self.assertIn("audio", " ".join(mid_roll["tradeoffs"]))
        self.assertTrue(mid_roll["reason_codes"])
        with self.assertRaises(ValueError):
            decision_mode_info("live-listening")

    def test_questions_use_all_three_typed_primitives(self):
        self.assertEqual({value["type"] for value in QUESTIONS.values()}, {"choice", "score", "noul"})
        self.assertEqual(set(QUESTIONS["next_move"]["criteria"]), set(ACTION_OPTIONS))

    def test_structured_state_is_small_and_explicit(self):
        state = musical_state(
            tick=3,
            elapsed_seconds=3.0,
            duration_seconds=20.0,
            tempo=108,
            decision_hz=1.0,
            energy=0.4,
            recent_actions=["anchor", "space"],
            animal_label="bell miner gesture",
        )
        self.assertEqual(state["eprs_phase"], "eat")
        self.assertEqual(state["clock"]["bar"], 2)
        self.assertEqual(state["source"]["animal_gesture"], "bell miner gesture")
        self.assertEqual(state["decision"]["mode"], "mid-roll")
        self.assertIn("does not receive or listen to audio", state["decision"]["boundary"])

    def test_low_confidence_choice_uses_local_fallback(self):
        state = musical_state(
            tick=0,
            elapsed_seconds=0,
            duration_seconds=20,
            tempo=108,
            decision_hz=1,
            energy=0.4,
            recent_actions=[],
            animal_label="none",
        )
        result = resolve_decision(
            {"answers": {"next_move": {"choice": "noise", "confidence": 0.01}}},
            state=state,
            tick=0,
            rng=random.Random(1),
        )
        self.assertEqual(result["action_source"], "local-fallback")
        self.assertIn(result["action"], ACTION_OPTIONS)

    def test_conduct_batches_three_questions_and_records_provider(self):
        fake = FakeJev()
        decisions, evidence = conduct(
            duration_seconds=2.1,
            tempo=108,
            decision_hz=2,
            seed=7,
            animal_label="bell miner gesture",
            client=fake,
        )
        self.assertEqual(len(decisions), 4)
        self.assertEqual(len(fake.calls), 4)
        self.assertEqual(set(fake.calls[0][1]), {"next_move", "energy_move", "include_call"})
        self.assertEqual(evidence["provider"], "TypeSafe Jev")
        self.assertEqual(evidence["decision_mode"], "mid-roll")
        self.assertEqual(evidence["decision_controller"], "jev")
        self.assertFalse(evidence["fallback_used"])
        self.assertTrue(all(item["action"] == "noise" for item in decisions))
        self.assertTrue(all(item["call"] for item in decisions))

    def test_offline_conduct_has_no_provider(self):
        decisions, evidence = conduct(
            duration_seconds=2,
            tempo=108,
            decision_hz=1,
            seed=7,
            animal_label="none",
        )
        self.assertEqual(len(decisions), 2)
        self.assertEqual(evidence["provider"], "local-fallback")
        self.assertEqual(evidence["requests_attempted"], 0)

    def test_key_loader_prefers_environment_without_writing(self):
        previous = os.environ.get("TYPESAFE_API_KEY")
        os.environ["TYPESAFE_API_KEY"] = "test-key"
        try:
            value, source = load_api_key()
        finally:
            if previous is None:
                os.environ.pop("TYPESAFE_API_KEY", None)
            else:
                os.environ["TYPESAFE_API_KEY"] = previous
        self.assertEqual(value, "test-key")
        self.assertIn("environment", source)

    def test_beat_builds_and_renders_without_network(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "jev.beat"
            decisions, _ = conduct(
                duration_seconds=4,
                tempo=120,
                decision_hz=1,
                seed=9,
                animal_label="none",
            )
            beat = build_beat(
                title="Jev Test",
                tempo=120,
                bars=2,
                seed=9,
                decisions=decisions,
                source=source,
                animal_sample=None,
            )
            source.write_text(dumps(beat), encoding="utf-8")
            self.assertEqual(load(source).title, "Jev Test")
            output = root / "render.wav"
            render(beat, output)
            with wave.open(str(output), "rb") as wav:
                self.assertEqual(wav.getframerate(), 48_000)
                self.assertEqual(wav.getnchannels(), 2)
                self.assertGreater(wav.getnframes(), 0)

    def test_offline_render_persists_the_selected_decision_mode(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            song = new_song(root, "Jev Mode")
            result = render_jev_song(
                song,
                offline=True,
                tempo=120,
                bars=1,
                decision_hz=1,
                decision_mode="preplanned",
            )
            run = json.loads(Path(result["run_record"]).read_text())
            trace = json.loads(Path(result["trace"]).read_text())
            self.assertEqual(run["decision_mode"], "preplanned")
            self.assertEqual(run["provider"]["decision_controller"], "authored-score")
            self.assertEqual(trace["decisions"][0]["state"]["decision"]["mode"], "preplanned")


if __name__ == "__main__":
    unittest.main()
