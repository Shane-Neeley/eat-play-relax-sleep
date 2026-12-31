"""Three short original scores. Supply a plan and a new folder. Optional mono voice."""

import argparse
import json
from pathlib import Path
import wave

import numpy as np

RATE = 48000
TAU = 2 * np.pi
# Words the chestnut effects are pinned to, with the second each was said in the
# read they were placed against. A third number waits that long after the word.
# The burst does, because the narrator would drown it out. Same table as BLOCKING in chestnut/scene.mjs.
CHESTNUT = [
    (4.5, [("peeling", 2.96)]),
    (5.7667, [("whole", 1.52), ("its", 2.22), ("where", 3.62)]),
    (7.3, [("steam", 2.713), ("pressure", 3.613), ("burst", 5.833, 0.52)]),
    (8.1, [("rewind", 0.753), ("before", 1.873), ("cut", 3.453), ("thin", 5.333)]),
    (5.3, [("same", 0.533), ("follow", 1.673), ("now", 2.573)]),
    (5.3, [("one", 0.433), ("second", 2.273), ("easier", 3.533)]),
]


def write(path, a):
    with path.open("xb") as f, wave.open(f, "wb") as w:
        w.setparams((1, 2, RATE, 0, "NONE", ""))
        w.writeframes((np.clip(a, -1, 1) * 32767).astype("<i2").tobytes())


def score(topic, plan, out, voice=None, sketch=False):
    beats = plan["beats"]
    lengths = [150] if sketch else [round(b["seconds"] * 30) for b in beats]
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

    def said(step, word, nth=0):
        """Film time of a spoken word, so a new take carries its cues along."""
        beat = beats[step]
        words = ["".join(filter(str.isalnum, w.lower())) for w in beat["caption"].split()]
        i = [j for j, w in enumerate(words) if w == word][nth]
        at = beat["starts"][i] if "starts" in beat else beat["seconds"] * i / len(words)
        return starts[step] + at

    def cue(step, at):
        length, marks = CHESTNUT[step]
        spoken = [said(step, m[0]) - starts[step] + sum(m[2:]) for m in marks]
        return starts[step] + np.interp(
            at, [0, *(m[1] for m in marks), length], [0, *spoken, lengths[step] / 30]
        )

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

    def thump(at, gain=0.24):
        t = times(0.3)
        low = np.sin(TAU * (52 * t - 1.6 * np.exp(-30 * t))) * np.exp(-15 * t)
        # A phone can't play 52 Hz, so the knock on top has to sell the landing.
        knock = np.sin(TAU * (190 * t - 0.9 * np.exp(-60 * t))) * np.exp(-34 * t)
        add(fx, at, gain * (low + 0.7 * knock))

    def boing(at, up=True, d=0.3, gain=0.045):
        sweep(at, d, *((210, 640) if up else (900, 260)), gain)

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
        mallets(cue(1, 2.34), 52, 0.32)
        pop = cue(2, 5.84)
        hiss(pop - 2.1, 2.1, 0.011)
        sweep(pop - 0.03, 0.2, 640, 60, 0.36)
        thump(pop, 0.5)
        t = times(0.22)
        add(fx, pop, 0.16 * rng.normal(size=len(t)) * np.exp(-26 * t))
        for i in range(4):
            click(pop + i**2 * 0.028, 880 + 390 * i)
        # Knocked flat, a last chip lands, then the fall runs backwards.
        thump(cue(2, 6.61), 0.15)
        click(cue(2, 6.89), 1500)
        sweep(cue(3, 0.66), 0.85, 180, 760, 0.04)
        hiss(cue(3, 3.22), 1.5, 0.02)
        hiss(cue(3, 5.19), 1.0, 0.02)
        hiss(cue(4, 1.21), 3.0, 0.009)
        mallets(cue(4, 4.4), 57, 0.32)
        # The same tug, before and after the second slit.
        boing(cue(5, 0.93))
        for i in range(3):
            sweep(cue(5, 1.38 + 0.21 * i), 0.15, 118 + 9 * i, 134 + 9 * i, 0.06)
        hiss(cue(5, 2.19), 0.42, 0.03)
        sweep(cue(5, 3.42), 1.0, 190, 520, 0.05)
        click(cue(5, 3.42), 1070)
        mallets(starts[-1] - 1.85, 62, 0.29)
        note(starts[-1] - 0.87, 50, 0.086, 0.82)
    elif topic == "turbo":
        pocket(0.05, 40, 0.54)
        sweep(0.08, 2, 73, 158, 0.032)
        pocket(starts[1] + 0.38, 40, 0.54)
        pocket(starts[1] + 2.54, 45, 0.54)
        sweep(starts[1] + 4, 5.8, 150, 572, 0.023)
        boing(starts[1] - 0.75, d=0.45)
        thump(starts[1] - 0.05, 0.16)
        sweep(starts[2] + 2, 4.13, 94, 810, 0.037)
        for i in range(3):
            click(starts[2] + 4.58 + i * 0.076, 615)
        # Off the shaft, a pause for thought, and back.
        sweep(starts[2] + 4.87, 0.55, 380, 1500, 0.05)
        sweep(starts[3] + 0.52, 0.66, 1300, 320, 0.045)
        thump(starts[3] + 1.2)
        click(said(3, "wastegate"), 1240)
        sweep(starts[4] + 0.64, 2.56, 104, 494, 0.034)
        click(starts[4] + 2.06, 1170)
        hiss(starts[4] + 2.06, 1.4, 0.016)
        pocket(starts[4] + 4.49, 40, 0.54)
        note(starts[-1] - 1.17, 40, 0.11, 0.9)
        note(starts[-1] - 0.96, 59, 0.07, 0.78)
    elif topic == "metal":
        for i, k in enumerate([57, 64, 69]):
            note(2.32 + 0.22 * i, k, 0.063, 1.25)
        for at in (said(1, "missed"), said(1, "missed", 1), said(1, "technically") - 0.08):
            click(at, 135)
        note(said(1, "dirt") + 0.34, 45, 0.09, 0.5, True)
        click(starts[2] + 1.88, 1830)
        for i in range(3):
            sweep(said(3, "buzz") + 0.17 * i, 0.16, 164, 167, 0.066)
        for i in range(7):
            sweep(said(3, "springs") + 0.15 + 0.13 * i, 0.12, 158 + 9 * i, 162 + 9 * i, 0.06)
        for at in [
            said(4, "now"),
            said(5, "nail"),
            said(6, "apart"),
            starts[7] + 1.04,
            starts[7] + 3.02,
        ]:
            sweep(at, 0.21, 792, 827, 0.069)
        hiss(said(5, "even"), 2.75, 0.007)
        pocket(starts[6] + 0.15, 45, 0.47)
        for i, k in enumerate([45, 52, 59, 64, 69, 73, 76]):
            note(starts[8] + i * 0.39, k, 0.045, 2.7)
        hiss(said(8, "one") - 0.12, 0.45, 0.02)
        for i in range(3):
            click(starts[9] + 0.52 + 0.7 * i, 243)
        for i, k in enumerate([57, 64, 69, 73, 76, 81]):
            note(said(9, "congratulations") + i * 0.13, k, 0.074, 1.18)
        note(said(9, "congratulations") + 0.8, 45, 0.1, 1.18)
        # The camera finds the ring. One small, unhurried ting.
        note(said(9, "space") + 1.75, 93, 0.05, 1.3)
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
    score(args.topic, plan, args.out, args.voice, args.sketch)
