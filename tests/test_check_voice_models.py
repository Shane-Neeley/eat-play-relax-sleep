"""Hugging Face watchlist checks use fake Hub responses only."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts import check_voice_models as watch


class WatchTests(unittest.TestCase):
    def setUp(self):
        self.model = watch.MODELS[0]
        self.connection = self.enterContext(patch.object(watch, "HTTPSConnection"))
        self.conn = self.connection.return_value
        self.response = self.conn.getresponse.return_value
        self.response.status = 200

    def run_cli(self, *args):
        with redirect_stdout(StringIO()) as out:
            code = watch.main(args)
        return code, json.loads(out.getvalue())

    def test_fixed_anonymous_metadata_gets_only(self):
        self.response.read.side_effect = [
            json.dumps(
                {
                    "id": model,
                    "sha": "r1",
                    "cardData": {"license": "mit"},
                    "likes": 12,
                    "downloads": 0,
                    "siblings": ["ignored"],
                }
            ).encode()
            for model in watch.MODELS
        ]
        code, result = self.run_cli()
        self.assertEqual(code, 0)
        self.assertEqual(tuple(result["models"]), watch.MODELS)
        self.assertEqual(self.conn.close.call_count, len(watch.MODELS))
        for call, model in zip(self.conn.request.call_args_list, watch.MODELS):
            self.assertEqual(call.args, ("GET", f"/api/models/{model}?{watch.FIELDS}"))
            self.assertFalse(call.kwargs)
            self.assertEqual(
                result["models"][model],
                {
                    "revision": "r1",
                    "license": "mit",
                    "likes": 12,
                    "downloads": 0,
                    "last_modified": None,
                },
            )
        self.connection.assert_called_with("huggingface.co", timeout=12)
        self.assertNotIn("changes", result)

    def test_compare_is_local_and_ignores_popularity(self):
        first, second = watch.MODELS[:2]
        old = {
            "schema": watch.SCHEMA,
            "models": {
                first: {"license": "mit", "revision": "old"},
                second: {"license": None, "revision": "same", "likes": 2},
                "private/name": {"license": "local", "revision": "ignored"},
            },
        }
        self.response.read.side_effect = [
            json.dumps({"id": first, "sha": "new", "tags": ["license:apache-2.0"]}),
            json.dumps({"id": second, "sha": "same", "likes": 11}),
        ]
        with (
            TemporaryDirectory() as folder,
            patch.object(watch, "MODELS", (first, second)),
        ):
            path = Path(folder) / "local-only.json"
            path.write_text(json.dumps(old), encoding="utf-8")
            code, result = self.run_cli("--compare", str(path))
        self.assertEqual(code, 0)
        self.assertEqual(
            result["changes"],
            {
                first: {
                    "revision": {"before": "old", "after": "new"},
                    "license": {"before": "mit", "after": "apache-2.0"},
                }
            },
        )
        self.assertIsNone(result["models"][second]["license"])
        self.assertEqual(self.conn.request.call_count, 2)
        self.assertNotIn("private/name", str(self.conn.request.call_args_list))
        self.assertNotIn(folder, str(self.conn.request.call_args_list))

    def test_bad_snapshot_prevents_network(self):
        with TemporaryDirectory() as folder, redirect_stderr(StringIO()):
            path = Path(folder) / "snapshot.json"
            path.write_text('{"models":{}}', encoding="utf-8")
            with self.assertRaises(SystemExit) as error:
                watch.main(["--compare", str(path)])
        self.assertEqual(error.exception.code, 2)
        self.connection.assert_not_called()

    def test_partial_result_for_malformed_metadata_or_outage(self):
        first, second, third = watch.MODELS[:3]
        self.response.read.side_effect = [
            b'{"id":"wrong","sha":"r1"}',
            TimeoutError("timeout"),
            json.dumps({"id": third, "sha": "r2"}),
        ]
        with patch.object(watch, "MODELS", (first, second, third)):
            code, result = self.run_cli()
        self.assertEqual(code, 1)
        self.assertEqual(set(result["errors"]), {first, second})
        self.assertEqual(list(result["models"]), [third])
        self.assertEqual(self.conn.close.call_count, 3)

    def test_unlisted_id_and_redirect_are_never_followed(self):
        with self.assertRaises(ValueError):
            watch.fetch("private/name")
        self.connection.assert_not_called()
        self.response.status = 302
        with self.assertRaisesRegex(ValueError, "HTTP 302"):
            watch.fetch(self.model)
        self.conn.request.assert_called_once()
        self.response.read.assert_not_called()

    def test_rate_limit_stops_without_retry(self):
        self.response.status = 429
        code, result = self.run_cli()
        self.assertEqual(code, 1)
        self.assertEqual(result["errors"], {self.model: "HTTP 429"})
        self.conn.request.assert_called_once()
        self.response.read.assert_not_called()


if __name__ == "__main__":
    unittest.main()
