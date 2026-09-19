"""Capture a sequential JEV probability trace for the 120-second rate experiment.

Rates are positions on the playback timeline, not measured HTTP throughput.
No fallback is passed off as a provider decision; failed captures stop and resume
from their immutable completed prefix on an explicit subsequent invocation.
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
import math
from pathlib import Path
import random
import time

from eprs.jev import JevClient, load_api_key

RATES = (1, 2, 4, 8, 16)
BED_GAINS = (0.85, 0.65, 0.45, 0.22, 0.0)
SEED = 9192026
OPTIONS = {
    "gesture": {
        "pluck": "a short clear melodic question",
        "answer": "a mellow lower-register response",
        "bass": "a rounded low anchor",
        "spark": "a tiny high glass ornament",
        "brush": "a quiet percussive breath",
        "sustain": "a warm long harmonic color",
        "space": "let previous notes ring; start no new note",
    },
    "note": {
        n: d
        for n, d in zip(
            ("D", "E", "F", "G", "A", "B", "C"),
            (
                "home/root",
                "open ninth",
                "minor warmth",
                "suspension",
                "stable fifth",
                "dorian brightness",
                "soft seventh",
            ),
        )
    },
    "transition": {
        "continue": "develop the current phrase",
        "lift": "begin or continue an opening transition",
        "release": "start reducing tension and density",
        "resolve": "settle a phrase toward the tonic",
    },
    "motion": {
        "orbit": "gently orbit around the current visual form",
        "rise": "bend the ribbon upward",
        "fold": "fold the ribbon inward",
        "open": "open a wide flowing curve",
    },
}
QUESTIONS = {
    key: {"type": "choice", "criteria": values, "instructions": instruction}
    for key, values, instruction in (
        (
            "gesture",
            OPTIONS["gesture"],
            "Improvise an engaging ongoing song: predict the best next instrument gesture. Play melodic questions and answers, maintain a bass pulse, and explore high spark ornaments. Use active notes and time since last sound: space is useful only when something is ringing. If silence exceeds 0.3 seconds, strongly favor a new note. Keep changing gestures; faster rates invite finer melodic runs and interlocking rhythms. Do not end the song early.",
        ),
        (
            "note",
            OPTIONS["note"],
            "Predict the next pitch class for an original D-dorian phrase. Develop the D A E F motif, answer recent intervals, return home near phrase endings. Use the song clock and remaining time.",
        ),
        (
            "transition",
            OPTIONS["transition"],
            "Conduct this evolving phrase: continue and lift should dominate while developing music. Release only after a build; resolve briefly at phrase boundaries then begin a new idea. A higher chapter rate invites exploration. Do not repeatedly resolve or remain in release. Begin the final resolution only after song-second 116. Use previous transitions and silence age.",
        ),
        (
            "motion",
            OPTIONS["motion"],
            "Predict the next direction of one elegant luminous ribbon responding to this musical state. Develop the previous shape with gentle continuity. No flashes or cuts.",
        ),
    )
}


def schedule():
    return [
        dict(index=i, time=24 * chapter + tick / hz, hz=hz, chapter=chapter)
        for i, (chapter, hz, tick) in enumerate(
            (c, h, t) for c, h in enumerate(RATES) for t in range(24 * h)
        )
    ]


def sample(answer, options, rng):
    probabilities = answer.get("probabilities", {})
    weights = [probabilities.get(key, 0) for key in options]
    if (
        any(
            not isinstance(v, (float, int)) or not math.isfinite(v) or v < 0
            for v in weights
        )
        or sum(weights) <= 0
    ):
        raise ValueError("Provider omitted a valid probability distribution")
    # Fixed temperature across chapters: rate and bed gain are the experimental axes.
    weights = [v ** (1 / 1.35) for v in weights]
    return rng.choices(list(options), weights=weights, k=1)[0]


def make_state(slot, previous):
    now = slot["time"]
    recent = previous[-12:]
    elapsed_phrase = now % 8
    transitions = [r for r in previous if r["selected"]["transition"] != "continue"]
    sounding = [r for r in previous if r["selected"]["gesture"] != "space"]
    return {
        "piece": "Let the Current Choose; original instrumental; D dorian; motif D A E F",
        "clock": {
            "song_seconds": round(now, 4),
            "remaining_seconds": round(120 - now, 4),
            "tempo": 120,
            "bar": int(now / 2) + 1,
            "beat": round((now * 2) % 4 + 1, 3),
            "phrase_seconds": round(elapsed_phrase, 4),
            "phrase_remaining": round(8 - elapsed_phrase, 4),
            "decisions_per_song_second": slot["hz"],
        },
        "authored_bed_gain": BED_GAINS[slot["chapter"]],
        "recent": [{"ago": round(now - r["time"], 3), **r["selected"]} for r in recent],
        "seconds_since_audible_event": round(now - sounding[-1]["time"], 4)
        if sounding
        else 99,
        "active_notes": [
            {
                "gesture": r["selected"]["gesture"],
                "note": r["selected"]["note"],
                "remaining_seconds": round(event_duration(r) - (now - r["time"]), 3),
            }
            for r in sounding[-32:]
            if now - r["time"] < event_duration(r)
        ],
        "last_transition": (
            {
                "kind": transitions[-1]["selected"]["transition"],
                "seconds_ago": round(now - transitions[-1]["time"], 3),
            }
            if transitions
            else None
        ),
        "boundary": "Symbolic state, no audio. Local renderer enforces D dorian and gain limits. Make an engaging evolving instrumental with variation and flow; avoid long empty passages.",
    }


def event_duration(row):
    s = row["selected"]
    duration = {
        "pluck": 0.65,
        "answer": 0.85,
        "bass": 0.4,
        "spark": 0.3,
        "brush": 0.12,
        "sustain": 1.7,
        "space": 0,
    }[s["gesture"]]
    duration *= {"continue": 1, "lift": 0.9, "release": 1.15, "resolve": 1.3}[
        s["transition"]
    ]
    return duration * (0.7 if row["hz"] >= 8 else 1)


def capture(song, key_file, limit=None, trace_name="jev-ramp-trace.jsonl"):
    dest = song / "notes" / trace_name
    previous = (
        [json.loads(line) for line in dest.read_text().splitlines()]
        if dest.exists()
        else []
    )
    slots = schedule()
    for i, row in enumerate(previous):
        if any(row[k] != slots[i][k] for k in ("index", "time", "hz", "chapter")):
            raise ValueError("Stored trace does not match schedule")
    key, _ = load_api_key(key_file)
    client = JevClient(key)
    finish = min(len(slots), limit or len(slots))
    with dest.open("a") as output:
        for slot in slots[len(previous) : finish]:
            state = make_state(slot, previous)
            started = time.monotonic()
            response = client.system_one(state, QUESTIONS)
            elapsed = time.monotonic() - started
            rng = random.Random(SEED + slot["index"])
            selected = {
                name: sample(response["answers"][name], options, rng)
                for name, options in OPTIONS.items()
            }
            row = {
                **slot,
                "state": state,
                "response": response,
                "selected": selected,
                "request_seconds": elapsed,
                "sampling_temperature": 1.35,
            }
            output.write(json.dumps(row) + "\n")
            output.flush()
            previous.append(row)
            if len(previous) % 24 == 0 or len(previous) == finish:
                print(
                    json.dumps(
                        {
                            "captured": len(previous),
                            "total": len(slots),
                            "hz": slot["hz"],
                            "last_request_seconds": round(elapsed, 3),
                        }
                    ),
                    flush=True,
                )
    if len(previous) == len(slots):
        summary = []
        for c, hz in enumerate(RATES):
            rows = [r for r in previous if r["chapter"] == c]
            counts = Counter(r["selected"]["gesture"] for r in rows)
            entropy = -sum(
                (n / len(rows)) * math.log2(n / len(rows)) for n in counts.values()
            )
            summary.append(
                {
                    "hz": hz,
                    "decisions": len(rows),
                    "bed_gain": BED_GAINS[c],
                    "gestures": dict(counts),
                    "gesture_entropy_bits": entropy,
                    "median_request_seconds": sorted(
                        r["request_seconds"] for r in rows
                    )[len(rows) // 2],
                }
            )
        dest.with_suffix(".summary.json").write_text(
            json.dumps(
                {
                    "chapters": summary,
                    "actual_provider_calls": len(previous),
                    "playback_duration_seconds": 120,
                    "seed": SEED,
                    "boundary": "Sequential API capture replayed at musical rates; not a live throughput benchmark. Probability sampling is local; distributions are real JEV outputs.",
                },
                indent=2,
            )
            + "\n"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("song", type=Path)
    parser.add_argument("--key-file", type=Path)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--trace-name", default="jev-ramp-trace.jsonl")
    args = parser.parse_args()
    capture(args.song, args.key_file, args.limit, args.trace_name)
