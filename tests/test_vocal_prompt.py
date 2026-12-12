from __future__ import annotations

import unittest

from eprs.vocal_prompt import (
    audit_score_catchiness,
    build_pop_hook_score,
    hz_to_midi,
    recommended_vocal_range,
    validate_reference_prompt_score,
)


PHONES = {
    "who": "en_HH-UW1",
    "left": "en_L-EH1-F-T",
    "the": "en_DH-AH0",
    "door": "en_D-AO1-R",
    "open": "en_OW1-P-AH0-N",
    "in": "en_IH0-N",
    "june": "en_JH-UW1-N",
}


class VocalPromptTests(unittest.TestCase):
    def test_hz_to_midi_and_baritone_range(self):
        self.assertAlmostEqual(hz_to_midi(440.0), 69.0, places=4)
        self.assertAlmostEqual(hz_to_midi(116.2), 45.93, places=1)
        r = recommended_vocal_range(46.0)
        self.assertEqual(r["reference_median_midi"], 46)
        self.assertEqual(r["sweet_spot_low_midi"], 47)
        self.assertEqual(r["sweet_spot_high_midi"], 57)

    def test_reference_prompt_flags_constant_fake_pitch(self):
        flat_ref = [
            {
                "index": "flat",
                "language": "English",
                "time": [0, 3500],
                "duration": "0.20 0.60 0.60 0.60 0.60 0.55 0.35",
                "text": "<SP> who left the door open <SP>",
                "phoneme": "<SP> en_HH-UW1 en_L-EH1-F-T en_DH-AH0 en_D-AO1-R en_OW1-P-AH0-N <SP>",
                "note_pitch": "0 48 48 48 48 48 0",
                "note_type": "1 2 2 2 2 2 1",
            }
        ]
        warnings = validate_reference_prompt_score(flat_ref)
        self.assertTrue(any("Constant reference note_pitch" in w for w in warnings))

    def test_reference_uses_same_release_rule_as_singer(self):
        reference = [{
            "time": [0, 1250], "duration": "1.0 0.25",
            "text": "door <SP>", "phoneme": "en_D-AO1-R <SP>",
            "note_pitch": "55 0", "note_type": "2 1",
        }]
        with self.assertRaisesRegex(ValueError, "final rest"):
            validate_reference_prompt_score(reference)

    def test_build_pop_hook_and_audit_catches_sluggish_or_strained_scores(self):
        snappy = build_pop_hook_score(
            bpm=118.0,
            phoneme_lookup=PHONES,
            phrases=[
                {
                    "index": "hook-1",
                    "bar": 1,
                    "words": ["who", "left", "the", "door", "open"],
                    "beats": [0.5, 0.5, 0.5, 0.75, 1.0],
                    "pitches": [50, 53, 55, 57, 55],
                },
                {
                    "index": "hook-2",
                    "bar": 3,
                    "words": ["who", "left", "the", "door", "open"],
                    "beats": [0.5, 0.5, 0.5, 0.75, 1.0],
                    "pitches": [50, 53, 55, 57, 53],
                },
            ],
        )
        ok_audit = audit_score_catchiness(snappy, reference_midi_median=46.0)
        self.assertTrue(ok_audit["ok"], ok_audit)
        self.assertLess(ok_audit["mean_word_seconds"], 0.45)

        strained_dirge = build_pop_hook_score(
            bpm=60.0,
            phoneme_lookup=PHONES,
            phrases=[
                {
                    "index": "slow-1",
                    "bar": 1,
                    "words": ["who", "left", "the", "door", "open"],
                    "beats": [1.0, 1.0, 1.0, 1.0, 1.6],
                    "pitches": [64, 67, 69, 67, 64],
                }
            ],
        )
        bad_audit = audit_score_catchiness(strained_dirge, reference_midi_median=46.0)
        self.assertFalse(bad_audit["ok"])
        self.assertTrue(any("Sluggish" in w for w in bad_audit["warnings"]))
        self.assertTrue(any("Register strain" in w for w in bad_audit["warnings"]))


if __name__ == "__main__":
    unittest.main()
