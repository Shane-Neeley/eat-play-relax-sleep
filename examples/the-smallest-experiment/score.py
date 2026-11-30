"""The Smallest Experiment. Self-contained instrumental score.

Run with Python 3, numpy, scipy and soundfile.
    python score.py final --output ./rendered
Other editions: sketches, draft. The four cue kinds come directly from the
performance schedule. Time is local to the start of each 32-second movement.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt

RATE = 48000
BEAT = 0.5
TAU = 2 * np.pi
MOVEMENTS = ("waves", "plate", "seeds")

# Dm9, Bbmaj7(#11), Gm9, A7sus; the last four bars bring the line home.
ROOTS = [38, 38, 34, 34, 43, 43, 33, 33, 41, 36, 43, 33, 34, 43, 33, 38]
VOICINGS = {
    38: [53, 57, 60, 64],
    34: [53, 57, 62, 64],
    43: [53, 58, 62, 69],
    33: [55, 59, 62, 64],
    41: [52, 57, 60, 67],
    36: [52, 55, 62, 65],
}

# Pair a long upward leap with the little turn E-F-D. Each answer changes
# the space between notes as well as its destination.
CALL = [
    (0, 74, 0.85),
    (0.75, 81, 0.32),
    (1.5, 76, 0.43),
    (2.25, 77, 0.29),
    (3, 74, 0.73),
]
ANSWERS = [
    [(0.5, 69, 0.64), (1.75, 72, 0.28), (2.5, 74, 1.05)],
    [(0, 77, 0.72), (1.25, 76, 0.32), (2, 72, 0.94)],
    [(0.5, 79, 0.67), (1.75, 77, 0.56), (3, 74, 0.66)],
    [(0, 76, 0.73), (1.25, 73, 0.34), (2, 69, 0.62)],
]


def schedule(name, bars=16, edition="final"):
    events = []

    def put(b, pos, voice, note, length, velocity, pan=0, lag=0):
        when = (4 * b + pos) * BEAT + lag
        events.append((round(when, 6), voice, note, length * BEAT, velocity, pan))

    for b in range(bars):
        root = ROOTS[b]
        chord = VOICINGS[root]
        close = b == 15
        # Remove the pulse under the exposed color change; the three bands
        # have different entrances, breaks and drum placements.
        exposed = b in {"waves": (8, 9), "plate": (0, 8, 9), "seeds": (7, 8)}[name]
        edited = edition != "draft"
        if name == "waves":
            kick = [0, 2.5] if b % 2 == 0 else [0, 1.75, 3.5]
            snares = [1, 3]
            low = (
                [(0, 0, 1.2), (1.5, 7, 0.58), (2.5, 12, 0.62)]
                if b % 2 == 0
                else [(0, 0, 1.7), (2, 5, 0.65), (3.5, 7, 0.33)]
            )
            hats = [0.5, 1.5, 2.5, 3.5]
            beds = [(0, 3.4)]
        elif name == "plate":
            kick = [0, 3.5] if b % 2 else [0, 1.5]
            snares = [2]
            low = (
                [(0, 0, 2.8)]
                if b % 2 == 0
                else [(0, 0, 1.35), (1.5, 0, 0.61), (3, 7, 0.59)]
            )
            hats = [0, 1.5, 3] if b % 2 == 0 else [0.5, 1.5, 3.5]
            beds = [(0, 3.7)] if b % 2 == 0 else []
        else:
            kick = [0, 2] if b % 2 == 0 else [0, 1.5, 2.75]
            snares = [1, 3]
            low = [(0, 0, 0.7), (1.5, 12, 0.42), (2, 7, 0.55), (3.25, 5, 0.42)]
            hats = [i * 0.5 for i in range(8)]
            beds = [(0.5, 0.34), (1.5, 0.38), (2.5, 0.37), (3.5, 0.43)]
        if close:
            kick, snares, hats, beds, low = [0], [], [], [(0, 2.55)], [(0, 0, 2.7)]
        elif b == 14 and edited:
            kick = [0]
            snares = [1] if name != "plate" else []
            low, hats = [(0, 0, 1.4)], [0, 0.5, 1]
            beds = [(0, 1.5)]
        elif exposed:
            kick, snares = [], []
            hats = [p for p in hats if p < 2]
            low = [(0, 0, 2.8)] if b % 2 == 0 else []
        for j, p in enumerate(kick):
            put(b, p, "kick", 0, 0.6, 0.92 if j == 0 else 0.66)
        for p in snares:
            put(b, p, "snare", 0, 0.5, 0.78 if p != 3 else 0.86, -0.07, 0.011)
        if b in (5, 11, 13) and name != "waves":
            put(b, 3.75, "snare", 0, 0.16, 0.26, 0.13, 0.005)
        for j, p in enumerate(hats):
            put(
                b,
                p,
                "hat",
                0,
                0.22,
                0.45 if j % 2 == 0 else 0.29,
                0.27 if j % 2 == 0 else -0.25,
                0.009 if p % 1 else 0.002,
            )
        for p, interval, length in low:
            put(
                b,
                p,
                "bass",
                root + interval,
                length,
                0.83 if p == 0 else 0.64,
                0,
                0.003 if p else 0,
            )
        for p, length in beds:
            for j, n in enumerate(chord):
                put(
                    b,
                    p,
                    "chord",
                    n,
                    length,
                    0.42 if close else 0.31,
                    (j - 1.5) * 0.37,
                    0.009 * j,
                )
        phrase = CALL if b % 2 == 0 else ANSWERS[(b // 2) % 4]
        if b == 4:
            phrase = [
                (0, 74, 0.73),
                (0.75, 81, 0.32),
                (1.5, 79, 0.41),
                (2.25, 77, 0.32),
                (3, 76, 0.75),
            ]
        if b == 8:
            phrase = [(0, 81, 1.2), (1.5, 84, 0.7), (2.75, 79, 1)]
        if b == 9:
            phrase = [(0.5, 76, 0.84), (2, 79, 1)]
        if b == 10:
            phrase = [
                (0, 79, 0.78),
                (0.75, 86, 0.43),
                (1.5, 81, 0.42),
                (2.25, 82, 0.36),
                (3, 79, 0.75),
            ]
        if b == 14 and edited:
            phrase = [(0, 76, 0.65), (0.75, 77, 0.37), (1.5, 73, 0.6)]
        if close:
            phrase = [(0, 74, 2.85)]
        if edition == "lattice":
            phrase = [(j * 0.5, chord[(b + j) % 4] + 12, 0.27) for j in range(8)]
        for j, (p, n, length) in enumerate(phrase):
            if name == "plate" and not close:
                n -= 12
                if b % 2 and len(phrase) > 2:
                    length *= 1.25
            if name == "seeds" and b % 2 == 0 and not close:
                if j == 1:
                    p += 0.25
                if j == 3:
                    p -= 0.25
            pan = (
                [-0.28, 0.34, -0.18, 0.25, -0.08]
                if name == "waves"
                else [-0.12, 0.17, -0.09, 0.11, 0]
            )[j % 5]
            put(
                b,
                p,
                "hook",
                n,
                length,
                [0.91, 0.82, 0.72, 0.79, 0.83][j % 5],
                pan,
                0.006 if j % 2 else 0,
            )
        # The answering player gets a distinct register, and comes forward
        # only after the primary identity has been established.
        if b in (3, 5, 9, 11, 13) and edition != "lattice":
            for j, p in enumerate((2.75, 3.5)):
                put(
                    b,
                    p,
                    "answer",
                    chord[1 + j] + 12,
                    0.54,
                    0.42 + 0.06 * j,
                    0.45 if j == 0 else -0.4,
                )
    return sorted(events)


def hz(n):
    return 440 * 2 ** ((n - 69) / 12)


def band(x, cutoff, mode):
    return sosfilt(butter(2, cutoff, btype=mode, fs=RATE, output="sos"), x)


def synth(name, voice, note, length, rng):
    tail = {
        "kick": 0.18,
        "snare": 0.26,
        "hat": 0.075,
        "hook": 0.68,
        "bass": 0.13,
        "chord": 0.52,
        "answer": 0.4,
    }[voice]
    t = np.arange(round((length + tail) * RATE)) / RATE
    f = hz(note)
    a = TAU * f * t

    def gate(attack, release):
        return (1 - np.exp(-t / attack)) * np.exp(-np.maximum(0, t - length) / release)

    if voice == "kick":
        pitch = 45 if name == "plate" else 51
        osc = np.sin(TAU * (pitch * t + 3.7 * (1 - np.exp(-t / 0.037))))
        x = 0.83 * osc * np.exp(
            -t / (0.148 if name == "plate" else 0.105)
        ) + 0.10 * rng.normal(size=len(t)) * np.exp(-t / 0.0025)
    elif voice == "snare":
        noise = band(rng.normal(size=len(t)), [1250, 9500], "bandpass")
        if name == "seeds":
            x = 0.28 * np.sin(TAU * 1760 * t) * np.exp(
                -t / 0.025
            ) + 0.33 * noise * np.exp(-t / 0.043)
        elif name == "plate":
            x = 0.50 * noise * np.exp(-t / 0.12) + 0.24 * np.sin(
                TAU * 166 * t
            ) * np.exp(-t / 0.095)
        else:
            x = 0.48 * noise * np.exp(-t / 0.071) + 0.27 * np.sin(
                TAU * 214 * t
            ) * np.exp(-t / 0.04)
    elif voice == "hat":
        noise = band(rng.normal(size=len(t)), [5200, 14500], "bandpass")
        x = 0.24 * noise * np.exp(-t / (0.043 if name == "seeds" else 0.06))
    elif voice == "bass":
        strength = {"waves": 0.9, "plate": 0.66, "seeds": 1.55}[name]
        x = (
            0.74
            * (
                np.sin(a + 0.45 * np.exp(-t / 0.075) * np.sin(2 * a))
                + 0.26 * np.sin(2 * a) * np.exp(-strength * t)
                + 0.12 * np.sin(3 * a) * np.exp(-4 * t)
            )
            * gate(0.009, 0.041)
            * np.exp(-strength * t)
        )
    elif voice == "chord":
        if name == "waves":
            x = (
                0.28
                * gate(0.12, 0.19)
                * (np.sin(a + 0.25 * np.sin(2 * a)) + 0.26 * np.sin(a * 1.003 + 0.3))
            )
        elif name == "plate":
            x = (
                0.28
                * gate(0.26, 0.17)
                * (np.sin(a + 0.48 * np.sin(2.002 * a)) + 0.19 * np.sin(3.011 * a))
                * (0.85 + 0.15 * np.cos(TAU * 1.17 * t))
            )
        else:
            x = (
                0.34
                * (np.sin(a) + 0.45 * np.sin(2 * a) * np.exp(-t / 0.09))
                * gate(0.007, 0.09)
                * np.exp(-t / 0.28)
            )
    elif voice == "answer":
        x = (
            0.43
            * gate(0.036, 0.11)
            * np.exp(-t / 0.52)
            * (
                np.sin(a + 0.9 * np.exp(-t / 0.19) * np.sin(2 * a))
                + 0.17 * np.sin(2 * a)
            )
        )
    elif name == "waves":
        bell = np.sin(a + 1.6 * np.exp(-t / 0.13) * np.sin(2 * a)) + 0.15 * np.sin(
            2.003 * a + 0.7 * np.sin(a)
        )
        x = 0.70 * bell * gate(0.008, 0.17) * np.exp(-t / 0.84)
    elif name == "plate":
        ratios = [1, 2.013, 2.68, 4.16, 5.43]
        amps = [0.68, 0.28, 0.13, 0.12, 0.06]
        x = sum(
            amp * np.sin(a * r) * np.exp(-t / tau)
            for r, amp, tau in zip(ratios, amps, [1.35, 0.68, 0.42, 0.27, 0.17])
        ) * gate(0.003, 0.26)
    else:
        x = (
            (
                0.68 * np.sin(a)
                + 0.28 * np.sin(2 * a) * np.exp(-t / 0.14)
                + 0.13 * np.sin(3.98 * a) * np.exp(-t / 0.055)
            )
            * gate(0.003, 0.12)
            * np.exp(-t / 0.39)
        )
    # Close every finite oscillator and noise buffer at a zero-valued edge.
    edge = min(200, len(x) // 2)
    x[:25] *= np.linspace(0, 1, 25)
    x[-edge:] *= np.linspace(1, 0, edge)
    return x


def render(name, bars, edition):
    rng = np.random.default_rng(1278 + MOVEMENTS.index(name))
    n = round(bars * 4 * BEAT * RATE)
    dry = np.zeros((n, 2))
    room = np.zeros_like(dry)
    cues = []
    for when, voice, note, length, velocity, pan in schedule(name, bars, edition):
        start = round(when * RATE)
        wave = synth(name, voice, note, length, rng)[: n - start]
        angle = (pan + 1) * np.pi / 4
        signal = velocity * wave[:, None] * np.array([np.cos(angle), np.sin(angle)])
        end = start + len(wave)
        dry[start:end] += signal
        if voice in ("hook", "answer", "chord", "snare"):
            room[start:end] += signal * (0.27 if voice == "hook" else 0.14)
        if voice in ("hook", "snare", "kick", "bass"):
            cue = {"time": when, "kind": voice, "velocity": velocity}
            if voice in ("hook", "bass"):
                cue["note"] = note
            cues.append(cue)
    # A short stereo chamber. The wave movement also throws a single dotted
    # eighth to the opposite bank, so the secondary point has an audible reply.
    reflected = band(room.T, 4100, "lowpass").T
    for k, (seconds, gain) in enumerate(
        [
            (0.029, 0.40),
            (0.053, 0.28),
            (0.087, 0.25),
            (0.137, 0.20),
            (0.209, 0.14),
            (0.313, 0.10),
            (0.375, 0.62 if name == "waves" else 0.09),
        ]
    ):
        d = round(seconds * RATE)
        dry[d:] += gain * reflected[:-d, :: -1 if k % 2 == 0 else 1]
    # The final edition uses gentler saturation and leaves the backbeat
    # transients room above the keys. The earlier editions remain reproducible.
    drive = 0.68 if edition == "final" else 1.21
    ceiling = {"waves": 0.60, "plate": 0.68, "seeds": 0.67}.get(name)
    peak = ceiling if edition == "final" else 0.88
    master = np.tanh(dry * drive)
    master *= peak / np.max(np.abs(master))
    end = round((0.42 if bars == 16 else 0.18) * RATE)
    master[-end:] *= np.sin(np.linspace(np.pi / 2, 0, end))[:, None] ** 2
    return master, {"duration": bars * 4 * BEAT, "events": cues}


def write_audio(path, audio):
    path.parent.mkdir(exist_ok=True, parents=True)
    sf.write(path, audio, RATE, subtype="PCM_24")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("edition", choices=["sketches", "draft", "final"])
    parser.add_argument("--output", type=Path, default=Path("."))
    args = parser.parse_args()
    out = args.output
    if args.edition == "sketches":
        for edition in ("lattice", "dialogue"):
            audio, _ = render("waves", 8, edition)
            write_audio(out / "audio" / ("sketch-" + edition + ".wav"), audio)
        return
    movements = []
    for name in MOVEMENTS:
        audio, cues = render(name, 16, args.edition)
        movements.append(audio)
        if args.edition == "final":
            write_audio(out / "audio" / (name + ".wav"), audio)
            directory = out / "code" / "cues"
            directory.mkdir(exist_ok=True, parents=True)
            (directory / (name + ".json")).write_text(json.dumps(cues, indent=2) + "\n")
    title = "the-smallest-experiment" if args.edition == "final" else "suite-draft"
    write_audio(out / "audio" / (title + ".wav"), np.concatenate(movements))


if __name__ == "__main__":
    main()
