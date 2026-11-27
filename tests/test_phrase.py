import unittest
from eprs.beat import parse
from eprs.phrase import analyze_phrases


class PhraseTests(unittest.TestCase):
    def test_renaming_loop_does_not_disguise_stagnation(self):
        beat = parse('bars 16\ntrack a | X... .... .... .... | ; kind=kick end_bar=8\n'
                     'track b | X... .... .... .... | ; kind=kick start_bar=9 end_bar=16\n')
        report = analyze_phrases(beat)
        self.assertEqual(report['unchanged_cycles'][0]['end_bar'], 16)
        self.assertEqual(report['unchanged_lanes'][0]['end_bar'], 16)

    def test_breath_then_low_end_landing(self):
        beat = parse('bars 4\ntrack a | X... .... .... .... | ; kind=kick start_bar=3 gain=.8\n')
        report = analyze_phrases(beat)
        self.assertEqual(report['low_end_landings'][0]['bar'], 3)
        self.assertTrue(report['low_end_landings'][0]['after_bass_free_bar'])
        self.assertEqual(report['unchanged_cycles'], [])
