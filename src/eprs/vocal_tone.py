"""File-only upper-mid control for isolated voices. Independent of pitch correction."""

from __future__ import annotations

import json
import math
from pathlib import Path

from .autotune import sha256

TONES = ("raw", "smooth", "radio")


def shape(samples, rate: int, tone: str):
    """Use a linked, time-varying band cut. Leave the fundamental and air alone."""
    import numpy as np
    from scipy.ndimage import uniform_filter1d
    from scipy.signal import butter, sosfiltfilt

    if tone not in TONES:
        raise ValueError("Unknown vocal tone")
    if not (
        16000 <= rate <= 96000
        and samples.ndim == 2
        and samples.shape[1] in (1, 2)
        and len(samples) >= rate // 10
        and np.isfinite(samples).all()
    ):
        raise ValueError(
            "Expected finite mono/stereo voice, at least 0.1 s at 16–96 kHz"
        )

    def band(x, lo, hi):
        return sosfiltfilt(
            butter(2, (lo, hi), btype="bandpass", fs=rate, output="sos"), x, axis=0
        )

    def power(x):
        return np.maximum(
            0, uniform_filter1d(np.mean(x * x, axis=1), round(rate * 0.045))
        )

    def ratio(mid, body):
        return 10 * np.log10((mid + 1e-12) / (body + 1e-12))

    body = power(band(samples, 140, 1100))
    edge = band(samples, 1550, 4850)
    upper = power(edge)
    # Reduce the bite of voiced syllables. Keep isolated consonants and gaps,
    # even if their upper/lower power ratio is very high.
    floor = max(1e-10, float(body.max()) * 0.001)
    active = body > floor
    if not np.any(active):
        raise ValueError("No measurable vocal body")
    gate = np.clip((body - floor) / (3 * floor), 0, 1)
    cut = np.zeros_like(gate)
    result = samples
    if tone == "smooth":
        cut = np.clip(0.80 * (ratio(upper, body) + 17), 0, 10) * gate
        cut = uniform_filter1d(cut, round(rate * 0.021))
        result = samples - edge * (1 - 10 ** (-cut[:, None] / 20))
    elif tone == "radio":
        result = band(samples, 300, 3300)
    before = ratio(upper, body)
    after = ratio(power(band(result, 1550, 4850)), power(band(result, 140, 1100)))
    report = {
        "upper_mid_to_body_db": round(float(np.median(before[active])), 2),
        "output_upper_mid_to_body_db": round(float(np.median(after[active])), 2),
        "peak_band_cut_db": round(float(cut.max()), 2),
        "input_peak": round(float(np.max(np.abs(samples))), 5),
        "output_peak": round(float(np.max(np.abs(result))), 5),
    }
    return result, report


def render_tone(source: Path, destination: Path, tone: str) -> dict:
    """Preserve source and output as separate lossless files, with hashes."""
    import numpy as np
    import soundfile as sf

    sidecar = destination.with_suffix(destination.suffix + ".json")
    if destination.suffix.lower() != ".wav":
        raise ValueError("Choose a new WAV destination")
    if any(p.exists() or p.is_symlink() for p in (destination, sidecar)):
        raise FileExistsError("Vocal output or receipt already exists")
    with sf.SoundFile(source) as f:
        rate = f.samplerate
        if not 16000 <= rate <= 96000 or f.channels > 2 or f.frames > 300 * rate:
            raise ValueError("Use a mono/stereo vocal up to five minutes at 16–96 kHz")
        samples = f.read(always_2d=True)
    result, stats = shape(samples, rate, tone)
    peak = float(np.max(np.abs(result)))
    if not math.isfinite(peak) or peak >= 1:
        raise ValueError("Output would clip. Lower the level on a working copy.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("xb") as stream:
        sf.write(stream, result, rate, format="WAV", subtype="PCM_24")
    report = {
        "schema": "eprs.vocal-tone/v1",
        "tone": tone,
        "source_sha256": sha256(source),
        "output_sha256": sha256(destination),
        "frames": len(result),
        "sample_rate": rate,
        "analysis": stats,
        "review": "Compare level-matched consonants and held vowels in context. Ratios do not measure quality.",
    }
    with sidecar.open("x") as f:
        json.dump(report, f, indent=2, allow_nan=False)
    return report
