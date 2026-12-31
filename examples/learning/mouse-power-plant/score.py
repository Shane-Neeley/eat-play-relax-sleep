"""Original music and effects for the mouse's power plant. Everything hangs off spoken words.

python3 score.py PLAN OUT  writes music.wav and effects.wav, 48 kHz mono.
A music-box lullaby in three. Each machine that gets built joins in and stays, so
the bedtime tune ends up being played by a factory.
"""

import json
import sys
import wave
from pathlib import Path

import numpy as np

RATE = 48000
TAU = 2 * np.pi
rng = np.random.default_rng(33)


def t_(d):
    return np.arange(max(1, round(d * RATE))) / RATE


def smooth(a, n):
    return np.convolve(a, np.ones(n) / n, "same")


def main(plan, out):
    beats = plan["beats"]
    start = np.cumsum([0, *(round(b["seconds"] * 30) for b in beats)]) / 30
    index = {b["scene"]: i for i, b in enumerate(beats)}
    end = start[-1]
    size = round(end * 30) * 1600
    music, fx = np.zeros(size), np.zeros(size)

    def at(scene, word=None, nth=0):
        i = index[scene]
        if word is None:
            return start[i]
        b = beats[i]
        words = ["".join(filter(str.isalnum, w.lower())) for w in b["caption"].split()]
        j = [k for k, w in enumerate(words) if w == word][nth]
        return start[i] + (b["starts"][j] if "starts" in b else b["seconds"] * j / len(words))

    def add(track, when, a, gain=1.0):
        i = max(0, round(when * RATE))
        a = a[: max(0, size - i)]
        track[i : i + len(a)] += gain * a

    # ---- effects ----
    def noise(d, soft=4):
        return smooth(rng.normal(size=len(t_(d))), soft)

    def whoosh(when, d=0.45, gain=0.35, soft=14):
        t = t_(d)
        add(fx, when, noise(d, soft) * np.sin(np.pi * t / d) ** 2, gain * np.sqrt(soft))

    def clank(when, hz=620, gain=0.13):
        t = t_(0.35)
        a = sum(np.sin(TAU * hz * r * t) * np.exp(-t * k) for r, k in [(1, 16), (2.76, 22), (5.4, 34)])
        add(fx, when, a + 0.6 * noise(0.35, 2) * np.exp(-90 * t), gain)

    def ding(when, gain=0.1):
        for i, m in enumerate((79, 84, 91)):
            t = t_(0.9)
            hz = 440 * 2 ** ((m - 69) / 12)
            add(fx, when + 0.06 * i, (np.sin(TAU * hz * t) + 0.3 * np.sin(TAU * 3 * hz * t)) * np.exp(-6 * t), gain)

    def boom(when, gain=0.6):
        t = t_(1.5)
        low = np.sin(TAU * (46 * t - 2.6 * np.exp(-16 * t))) * np.exp(-4 * t)
        crack = smooth(rng.normal(size=len(t)), 3) * np.exp(-9 * t)
        body = np.sin(TAU * (150 * t - 1.5 * np.exp(-30 * t))) * np.exp(-14 * t)
        add(fx, when, low + 0.75 * crack + 0.6 * body, gain)

    def hiss(when, d=0.9, gain=0.5):
        t = t_(d)
        n = rng.normal(size=len(t))
        add(fx, when, (n - smooth(n, 5)) * np.minimum(t * 90, 1) * np.exp(-t * 4.2 / d), gain * 0.35)

    def slide(when, d, a, b, gain=0.06):
        t = t_(d)
        ph = TAU * np.cumsum(a * (b / a) ** (t / d)) / RATE
        add(fx, when, (np.sin(ph) + 0.25 * np.sin(2 * ph)) * np.sin(np.pi * t / d) ** 0.4, gain)

    def pipe(when, gain=0.3):
        # Water hammer: a thud with a long metal ring.
        t = t_(1.1)
        ring = sum(np.sin(TAU * f * t) * np.exp(-t * k) for f, k in [(187, 5), (433, 7), (911, 9), (1530, 14)])
        add(fx, when, 0.5 * ring + np.sin(TAU * (70 * t - 1.4 * np.exp(-40 * t))) * np.exp(-13 * t) + 0.5 * noise(1.1, 2) * np.exp(-60 * t), gain)

    def crunch(when, gain=0.12):
        for i in range(5):
            t = t_(0.07)
            add(fx, when + 0.06 * i + 0.02 * rng.random(), noise(0.07, 2) * np.exp(-55 * t), gain)

    def curve(keys):
        x = np.arange(size) / RATE
        v = np.full(size, float(keys[0][1]))
        for when, value, d in keys[1:]:
            u = np.clip((x - when) / d, 0, 1)
            v += (value - v) * u * u * (3 - 2 * u)
        return v

    crunch(0.9)
    crunch(1.9)
    whoosh(at("cookie", "forty") - 0.5, 1.4, 0.3)
    slide(at("cookie", "very") - 0.1, 0.8, 900, 240, 0.05)
    clank(at("cookie", "very") + 0.7, 260, 0.1)
    # The suck climbs, stalls, and strains.
    a, b = at("straw", "gets"), at("pump", "put")
    t = t_(b - a)
    climb = np.minimum(1, t / 3.2)
    strain = np.clip((t - (at("straw", "suck") - a)) * 2, 0, 1)
    gurgle = noise(b - a, 9) * (0.5 + 0.5 * np.sin(TAU * (9 + 14 * strain) * t))
    add(fx, a, gurgle * (0.35 + 0.65 * climb) * np.minimum(1, t * 3) * np.minimum(1, (b - a - t) * 8), 0.24)
    slide(at("straw", "suck") - 0.1, max(0.6, b - at("straw", "suck")), 190, 560, 0.05)
    slide(at("straw", "runs"), 0.6, 420, 150, 0.06)
    whoosh(b, 0.6)
    clank(at("pump", "put") + 0.35, 300, 0.2)
    slide(at("pump", "shove"), 0.9, 160, 820, 0.06)
    whoosh(at("pump", "shove"), 0.9, 0.3)
    clank(at("hammer", "snaps"), 760, 0.16)
    for i in range(6):
        pipe(at("hammer", "slams") + 0.35 * i, 0.42 if i == 0 else 0.2)
    clank(at("arrestor", "give") + 0.4, 540, 0.15)
    for when in (at("arrestor", "trapped"), at("arrestor", "thats") + 0.4):
        slide(when, 0.28, 480, 210, 0.08)
        slide(when + 0.26, 0.24, 230, 430, 0.05)
    for i in range(5):
        slide(at("warm", "thursday") + 0.3 * i, 0.16, 150 - 9 * i, 80, 0.1)
    clank(at("chill", "run") + 0.25, 430, 0.18)
    for i in range(4):
        clank(at("chill", "ice") + 0.11 * i, 1900 + 230 * (i * 3 % 4), 0.05)
    crunch(at("crumbs", "cookies") - 0.1)
    crunch(at("crumbs", "cookies", 1))
    a, b = at("crumbs", "vacuum") + 0.1, at("cyclone", "spin")
    t = t_(b - a)
    choke = np.clip((t - (at("crumbs", "clog") - a)) * 1.6, 0, 1)
    ph = TAU * np.cumsum(170 + 40 * t + 190 * choke) / RATE
    add(fx, a, (0.5 * np.sin(ph) + 0.3 * np.sin(2 * ph) + 0.5 * noise(b - a, 5)) * (1 - 0.6 * choke * (np.sin(TAU * 7 * t) > 0)) * np.minimum(1, t * 6) * np.minimum(1, (b - a - t) * 10), 0.1)
    clank(at("cyclone", "spin") + 0.3, 360, 0.18)
    slide(at("dust", "finest"), 1.2, 1300, 2100, 0.018)
    spark = at("dust", "spark")
    for i in range(6):
        t = t_(0.03)
        add(fx, spark + 0.055 * i, rng.normal(size=len(t)) * np.exp(-120 * t), 0.14)
    boom(spark + 0.38, 0.8)
    slide(spark + 0.55, 1.4, 1500, 380, 0.05)
    clank(spark + 2.0, 480, 0.14)
    clank(at("vent", "build") + 0.35, 250, 0.22)
    blast = at("vent", "blast") + 0.25
    boom(blast, 0.4)
    whoosh(blast, 0.8, 0.4)
    slide(blast + 0.2, 1.2, 1600, 420, 0.05)
    clank(blast + 1.6, 480, 0.12)
    slide(at("steam", "lights"), 0.7, 330, 60, 0.12)
    clank(at("steam", "power") + 0.3, 190, 0.3)
    a, b = at("steam", "wants"), at("valve", "pops")
    t = t_(b - a)
    add(fx, a, noise(b - a, 6) * (t / (b - a)) ** 1.5 * (1 + 0.5 * np.sin(TAU * 17 * t)), 0.18)
    slide(a, b - a, 170, 520, 0.035)
    clank(at("valve", "hold") + 0.3, 700, 0.16)
    hiss(at("valve", "pops"), 1.5, 0.8)
    slide(at("valve", "pops"), 1.0, 1250, 1180, 0.05)
    hiss(at("valve", "thats") + 0.9, 0.6, 0.6)
    whoosh(at("heat", "pipe"), 0.7, 0.25)
    clank(at("heat", "oven"), 420, 0.17)
    ding(at("again", "warm"), 0.07)
    crunch(at("again", "cookie") + 0.5)
    whoosh(at("again", "know") - 0.1, 1.7, 0.22)
    for scene in ("pump", "arrestor", "chill", "cyclone", "vent", "valve", "heat"):
        ding(at(scene, "thats"))

    # Machines you can hear once they're running, and not while the lights are out.
    dark = (at("steam", "lights"), at("steam", "plant") + 0.6)
    calm = curve([(0, 1, 1), (dark[0], 0, 0.15), (dark[1], 1, 0.4)])
    pumping = curve([(0, 0, 1), (at("pump", "shove"), 1, 0.4), (at("hammer", "snaps"), 0, 0.08), (at("arrestor", "trapped") + 1, 1, 0.4)])
    x = np.arange(size) / RATE
    fx += 0.02 * pumping * calm * (np.sin(TAU * 98 * x) + 0.6 * np.sin(TAU * 196 * x + np.sin(TAU * 3 * x)))
    swirl = curve([(0, 0, 1), (at("cyclone", "spin") + 0.6, 1, 0.4), (spark + 0.38, 0, 0.1), (at("vent", "build") + 0.6, 0.5, 0.6)])
    fx += 0.03 * swirl * calm * smooth(rng.normal(size=size), 16) * (1 + 0.5 * np.sin(TAU * 1.75 * x))

    # ---- music ----
    beat = 60 / 138
    bar = 3 * beat
    joins = [at("pump", "thats"), at("arrestor", "thats"), at("chill", "thats"), at("cyclone", "thats"), at("vent", "thats"), at("valve", "thats"), at("heat", "thats")]
    failing = [(start[i], start[i + 1]) for i, q in enumerate(beats) if q["role"] == "failure"]
    silent = [(at("hammer", "slams"), at("arrestor")), (spark, at("vent")), dark, (at("again", "looks", 1), at("again", "so"))]
    chords = [(60, 64, 67), (57, 60, 64), (65, 69, 72), (67, 71, 74)]
    tune = [79, None, 76, 72, None, 74, 76, None, 77, 74, None, 71, 79, None, 84, 81, None, 76, 77, 76, 74, 72, None, None]

    def note(when, midi, gain, d=0.7, kind="box"):
        t = t_(d)
        hz = 440 * 2 ** ((midi - 69) / 12)
        if kind == "box":
            a = np.sin(TAU * hz * t) * np.exp(-5 * t) + 0.4 * np.sin(TAU * 4.02 * hz * t) * np.exp(-14 * t)
        elif kind == "tuba":
            a = np.tanh(1.6 * np.sin(TAU * hz * t) + 0.5 * np.sin(TAU * 2 * hz * t)) * np.exp(-3 * t / d)
        else:
            a = (np.sin(TAU * hz * t) + 0.5 * np.sin(TAU * 2 * hz * t) + 0.3 * np.sin(TAU * 3 * hz * t)) * np.exp(-9 * t)
        add(music, when, a * np.minimum(t * 300, 1) * np.minimum((d - t) * 30, 1), gain)

    k = 0
    while k * beat < end - 1.2:
        when = k * beat
        step, count = k % 3, k // 3
        k += 1
        if any(a <= when < b for a, b in silent):
            continue
        broken = any(a <= when < b for a, b in failing)
        layers = sum(when >= j for j in joins)
        chord = chords[count % 4]
        m = tune[(k - 1) % len(tune)]
        if m:
            note(when, m - (1 if broken and m in (76, 81) else 0), 0.05, 0.9)
        if step:
            for c in chord[1:]:
                note(when, c + 12, 0.014 + 0.003 * layers, 0.25, "pluck")
        elif layers >= 1:
            note(when, chord[0] - 24, 0.09, bar * 0.6, "tuba")
        t = t_(0.12)
        if layers >= 2 and step == 0:
            add(music, when, np.sin(TAU * (52 * t - 1.6 * np.exp(-42 * t))) * np.exp(-20 * t), 0.13)
        if layers >= 3 and step:
            add(music, when, (np.sin(TAU * 2100 * t) + np.sin(TAU * 3170 * t)) * np.exp(-60 * t), 0.016)
        if layers >= 4:
            add(music, when + beat / 2, smooth(rng.normal(size=len(t)), 2) * np.exp(-50 * t), 0.03)
        if layers >= 6 and step == 2:
            t = t_(0.22)
            n = rng.normal(size=len(t))
            add(music, when, (n - smooth(n, 4)) * np.exp(-17 * t), 0.022)
    for i, m in enumerate((72, 76, 79, 84)):
        note(end - 1.1 + 0.13 * i, m, 0.06, 1.0)

    out.mkdir(parents=True, exist_ok=False)
    for name, a in (("music", music), ("effects", fx)):
        with wave.open(str(out / f"{name}.wav"), "wb") as f:
            f.setparams((1, 2, RATE, 0, "NONE", ""))
            f.writeframes((np.tanh(a) * 32767).astype("<i2").tobytes())


if __name__ == "__main__":
    main(json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2]))
