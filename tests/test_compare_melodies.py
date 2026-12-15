"""Deterministic score and pitch tests. No voice, models or playback required."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts.compare_melodies import compare, describe, phrases, score_habits


class MelodyTests(unittest.TestCase):
    def test_phrases_collapse_vibrato_and_split_at_rests(self):
        line = [60.1] * 25 + [60.8] * 4 + [60.1] * 10 + [None] * 10 + [60] * 12
        self.assertEqual(
            phrases(line + [62] * 20 + [None] * 40 + [62] * 25),
            [[(0, 60), (61, 62)], [(121, 62)]],
        )
        self.assertEqual(phrases([None] * 50), [])

    def test_longest_transposed_phrase_even_at_different_tempo(self):
        first = list(enumerate([47, 52, 55, 53, 51, 56, 50], start=100))
        second = [(2 * i, p) for i, p in enumerate([60, 63, 61, 59, 64, 62])]
        (match,) = compare([[first], [second], []])
        self.assertEqual(match["inputs"], [0, 1])
        self.assertEqual(match["steps"], [3, -2, -2, 5])
        self.assertEqual(
            match["onsets_s"],
            [[1.01, 1.02, 1.03, 1.04, 1.05], [0, 0.02, 0.04, 0.06, 0.08]],
        )
        self.assertEqual(compare([[first[:3], first[3:]], [second]]), [])

    def test_repeated_match_preserves_first_time_and_phrase_statistics(self):
        phrase = list(enumerate([62, 66, 68, 65]))
        later = [(t + 200, n + 3) for t, n in phrase]
        (match,) = compare([[phrase, later], [phrase]])
        self.assertEqual(match["onsets_s"][0][0], 0)
        stats = describe([phrase, later, [(400, 60)]])
        self.assertEqual(stats["pitch_changes"], 6)
        self.assertEqual(stats["small_steps"], 2)
        self.assertEqual(stats["descending_last_steps"], 2)

    def test_score_counts_real_gaps_and_excludes_singletons(self):
        rows = [
            {"note_pitch": value}
            for value in ["0 50 55 0 0 52 0 0", "0 50 50 0", "53 0 52 0 55", "0 0 44"]
        ]
        self.assertEqual(
            score_habits(rows),
            {
                "rows": 4,
                "lines_with_two_or_more_notes": 3,
                "rising_first": 1,
                "falling_last": 1,
                "one_internal_pause": 1,
                "internal_pause_counts": {0: 1, 1: 1, 2: 1},
            },
        )
        with self.assertRaises(ValueError):
            score_habits([{"note_pitch": "48 220"}])

    def test_scores_cli_does_not_emit_text_or_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "unreleased.json"
            source.write_text(
                json.dumps([{"note_pitch": "51 0 59", "text": "secret lyric"}])
            )
            script = Path(__file__).resolve().parents[1] / "scripts/compare_melodies.py"
            result = subprocess.check_output(
                [sys.executable, str(script), "--scores", str(source), str(source)],
                text=True,
            )
            self.assertEqual(json.loads(result)["totals"]["one_internal_pause"], 2)
            self.assertNotIn("secret", result)
            self.assertNotIn("unreleased", result)
