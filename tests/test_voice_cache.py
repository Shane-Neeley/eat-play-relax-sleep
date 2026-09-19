import tempfile
import unittest
from pathlib import Path

from eprs.voice_cache import PhraseCache, runtime_digest


class VoiceCacheTests(unittest.TestCase):
    def test_placement_reuses_but_acoustic_changes_invalidate(self):
        segment = {"time": [0, 1000], "index": "a", "duration": "1", "note_pitch": "48"}
        key = PhraseCache.key({"model": "a"}, segment, 42)
        self.assertEqual(key, PhraseCache.key({"model": "a"}, dict(segment, time=[1000, 2000], index="b"), 42))
        for identity, phrase, seed in [({"model": "b"}, segment, 42), ({"model": "a"}, dict(segment, note_pitch="49"), 42), ({"model": "a"}, segment, 43)]:
            self.assertNotEqual(key, PhraseCache.key(identity, phrase, seed))

    def test_local_patch_invalidates_runtime(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "infer.py").write_text("a")
            before = runtime_digest(root)
            (root / "infer.py").write_text("b")
            self.assertNotEqual(before, runtime_digest(root))

    def test_corrupt_audio_or_wrong_rate_is_a_miss(self):
        import numpy as np
        with tempfile.TemporaryDirectory() as directory:
            cache = PhraseCache(Path(directory))
            wave = np.linspace(-.1, .1, 1000, dtype=np.float32)
            self.assertIsNone(cache.read("absent", 24000))
            cache.write("test", wave, 24000)
            np.testing.assert_array_equal(cache.read("test", 24000), wave)
            self.assertIsNone(cache.read("test", 48000))
            (Path(directory) / "test.wav").write_bytes(b"damaged")
            self.assertIsNone(cache.read("test", 24000))
