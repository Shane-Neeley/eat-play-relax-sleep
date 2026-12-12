#!/usr/bin/env python3
"""Read public Hugging Face metadata once and print a JSON snapshot.

Only the fixed model IDs below are queried. No credentials, recordings, weights
or local filenames are involved in the requests. A revision can be a card edit.
A license tag needs independent review and zero downloads can mean untracked.
"""

import argparse
from datetime import datetime, timezone
from http.client import HTTPSConnection, HTTPException
import json
from pathlib import Path

SCHEMA = "eprs.voice-models/v1"
MODELS = (
    "Soul-AILab/SoulX-Singer",
    "Plachta/Seed-VC",
    "spybyscript/scyllasband",
    "lj1995/VoiceConversionWebUI",
    "ASLP-lab/SemBridge",
    "ASLP-lab/YingMusic-Singer-Plus",
)
FIELDS = "expand=sha&expand=likes&expand=downloads&expand=lastModified&expand=cardData&expand=tags"


class RateLimit(HTTPException):
    """Stop the whole watchlist when the service limits requests."""


def fetch(model):
    if model not in MODELS:
        raise ValueError("model outside the public watchlist")
    # Direct HTTPS GET only. Do not follow redirects to files or use saved Hub tokens.
    conn = HTTPSConnection("huggingface.co", timeout=12)
    try:
        conn.request("GET", f"/api/models/{model}?{FIELDS}")
        response = conn.getresponse()
        if response.status == 429:
            raise RateLimit("HTTP 429")
        if response.status != 200:
            raise ValueError(f"HTTP {response.status}")
        data = json.loads(response.read(1_000_000))
    finally:
        conn.close()
    if not isinstance(data, dict) or data.get("id") != model or not data.get("sha"):
        raise ValueError("missing revision or unexpected model ID")
    card = data.get("cardData") or {}
    license_id = card.get("license") if isinstance(card, dict) else None
    if not license_id:
        tags = data.get("tags") or []
        if not isinstance(tags, list) or any(not isinstance(t, str) for t in tags):
            raise ValueError("invalid license metadata")
        licenses = [
            t.removeprefix("license:") for t in tags if t.startswith("license:")
        ]
        license_id = licenses[0] if len(licenses) == 1 else licenses or None
    return {
        "revision": data["sha"],
        "license": license_id,
        "likes": data.get("likes"),
        "downloads": data.get("downloads"),
        "last_modified": data.get("lastModified"),
    }


def baseline(path):
    """Only use complete snapshots so a failed query cannot erase a known revision."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if (
        not isinstance(data, dict)
        or data.get("schema") != SCHEMA
        or data.get("errors")
        or not isinstance(data.get("models"), dict)
    ):
        raise ValueError("expected a successful voice-model snapshot")
    models = data["models"]
    if not models or any(
        not isinstance(row, dict) or not row.get("revision") or "license" not in row
        for row in models.values()
    ):
        raise ValueError("invalid voice-model records")
    return models


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", type=Path, help="Previous local JSON snapshot")
    args = parser.parse_args(argv)
    try:
        previous = baseline(args.compare) if args.compare else {}
    except (OSError, ValueError) as exc:
        parser.error(f"cannot compare snapshot ({exc})")

    models, errors, changes = {}, {}, {}
    for model in MODELS:
        try:
            row = fetch(model)
        except (OSError, HTTPException, ValueError) as exc:
            errors[model] = str(exc)
            if isinstance(exc, RateLimit):
                break
            continue
        models[model] = row
        if model in previous:
            old = previous[model]
            diff = {
                key: {"before": old[key], "after": row[key]}
                for key in ("revision", "license")
                if old[key] != row[key]
            }
            if diff:
                changes[model] = diff

    result = {
        "schema": SCHEMA,
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "models": models,
        "errors": errors,
    }
    if args.compare:
        result["changes"] = changes
    print(json.dumps(result, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
