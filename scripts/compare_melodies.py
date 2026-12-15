#!/usr/bin/env python3
"""Find short passages worth auditioning in monophonic lead stems, offline.

Use the voice-processing environment. No models, network access or playback.
The result uses input indices and hashes, never paths or private reference audio.
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
from itertools import combinations, groupby
import json
import math
from pathlib import Path
from statistics import median
import subprocess


def phrases(track: list[float | None]) -> list[list[tuple[int, int]]]:
    """Reduce 10 ms MIDI estimates to (start frame, pitch) runs.

    A short median window smooths vibrato. Ignore runs under 80 ms and
    consolidate a note split by a consonant. Never match across a long rest.
    """
    smoothed = []
    for i in range(len(track)):
        nearby = [x for x in track[max(0, i - 4) : i + 5] if x is not None]
        smoothed.append(round(median(nearby)) if len(nearby) >= 5 else None)
    lines: list[list[tuple[int, int]]] = []
    start = last = 0
    for pitch, run in groupby(smoothed):
        stop = start + sum(1 for _ in run)
        if pitch is not None and stop - start >= 8:
            if not lines or start - last >= 35:
                lines.append([])
            if not lines[-1] or lines[-1][-1][1] != pitch:
                lines[-1].append((start, pitch))
            last = stop
        start = stop
    return lines


def describe(lines):
    steps = [b - a for line in lines for (_, a), (_, b) in zip(line, line[1:])]
    endings = [line[-1][1] - line[-2][1] for line in lines if len(line) >= 3]
    return {
        "pitch_changes": len(steps),
        "interval_counts": dict(sorted(Counter(steps).items())),
        "small_steps": sum(abs(n) <= 2 for n in steps),
        "phrases_with_three_pitches": len(endings),
        "descending_last_steps": sum(n < 0 for n in endings),
    }


def motifs(lines, length):
    """Index relative intervals, keeping one time per distinct motif per take."""
    result = {}
    for line in lines:
        for offset in range(len(line) - length + 1):
            notes = line[offset : offset + length]
            intervals = tuple(b - a for (_, a), (_, b) in zip(notes, notes[1:]))
            result.setdefault(intervals, [t / 100 for t, _ in notes])
    return result


def compare(takes):
    """Longest shared pitch movement of four or more notes, ignoring rhythm and key."""
    lengths = [max(map(len, lines), default=0) for lines in takes]
    matches = []
    for i, j in combinations(range(len(takes)), 2):
        low, high = 4, min(lengths[i], lengths[j])
        best = None
        # A shared passage always has a shared prefix. Search by length.
        while low <= high:
            size = (low + high) // 2
            a, b = motifs(takes[i], size), motifs(takes[j], size)
            common = a.keys() & b.keys()
            if common:
                key = min(common, key=lambda k: (a[k], b[k]))
                best = {
                    "inputs": [i, j],
                    "notes": size,
                    "steps": list(key),
                    "onsets_s": [a[key], b[key]],
                }
                low = size + 1
            else:
                high = size - 1
        if best:
            matches.append(best)
    return sorted(matches, key=lambda m: -m["notes"])


def score_habits(rows):
    """Describe scored lines, irrespective of repeats or edits during arrangement."""
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected a nonempty list of scored phrases")
    first, last, pauses = [], [], []
    for row in rows:
        pitches = [int(p) for p in row["note_pitch"].split()]
        if not pitches or any(p < 0 or p > 127 for p in pitches):
            raise ValueError("Expected MIDI numbers with 0 for rests")
        notes = [n for n in pitches if n]
        if len(notes) < 2:
            continue
        first.append(notes[1] - notes[0])
        last.append(notes[-1] - notes[-2])
        # Consecutive rest symbols are one gap. Exclude leading and trailing silence.
        pauses.append(sum(1 for sounding, _ in groupby(pitches, bool) if sounding) - 1)
    return {
        "rows": len(rows),
        "lines_with_two_or_more_notes": len(first),
        "rising_first": sum(x > 0 for x in first),
        "falling_last": sum(x < 0 for x in last),
        "one_internal_pause": pauses.count(1),
        "internal_pause_counts": dict(sorted(Counter(pauses).items())),
    }


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def analyze(path):
    import numpy as np
    import pyworld

    raw = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-nostdin",
            "-protocol_whitelist",
            "file",
            "-i",
            str(path.resolve()),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-f",
            "f64le",
            "-",
        ],
        timeout=90,
    )
    samples = np.frombuffer(raw, dtype="<f8").copy()
    if len(samples) < 16000 or not np.isfinite(samples).all() or not samples.any():
        raise ValueError("Expected at least a second of finite, non-silent lead audio")
    f0, t = pyworld.dio(samples, 16000, f0_floor=65, f0_ceil=650, frame_period=10)
    pitch = pyworld.stonemask(samples, f0, t, 16000)
    track = [69 + 12 * math.log2(f / 440) if 65 <= f <= 650 else None for f in pitch]
    lines = phrases(track)
    if not lines:
        raise ValueError("No stable pitched notes detected in lead")
    return lines, {
        "sha256": digest(path),
        "seconds": round(len(samples) / 16000, 3),
        "voiced_seconds": sum(n is not None for n in track) / 100,
        **describe(lines),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--scores",
        action="store_true",
        help="Inspect phrasing in score JSON files instead of pitch in audio",
    )
    parser.add_argument("files", type=Path, nargs="+")
    args = parser.parse_args()
    if args.scores:
        inputs = [
            {
                "sha256": digest(p),
                **score_habits(json.loads(p.read_text(encoding="utf-8"))),
            }
            for p in args.files
        ]
        totals = {
            k: sum(item[k] for item in inputs)
            for k in (
                "lines_with_two_or_more_notes",
                "rising_first",
                "falling_last",
                "one_internal_pause",
            )
        }
        print(
            json.dumps(
                {
                    "schema": "eprs.score-phrasing/v1",
                    "inputs": inputs,
                    "totals": totals,
                    "limits": "Scored rows only. Check actual edits and delivery by ear.",
                },
                indent=2,
            )
        )
        return
    if len(args.files) < 2:
        parser.error("Supply at least two monophonic lead files.")
    takes, info = zip(*(analyze(path) for path in args.files))
    print(
        json.dumps(
            {
                "schema": "eprs.melody-comparison/v1",
                "inputs": info,
                "matches": compare(takes),
                "limits": "Estimated stable sung pitches. Adjacent repeated notes collapse. "
                "Check the reported times by ear. Shared steps can occur by chance. "
                "No match cannot rule out similar tunes, phrasing, harmony or groove.",
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
