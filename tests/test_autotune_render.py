"""Exercise the real optional vocoder with adversarial input signals."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

from eprs.autotune import render_autotune, settings_for

AVAILABLE = all(importlib.util.find_spec(name) for name in ('numpy', 'soundfile', 'pyworld'))


@unittest.skipUnless(AVAILABLE, 'optional WORLD environment unavailable')
class AutotuneRenderTests(unittest.TestCase):
    def test_score_targets_exclude_unscored_voiced_audio(self):
        import numpy as np
        import soundfile as sf
        with tempfile.TemporaryDirectory() as folder:
            source, output = Path(folder) / 'raw.wav', Path(folder) / 'tuned.wav'
            rate = 24000
            t = np.arange(rate) / rate
            sf.write(source, .15 * np.sin(2 * np.pi * 220 * t), rate, subtype='PCM_24')
            melody = [{'start_seconds': .15001, 'end_seconds': .45, 'midi': 59},
                      {'start_seconds': .65, 'end_seconds': .85001, 'midi': 60}]
            _, _, metadata = render_autotune(source, output, settings_for(
                'hard-step', key='C', scale='chromatic', overrides={'output_gain_db': 0}),
                melody=melody, intent='Retain the three unscored voiced passages')
            dry, _ = sf.read(source)
            wet, _ = sf.read(output)
            scored = ((t >= .15001) & (t < .45)) | ((t >= .65) & (t < .85001))
            np.testing.assert_array_equal(dry[~scored], wet[~scored])
            self.assertGreater(np.max(abs(dry[scored] - wet[scored])), .05)
            analysis = metadata['analysis']
            self.assertEqual(analysis['target_midi_notes'], [59, 60])
            self.assertLess(analysis['targeted_voiced_frames'], analysis['voiced_pitch_frames'])

    def test_inverted_stereo_remains_voiced_and_source_is_immutable(self):
        import numpy as np
        import soundfile as sf
        with tempfile.TemporaryDirectory() as folder:
            source, output = Path(folder) / 'raw.wav', Path(folder) / 'tuned.wav'
            t = np.arange(24000) / 24000
            voice = .15 * np.sin(2 * np.pi * 225 * t)
            sf.write(source, np.stack([voice, -voice], axis=1), 24000, subtype='FLOAT')
            original = source.read_bytes()
            _, _, metadata = render_autotune(source, output, settings_for(
                'hard-step', key='A', scale='chromatic'), intent='Regression pitch correction')
            self.assertGreater(metadata['analysis']['voiced_ratio'], .8)
            audio, rate = sf.read(output)
            self.assertEqual(audio.shape, (24000, 2))
            self.assertEqual(rate, 24000)
            self.assertEqual(source.read_bytes(), original)

    def test_unvoiced_noise_preserves_source_instead_of_vocoder_texture(self):
        import numpy as np
        import soundfile as sf
        with tempfile.TemporaryDirectory() as folder:
            source, output = Path(folder) / 'raw.wav', Path(folder) / 'tuned.wav'
            noise = np.random.default_rng(42).normal(0, .02, 24000)
            sf.write(source, noise, 24000, subtype='FLOAT')
            _, _, metadata = render_autotune(source, output, settings_for(
                'tight', key='C', scale='major', overrides={'output_gain_db': 0}),
                intent='Preserve unvoiced consonants')
            result, _ = sf.read(output)
            self.assertLess(metadata['analysis']['voiced_ratio'], .05)
            self.assertLess(np.mean((result-noise)**2), 1e-9)

    def test_unsupported_rate_and_nan_fail_without_output(self):
        import numpy as np
        import soundfile as sf
        with tempfile.TemporaryDirectory() as folder:
            for rate, samples in [(8000, np.zeros(8000)), (24000, np.full(24000, np.nan))]:
                source, output = Path(folder) / 'raw.wav', Path(folder) / 'tuned.wav'
                sf.write(source, samples, rate, subtype='FLOAT')
                with self.assertRaises(ValueError):
                    render_autotune(source, output, settings_for('tight', key='C', scale='major'),
                                    intent='Reject invalid source')
                self.assertFalse(output.exists())
