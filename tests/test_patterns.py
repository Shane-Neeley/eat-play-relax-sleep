from pathlib import Path
import tempfile
import unittest

from eprs.beat import dumps, parse
from eprs.cli import parser
from eprs.patterns import PATTERNS, make_pattern, write_pattern
from eprs.phrase import analyze_phrases


class PatternTests(unittest.TestCase):
    def test_backbeat_and_bar_grid_survive_answers_and_fills(self):
        for name, preset in PATTERNS.items():
            beat = make_pattern(name, bars=16)
            self.assertEqual(beat.meter, (4, 4))
            self.assertEqual(beat.swing, .5)
            for track in beat.tracks:
                self.assertEqual(len(track.steps), 16 * 16)
            snare = next(t for t in beat.tracks if t.name == 'backbeat')
            for bar in range(16):
                accented = {i for i, hit in enumerate(snare.steps[bar * 16:(bar + 1) * 16]) if hit == 'X'}
                self.assertEqual(accented, set(preset['backbeat']), name)
            restored = parse(dumps(beat))
            self.assertEqual(restored.tracks, beat.tracks)

    def test_bass_locks_to_kick_or_deliberate_offbeat(self):
        for name in PATTERNS:
            beat = make_pattern(name, bass_note='Bb1')
            kick, bass = beat.tracks[0], beat.tracks[-1]
            for i, note in enumerate(bass.steps):
                if note != '.':
                    self.assertEqual(note, 'Bb1')
                    if name == 'four-on-floor':
                        self.assertEqual(i % 4, 2)
                    else:
                        self.assertIn(kick.steps[i], 'Xx')

    def test_fill_is_phrase_end_only_and_not_misread_as_static_timeline(self):
        for name in PATTERNS:
            beat = make_pattern(name, bars=16)
            fill = next(t for t in beat.tracks if t.name == 'phrase_fill')
            self.assertEqual([i for i, hit in enumerate(fill.steps) if hit != '.'], [126, 127, 254, 255])
        report = analyze_phrases(make_pattern('rock'))
        self.assertFalse(report['unchanged_lanes'])

    def test_invalid_options_and_overwrite_are_rejected(self):
        for options in ({'bars': 7}, {'bars': True}, {'tempo': float('nan')},
                        {'tempo': 0}, {'bass_note': 'E#1'}, {'bass_note': 'E1 G1'}):
            with self.assertRaises(ValueError):
                make_pattern('rock', **options)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'starter.beat'
            write_pattern('rock', path, drums_only=True)
            self.assertEqual(len(parse(path.read_text()).tracks), 4)
            with self.assertRaises(FileExistsError):
                write_pattern('funk', path)

    def test_cli_exposes_editable_starters(self):
        args = parser().parse_args(['patterns', 'write', 'boom-bap', '--out', 'test.beat', '--tempo', '96'])
        self.assertEqual(args.tempo, 96)
        self.assertEqual(args.name, 'boom-bap')
