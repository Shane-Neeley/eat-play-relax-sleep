"""Three short original scores. Supply a plan and a new folder. Optional mono voice."""

import argparse
import json
from pathlib import Path
import wave

import numpy as np

RATE = 48000
TAU = 2 * np.pi


def write(path, a):
    with path.open("xb") as f, wave.open(f, "wb") as w:
        w.setparams((1, 2, RATE, 0, "NONE", ""))
        w.writeframes((np.clip(a, -1, 1) * 32767).astype("<i2").tobytes())


def score(topic, lengths, out, voice=None, sketch=False):
    out.mkdir(parents=True, exist_ok=False)
    starts = np.cumsum([0, *lengths]) / 30
    size = sum(lengths) * 1600
    music = np.zeros(size)
    fx = np.zeros(size)
    rng = np.random.default_rng(35)

    def add(track, at, a):
        i = round(at * RATE)
        if i < size:
            track[i : i + len(a)] += a[: size - i]

    def times(d):
        return np.arange(round(d * RATE)) / RATE

    def note(at, midi, gain=0.055, d=0.55, wood=False):
        t = times(d)
        hz = 440 * 2 ** ((midi - 69) / 12)
        ph = TAU * hz * (t - 0.00042 * np.exp(-110 * t))
        ratios = [1, 2.71, 5.86] if wood else [1, 2.003, 3.011, 4.025]
        a = sum(
            np.sin(r * ph) * np.exp(-t * (3 + 2 * i) / d) / (i + 1)
            for i, r in enumerate(ratios)
        )
        add(music, at, gain * a * np.minimum(t * 480, 1) * np.minimum((d - t) * 50, 1))

    def hiss(at, d, gain):
        t = times(d)
        n = rng.normal(0, 1, len(t))
        add(fx, at, gain * (n - np.roll(n, 1)) * np.sin(np.pi * t / d) ** 2)

    def sweep(at, d, a, b, gain=0.04):
        t = times(d)
        phase = TAU * (a * t + 0.5 * (b - a) * t * t / d)
        add(
            fx,
            at,
            gain
            * (np.sin(phase) + 0.26 * np.sin(phase * 2))
            * np.sin(np.pi * t / d) ** 0.65,
        )

    def click(at, hz):
        t = times(0.18)
        add(
            fx,
            at,
            0.125
            * (
                np.sin(TAU * hz * t)
                + 0.54 * np.sin(TAU * hz * 1.91 * t)
                + 0.41 * rng.normal(size=len(t))
            )
            * np.exp(-39 * t),
        )

    def pocket(at, root, beat):
        for count, interval in [(0, 0), (0.75, 12), (1.5, 7), (2.5, 10), (3.25, 7)]:
            note(at + beat * count, root + interval, 0.08, 0.65 * beat)
        for i in (0, 2.5):
            t = times(0.27)
            add(
                music,
                at + i * beat,
                0.11 * np.sin(TAU * (54 * t - 1.9 * np.exp(-42 * t))) * np.exp(-17 * t),
            )
        for i in (1, 3):
            t = times(0.14)
            add(
                music,
                at + beat * i,
                0.037
                * (np.sin(TAU * 198 * t) + rng.normal(size=len(t)))
                * np.exp(-29 * t),
            )

    def mallets(at, key, step):
        for i, dn in [(0, 0), (1, 7), (1.5, 12), (3, 9)]:
            note(at + step * i, key + dn, 0.062, 0.47, True)

    if sketch:
        mallets(0.1, 58, 0.4)
        pocket(2.4, 38, 0.55)
    elif topic == "chestnut":
        mallets(0.06, 57, 0.36)
        mallets(starts[1] + 2.34, 52, 0.32)
        pop = starts[2] + 0.80 * lengths[2] / 30
        hiss(pop - 2.1, 2.1, 0.011)
        sweep(pop - 0.03, 0.115, 520, 74, 0.21)
        for i in range(4):
            click(pop + i**2 * 0.028, 880 + 390 * i)
        sweep(starts[3] + 0.06, 0.36, 260, 615)
        hiss(starts[3] + 0.4 * lengths[3] / 30, 0.22, 0.031)
        hiss(starts[4] + 1.21, 3.4, 0.009)
        mallets(starts[4] + 2.8, 57, 0.32)
        click(starts[5] + 0.42 * lengths[5] / 30, 1070)
        mallets(starts[-1] - 1.85, 62, 0.29)
        note(starts[-1] - 0.87, 50, 0.086, 0.82)
    elif topic == "turbo":
        pocket(0.05, 40, 0.54)
        sweep(0.08, 2, 73, 158, 0.032)
        pocket(starts[1] + 0.38, 40, 0.54)
        pocket(starts[1] + 2.54, 45, 0.54)
        sweep(starts[1] + 4, 5.8, 150, 572, 0.023)
        sweep(starts[2] + 0.12, 4, 94, 810, 0.037)
        for i in range(3):
            click(starts[2] + 4.03 + i * 0.076, 615)
        click(starts[3] + 1.31, 1240)
        sweep(starts[4], 2.98, 104, 494, 0.034)
        click(starts[4] + 2.76, 1170)
        hiss(starts[4] + 2.73, 0.7, 0.016)
        pocket(starts[4] + 4.49, 40, 0.54)
        note(starts[-1] - 1.17, 40, 0.11, 0.9)
        note(starts[-1] - 0.96, 59, 0.07, 0.78)
    elif topic == "metal":
        for i, k in enumerate([57, 64, 69]):
            note(2.32 + 0.22 * i, k, 0.063, 1.25)
        for i in range(3):
            click(starts[1] + 0.72 + 1.5 * i, 135)
        click(starts[2] + 1.88, 1830)
        for i in range(3):
            sweep(starts[3] + 7.6 + 0.17 * i, 0.16, 164, 167, 0.066)
        for at in [
            starts[4] + 4.6,
            starts[5] + 1.6,
            starts[6] + 4.4,
            starts[7] + 1.04,
            starts[7] + 3.02,
        ]:
            sweep(at, 0.21, 792, 827, 0.069)
        hiss(starts[5] + 2.1, 2.75, 0.007)
        pocket(starts[6] + 0.15, 45, 0.47)
        for i, k in enumerate([45, 52, 59, 64, 69, 73, 76]):
            note(starts[8] + i * 0.39, k, 0.045, 2.7)
        click(starts[9] + 0.78, 243)
        for i, k in enumerate([57, 64, 69, 73, 76, 81]):
            note(starts[-1] - 2.11 + i * 0.18, k, 0.074, 1.18)
        note(starts[-1] - 1.26, 45, 0.1, 1.18)
    else:
        raise ValueError("Choose a learning example")
    mix = music + fx
    if voice:
        with wave.open(str(voice)) as f:
            if (
                f.getframerate(),
                f.getsampwidth(),
                f.getnchannels(),
                f.getnframes(),
            ) != (RATE, 2, 1, size):
                raise ValueError(
                    "Supply a mono 48 kHz PCM16 WAV matching the frame clock"
                )
            mix += np.frombuffer(f.readframes(size), dtype="<i2") / 32768
    write(out / "score.wav", music)
    write(out / "effects.wav", fx)
    write(out / "mix.wav", np.tanh(mix))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("topic", choices=("metal", "chestnut", "turbo"))
    parser.add_argument("out", type=Path)
    parser.add_argument("--voice", type=Path)
    parser.add_argument("--sketch", action="store_true")
    args = parser.parse_args()
    plan = json.loads((Path(__file__).parent / args.topic / "plan.json").read_text())
    lengths = (
        [150] if args.sketch else [round(b["seconds"] * 30) for b in plan["beats"]]
    )
    score(args.topic, lengths, args.out, args.voice, args.sketch)
