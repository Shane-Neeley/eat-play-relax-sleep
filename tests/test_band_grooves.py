from __future__ import annotations

import unittest
import numpy as np

from eprs.band_grooves import (
    SAMPLE_RATE,
    master_mix,
    polish_vocal_stem,
    render_drums,
    render_funk_bass,
    render_horn_stabs,
    render_marimba_hook,
    render_pluck_guitar,
    render_rhodes_chords,
)


class BandGroovesTests(unittest.TestCase):
    def test_renders_balanced_section_aware_stems_and_masters_safely(self):
        sections = ["intro", "verse", "chorus", "break", "bridge"]
        roots = [38, 43, 45, 38, 41]
        voicings = [
            [50, 57, 62, 65],
            [55, 59, 62, 67],
            [57, 61, 64, 69],
            [50, 57, 62, 65],
            [53, 57, 60, 64],
        ]
        riff = [(0, 74, 0.9), (3, 77, 0.8), (6, 79, 0.95), (10, 77, 0.8), (12, 74, 0.85)]

        drums = render_drums(5, 120.0, sections)
        bass = render_funk_bass(5, 120.0, roots, sections)
        rhodes = render_rhodes_chords(5, 120.0, voicings, sections)
        guitar = render_pluck_guitar(5, 120.0, voicings, sections)
        horns = render_horn_stabs(5, 120.0, voicings, sections)
        marimba = render_marimba_hook(5, 120.0, riff, sections, bar_transpose=[0, 0, 0, 0, 2])

        expected_len = int(round(5 * (240.0 / 120.0) * SAMPLE_RATE))
        self.assertEqual(drums.shape, (expected_len, 2))
        self.assertEqual(bass.shape, (expected_len, 2))
        self.assertEqual(rhodes.shape, (expected_len, 2))
        self.assertEqual(guitar.shape, (expected_len, 2))
        self.assertEqual(horns.shape, (expected_len, 2))
        self.assertEqual(marimba.shape, (expected_len, 2))

        # Break bar body (bar index 3, after prior bar's tail decays) should be silent in drums, bass, horns
        bar_len = expected_len // 5
        tail_guard = int(0.35 * SAMPLE_RATE)
        self.assertEqual(float(np.max(np.abs(drums[3 * bar_len + tail_guard : 4 * bar_len]))), 0.0)
        self.assertEqual(float(np.max(np.abs(bass[3 * bar_len + tail_guard : 4 * bar_len]))), 0.0)
        self.assertEqual(float(np.max(np.abs(horns[3 * bar_len + tail_guard : 4 * bar_len]))), 0.0)
        # Chorus bar (bar index 2) should have active guitar, horns, and marimba
        self.assertGreater(float(np.max(np.abs(guitar[2 * bar_len : 3 * bar_len]))), 0.01)
        self.assertGreater(float(np.max(np.abs(horns[2 * bar_len : 3 * bar_len]))), 0.01)
        self.assertGreater(float(np.max(np.abs(marimba[2 * bar_len : 3 * bar_len]))), 0.01)
        # Bridge bar (bar index 4) should have active half-time drums and bass
        self.assertGreater(float(np.max(np.abs(drums[4 * bar_len :]))), 0.01)
        self.assertGreater(float(np.max(np.abs(bass[4 * bar_len :]))), 0.01)

        t = np.arange(SAMPLE_RATE, dtype=np.float32) / SAMPLE_RATE
        vocal = np.sin(2.0 * np.pi * 220.0 * t) * 0.2
        polished = polish_vocal_stem(vocal, SAMPLE_RATE, double_mix=0.2)
        self.assertEqual(polished.shape, (SAMPLE_RATE, 2))
        self.assertTrue(np.isfinite(polished).all())

        master = master_mix(
            {
                "drums": (drums, 0.0),
                "bass": (bass, -1.0),
                "rhodes": (rhodes, -3.0),
                "guitar": (guitar, -2.0),
                "horns": (horns, -4.0),
                "marimba": (marimba, -5.0),
            },
            ceiling_db=-1.0,
        )
        self.assertLessEqual(float(np.max(np.abs(master))), 10.0 ** (-1.0 / 20.0) + 1e-4)
        self.assertTrue(np.isfinite(master).all())


if __name__ == "__main__":
    unittest.main()
