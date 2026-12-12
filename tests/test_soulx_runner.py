"""Use a fake inference backend and temporary tones. No private reference or GPU."""
from importlib.util import find_spec
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from scripts import render_soulx


@unittest.skipUnless(find_spec("numpy") and find_spec("soundfile"), "optional audio environment")
class SingingRunnerTests(unittest.TestCase):
    def test_cache_uses_verified_inputs_and_skips_prompt_processing_on_hit(self):
        import numpy as np
        import soundfile as sf

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            checkpoint = root / "model.pt"
            checkpoint.write_bytes(b"checkpoint")
            (root / "config").write_text("fixture")
            phrase = {"time": [0, 1000], "text": "oh <SP>", "duration": "0.6 0.4",
                      "phoneme": "en_OW1 <SP>", "note_pitch": "52 0", "note_type": "2 1"}
            (root / "score.json").write_text(json.dumps([phrase]))
            sf.write(root / "ref.wav", np.zeros(24000), 24000)
            cache = root / "cache"
            args = ["render_soulx", "--consent", "--runtime", str(root), "--model", str(checkpoint),
                    "--config", str(root / "config"), "--reference", str(root / "ref.wav"),
                    "--score", str(root / "score.json"), "--reference-score", str(root / "score.json"),
                    "--phrase-cache", str(cache)]
            torch = MagicMock(__version__="fixture")
            config = SimpleNamespace(audio=SimpleNamespace(sample_rate=24000, hop_size=480),
                                     infer=SimpleNamespace(cfg=3))
            model = MagicMock()
            model.infer.return_value.squeeze.return_value.cpu.return_value.numpy.return_value = np.ones(24000) * .1
            loader = MagicMock(return_value=model)
            processor = MagicMock()
            modules = {
                "torch": torch,
                "cli.inference": SimpleNamespace(build_model=loader),
                "soulxsinger.utils.data_processor": SimpleNamespace(DataProcessor=processor),
                "soulxsinger.utils.file_utils": SimpleNamespace(load_config=lambda _: config),
            }

            def run(folder):
                with patch.dict(sys.modules, modules), patch.object(sys, "path", sys.path.copy()), \
                     patch.object(sys, "argv", args + ["--output", str(root / folder)]):
                    render_soulx.main()

            loader.side_effect = lambda *_: (checkpoint.write_bytes(b"replacement model"), model)[1]
            with self.assertRaisesRegex(RuntimeError, "Input changed"):
                run("stale")
            self.assertFalse((root / "stale/manifest.json").exists())
            self.assertEqual(list(cache.iterdir()), [])
            loader.side_effect = None
            run("fresh")
            loader.reset_mock()
            processor.reset_mock()
            run("hit")
            loader.assert_not_called()
            processor.assert_not_called()
            result = json.loads((root / "hit/manifest.json").read_text())
            self.assertEqual(result["model_sha256"], render_soulx.runtime_digest(checkpoint))
            self.assertTrue(result["timing"]["phrases"][0]["cache_hit"])
