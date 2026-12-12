"""Measure a local, consented solo vocal against target notes without playback."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from statistics import quantiles
from typing import Protocol, Sequence, cast

from .autotune import PRESETS, sha256
from .singing_score import validate_score
from .vocal_prompt import hz_to_midi

FRAME_MS = 10


def pitch_summary(pitches_hz: Sequence[float], targets: Sequence[int]) -> dict:
    """Describe observed pitch, keeping unvoiced gaps between runs intact."""
    if any(type(note) is not int or not 0 <= note <= 127 for note in targets):
        raise ValueError("Targets must be integer MIDI notes from 0 to 127")
    voiced = [hz for hz in pitches_hz if hz > 0 and math.isfinite(hz)]
    if len(voiced) < 2:
        raise ValueError("Too few voiced frames to estimate reference pitch")
    deciles = quantiles(voiced, n=10, method="inclusive")
    midi = [
        hz_to_midi(hz) if hz > 0 and math.isfinite(hz) else None
        for hz in pitches_hz
    ]
    coverage = []
    for note in sorted(set(targets)):
        count = longest = run = 0
        start = None
        for index, value in enumerate(midi):
            if value is None or abs(value - note) > 1:
                run = 0
                continue
            count += 1
            run += 1
            if run > longest:
                longest = run
                start = (index + 1 - run) * FRAME_MS
        coverage.append({
            "midi": note,
            "total_ms": count * FRAME_MS,
            "longest_run_ms": longest * FRAME_MS,
            "run_start_ms": start,
        })
    return {
        "voiced_ratio": round(len(voiced) / len(pitches_hz), 4),
        "pitch_hz": {f"p{n}": round(deciles[n // 10 - 1], 2) for n in (10, 50, 90)},
        "within_one_semitone": coverage,
    }


def score_notes(score: list[dict]) -> list[int]:
    """Derive melody targets without including rests or exporting the lyrics."""
    validate_score(score)
    return sorted({int(p) for phrase in score for p in phrase["note_pitch"].split() if int(p)})


class _WorldPitch(Protocol):
    """Methods exported by the compiled PyWorld extension."""

    def dio(self, signal, rate: int, *, frame_period: float, f0_floor: float, f0_ceil: float) -> tuple: ...
    def stonemask(self, signal, f0, times, rate: int): ...


def pitch_track(signal, rate: int):
    """Use one frame grid and estimator for prompt selection and preparation."""
    import pyworld

    settings = PRESETS["transparent"]
    world = cast(_WorldPitch, pyworld)
    f0, times = world.dio(
        signal, rate, frame_period=FRAME_MS,
        f0_floor=settings.f0_floor_hz, f0_ceil=settings.f0_ceil_hz,
    )
    return world.stonemask(signal, f0, times, rate), times


def analyze_reference(path: Path, targets: Sequence[int]) -> dict:
    """Read a bounded recording once for analysis, retaining no raw samples."""
    try:
        import numpy as np
        import pyworld
        import soundfile as sf
    except ImportError as exc:
        raise RuntimeError("Use the voice-processing environment described in docs/VOCALS.md") from exc

    if not path.is_file():
        raise ValueError("Expected a local audio file")
    with sf.SoundFile(path) as source:
        rate = source.samplerate
        if source.channels not in (1, 2) or not 16000 <= rate <= 96000:
            raise ValueError("Use a mono or stereo vocal at 16–96 kHz")
        if not 0.25 <= source.frames / rate <= 300:
            raise ValueError("Select between 0.25 and 300 seconds of solo voice")
        samples = source.read(dtype="float64", always_2d=True)
    if not np.isfinite(samples).all():
        raise ValueError("Recording contains non-finite samples")
    # Match autotune's channel selection. A stereo average can cancel the voice.
    channel = int(np.argmax(np.mean(samples**2, axis=0)))
    signal = np.ascontiguousarray(samples[:, channel])
    refined, times = pitch_track(signal, rate)
    summary = pitch_summary(refined[times < len(signal) / rate].tolist(), targets)
    return {
        "schema": "eprs.voice-reference/v1",
        "sha256": sha256(path),
        "sample_rate": rate,
        "analysis_channel": channel,
        "duration_seconds": round(len(signal) / rate, 4),
        "rms_dbfs": round(10 * math.log10(float(np.mean(signal**2))), 2),
        "peak_dbfs": round(20 * math.log10(float(np.max(np.abs(signal)))), 2),
        "pitch_method": f"PyWorld {pyworld.__version__} DIO + StoneMask",
        "frame_ms": FRAME_MS,
        **summary,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Private solo vocal WAV or FLAC")
    parser.add_argument("--consent", action="store_true", required=True,
                        help="Confirm permission to analyze this recording locally")
    targets = parser.add_mutually_exclusive_group()
    targets.add_argument("--target-midi", nargs="+", type=int, default=[],
                         help="Melody notes to check for sustained pitch coverage")
    targets.add_argument("--score", type=Path, help="Read target notes from a SoulX score")
    args = parser.parse_args(argv)
    if args.score:
        try:
            args.target_midi = score_notes(json.loads(args.score.read_text(encoding="utf-8")))
        except (AttributeError, KeyError, OSError, TypeError, ValueError):
            parser.error("Provide a readable, valid SoulX score")
    try:
        report = analyze_reference(args.source, args.target_midi)
    except (ValueError, RuntimeError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
