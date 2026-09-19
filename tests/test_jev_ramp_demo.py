import importlib.util
from pathlib import Path
import random
import unittest

spec = importlib.util.spec_from_file_location(
    "jev_ramp_demo", Path(__file__).parents[1] / "scripts/jev_ramp_demo.py"
)
ramp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ramp)


class RampTests(unittest.TestCase):
    def test_every_chapter_has_exact_rate_without_boundary_duplicates(self):
        slots = ramp.schedule()
        self.assertEqual(len(slots), 744)
        self.assertEqual(len({s["time"] for s in slots}), 744)
        for chapter, hz in enumerate(ramp.RATES):
            part = [s for s in slots if s["chapter"] == chapter]
            self.assertEqual(len(part), 24 * hz)
            self.assertEqual(part[0]["time"], chapter * 24)
            self.assertEqual(part[-1]["time"], (chapter + 1) * 24 - 1 / hz)

    def test_selected_history_becomes_next_state_with_correct_time_clues(self):
        prior = [
            {
                "time": 0,
                "hz": 1,
                "selected": {
                    "gesture": "bass",
                    "note": "D",
                    "transition": "lift",
                    "motion": "open",
                },
            }
        ]
        state = ramp.make_state(ramp.schedule()[1], prior)
        self.assertEqual(state["recent"][0]["gesture"], "bass")
        self.assertEqual(state["recent"][0]["ago"], 1)
        self.assertEqual(state["clock"]["remaining_seconds"], 119)
        self.assertEqual(state["last_transition"], {"kind": "lift", "seconds_ago": 1})

    def test_sampling_uses_provider_weights_and_refuses_missing_predictions(self):
        self.assertEqual(
            ramp.sample(
                {"probabilities": {"a": 0, "b": 1}}, ["a", "b"], random.Random(1)
            ),
            "b",
        )
        with self.assertRaises(ValueError):
            ramp.sample({"choice": "a"}, ["a", "b"], random.Random(1))
