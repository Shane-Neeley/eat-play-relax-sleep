#!/usr/bin/env python3
"""Build the Fort Rock Media sonic logo from one recording of the five syllables.

Example: python jingle.py --voice my-take.wav --cuts .10 .36 .59 .76 .87 1.11 --out my-render
The six cut times locate Fort | Rock | Me | di | a in the supplied recording.
"""

from __future__ import annotations

import argparse
from fractions import Fraction
from pathlib import Path
import sys
import tempfile

import numpy as np
import soundfile as sf
from scipy.signal import butter, resample_poly, sosfilt

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "scripts"))
from eprs.autotune import render_autotune, settings_for  # noqa: E402
from note_aware_melody import run_rubberband  # noqa: E402

RATE = 48_000
INTRO = 4.0
TAG = 2.30
# MIDI, start in seconds, sung duration. The back half sings what the tines played.
MELODY = [
    (50, 0.035, 0.355),
    (57, 0.470, 0.370),
    (52, 0.905, 0.330),
    (53, 1.235, 0.195),
    (50, 1.430, 0.580),
]


def hz(note):
    return 440 * 2 ** ((note - 69) / 12)


def fade(signal, samples):
    samples = min(samples, len(signal) // 2)
    if samples:
        signal[:samples] *= np.linspace(0, 1, samples)
        signal[-samples:] *= np.linspace(1, 0, samples)
    return signal


def place(stereo, signal, start, level, pan=0):
    pos = round(start * RATE)
    length = min(len(signal), len(stereo) - pos)
    if length <= 0:
        return
    angle = np.pi * (pan + 1) / 4
    stereo[pos : pos + length] += (signal[:length] * level)[:, None] * [
        np.cos(angle),
        np.sin(angle),
    ]


def keys(note, duration, brightness=1):
    """A damped tine with the brief knock of the hammer at the attack."""
    t = np.arange(round(duration * RATE)) / RATE
    phase = 2 * np.pi * hz(note) * t
    partial = np.sin(phase + 0.18 * np.sin(phase * 2.002) * np.exp(-6 * t))
    partial += brightness * (
        0.38 * np.sin(2.001 * phase) * np.exp(-5 * t)
        + 0.24 * np.sin(3.975 * phase) * np.exp(-11 * t)
        + 0.12 * np.sin(6.02 * phase) * np.exp(-23 * t)
    )
    envelope = (1 - np.exp(-310 * t)) * np.exp(-3.9 * t)
    return fade(partial * envelope, round(0.004 * RATE))


def bass(note, duration):
    t = np.arange(round(duration * RATE)) / RATE
    phase = 2 * np.pi * hz(note) * t + 0.8 * (1 - np.exp(-70 * t))
    env = (
        (1 - np.exp(-150 * t)) * np.exp(-2.8 * t) * np.minimum(1, (duration - t) / 0.07)
    )
    return env * (np.sin(phase) + 0.27 * np.sin(2 * phase) + 0.10 * np.sin(3 * phase))


def kick():
    t = np.arange(round(0.26 * RATE)) / RATE
    phase = 2 * np.pi * (46 * t + 1.45 * (1 - np.exp(-36 * t)))
    return fade((np.sin(phase) + 0.12 * np.sin(2 * phase)) * np.exp(-17 * t), 95)


def rim(rng):
    t = np.arange(round(0.11 * RATE)) / RATE
    noise = sosfilt(
        butter(2, [1600, 7200], btype="bandpass", fs=RATE, output="sos"),
        rng.normal(size=len(t)),
    )
    tone = 0.55 * np.sin(2 * np.pi * 760 * t) * np.exp(-80 * t) + 0.22 * np.sin(
        2 * np.pi * 1142 * t
    ) * np.exp(-64 * t)
    return fade(tone + 0.18 * noise * np.exp(-50 * t), 35)


def dry_bed(duration, tag):
    stereo = np.zeros((round(duration * RATE), 2))
    rng = np.random.default_rng(421)
    # The longer version opens with a two-bar call, answered by the voice in the tag.
    if tag:
        motif = [
            (0.035, 62, 0.16, -0.22),
            (0.47, 69, 0.13, 0.22),
            (0.905, 64, 0.11, -0.16),
            (1.235, 65, 0.10, 0.17),
            (1.43, 62, 0.19, -0.04),
        ]
        low = [(0.035, 38, 0.45), (0.89, 33, 0.34), (1.43, 38, 0.75)]
        feet = [(0.035, 0.24), (0.96, 0.14), (1.43, 0.24)]
        hands = [(0.49, 0.15), (1.247, 0.10)]
    else:
        motif = [
            (0.035, 62, 0.38, -0.17),
            (0.47, 69, 0.36, 0.16),
            (0.905, 64, 0.31, -0.18),
            (1.235, 65, 0.32, 0.19),
            (1.43, 62, 0.38, -0.08),
            (2.125, 57, 0.20, -0.26),
            (2.38, 62, 0.29, 0.13),
            (2.87, 65, 0.29, -0.18),
            (3.14, 64, 0.22, 0.13),
            (3.42, 57, 0.21, -0.18),
        ]
        low = [
            (0.035, 38, 0.75),
            (0.89, 33, 0.34),
            (1.43, 38, 0.48),
            (2.035, 34, 0.68),
            (2.87, 36, 0.45),
            (3.41, 33, 0.38),
        ]
        feet = [
            (0.035, 0.31),
            (0.90, 0.19),
            (1.43, 0.29),
            (2.04, 0.30),
            (2.79, 0.16),
            (3.42, 0.22),
        ]
        hands = [(0.502, 0.23), (1.507, 0.21), (2.505, 0.23), (3.505, 0.21)]
    for start, note, level, pan in motif:
        bell = keys(note, 0.82)
        place(stereo, bell, start, level, pan)
        place(stereo, bell, start + 0.097, level * 0.13, -pan - 0.12)
        place(stereo, bell, start + 0.183, level * 0.065, pan + 0.18)
    for start, note, length in low:
        place(stereo, bass(note, length), start, 0.35 if tag else 0.38)
    for start, level in feet:
        place(stereo, kick(), start, level)
    for start, level in hands:
        place(stereo, rim(rng), start, level, 0.12)
    for start, chord, volume in (
        [(1.43, [53, 57, 64], 0.055)]
        if tag
        else [(0.035, [53, 57, 64], 0.10), (2.035, [53, 57, 62], 0.085)]
    ):
        for i, note in enumerate(chord):
            place(
                stereo, keys(note, 1.05, 0.4), start + i * 0.012, volume, (i - 1) * 0.44
            )
    stereo[-round(0.08 * RATE) :] *= np.linspace(1, 0, round(0.08 * RATE))[:, None]
    return stereo


def arrange_voice(source, cuts, output):
    samples, rate = sf.read(source, always_2d=True)
    if samples.shape[1] != 1:
        raise ValueError("Supply a solo mono voice recording.")
    if (
        len(cuts) != 6
        or not all(np.isfinite(cuts))
        or cuts[0] < 0
        or cuts[-1] > len(samples) / rate
    ):
        raise ValueError("The six syllable boundaries must be inside the recording.")
    if min(np.diff(cuts)) < 0.035:
        raise ValueError("Each source syllable must last at least 35 ms.")
    ratio = Fraction(24000, rate)
    audio = resample_poly(samples[:, 0], ratio.numerator, ratio.denominator)
    if np.max(np.abs(audio)) < 0.001:
        raise ValueError("The supplied recording is silent.")
    arranged = np.zeros(round(TAG * 24_000))
    with tempfile.TemporaryDirectory(prefix="eprs-jingle-") as td:
        work = Path(td)
        for i, (_, start, duration) in enumerate(MELODY):
            interval = audio[round(cuts[i] * 24000) : round(cuts[i + 1] * 24000)].copy()
            interval = fade(interval, 32)
            sf.write(work / "syllable.wav", interval, 24_000, subtype="PCM_24")
            run_rubberband(
                work / "syllable.wav", work / "on-grid.wav", shift=0, duration=duration
            )
            stretched, _ = sf.read(work / "on-grid.wav")
            length = min(len(stretched), round(duration * 24_000))
            pos = round(start * 24_000)
            arranged[pos : pos + length] += fade(stretched[:length], 65)
    # Leave synthesis headroom, retaining the relative levels within the performance.
    arranged *= 0.68 / max(np.max(np.abs(arranged)), 1e-8)
    dry = output / "rhythmic-voice.wav"
    sf.write(dry, arranged, 24_000, subtype="PCM_24")
    notes = [
        dict(start_seconds=start, end_seconds=round(start + hold, 6), midi=note)
        for note, start, hold in MELODY
    ]
    settings = settings_for(
        "tight",
        key="D",
        scale="natural-minor",
        overrides={
            "wet": 1.0,
            "retune_ms": 12.0,
            "correction_strength": 0.97,
            "output_gain_db": -5.0,
            "f0_floor_hz": 55.0,
        },
    )
    wet, _, report = render_autotune(
        dry,
        output / "tuned-voice.wav",
        settings,
        melody=notes,
        intent="Sing the five syllables of the logo on D3, A3, E3, F3 and D3.",
    )
    if report["analysis"]["voiced_ratio"] < 0.16:
        raise ValueError(
            "Too few voiced frames for this melody; check the source and cut times."
        )
    voice, _ = sf.read(wet)
    return resample_poly(voice, 2, 1)


def mix(voice):
    tag = dry_bed(TAG, True)
    # A short, dark room keeps the five syllables clear when heard from phone speakers.
    voice = sosfilt(butter(2, 72, "highpass", fs=RATE, output="sos"), voice)
    rms = np.sqrt(np.mean(voice[voice**2 > np.max(voice**2) * 0.006] ** 2))
    voice = 0.57 * np.tanh(voice * (0.29 / max(rms, 0.001)) / 0.57)
    place(tag, voice, 0, 1.06)
    dark = sosfilt(butter(2, 4200, "lowpass", fs=RATE, output="sos"), voice)
    for delay, gain, pan in (
        (0.029, 0.092, -0.55),
        (0.043, 0.079, 0.60),
        (0.087, 0.049, -0.46),
        (0.139, 0.042, 0.48),
    ):
        place(tag, dark, delay, gain, pan)
    full = np.vstack((dry_bed(INTRO, False), tag))
    full[-round(0.090 * RATE) :] *= np.linspace(1, 0, round(0.090 * RATE))[:, None]
    full = 1.08 * np.tanh(full / 1.08)
    full *= 0.85 / max(np.max(np.abs(full)), 1e-8)
    return full, full[round(INTRO * RATE) :]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--voice", required=True, type=Path)
    cli.add_argument("--cuts", required=True, type=float, nargs=6, metavar="SECONDS")
    cli.add_argument(
        "--out", required=True, type=Path, help="New local render directory"
    )
    args = cli.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    try:
        performance = arrange_voice(args.voice, args.cuts, args.out)
        full, tag = mix(performance)
        sf.write(args.out / "fort-rock-media.wav", full, RATE, subtype="PCM_24")
        sf.write(args.out / "film-signature.wav", tag, RATE, subtype="PCM_24")
    except BaseException:
        for name in (
            "rhythmic-voice.wav",
            "tuned-voice.wav",
            "tuned-voice.wav.json",
            "fort-rock-media.wav",
            "film-signature.wav",
        ):
            (args.out / name).unlink(missing_ok=True)
        args.out.rmdir()
        raise


if __name__ == "__main__":
    main()
