"""Original music and effects for the turbo build-up. Everything hangs off spoken words.

python3 score.py PLAN OUT  writes music.wav and effects.wav, 48 kHz mono.
"""

import json
import sys
import wave
from pathlib import Path

import numpy as np

RATE = 48000
TAU = 2 * np.pi
rng = np.random.default_rng(94)


def t_(d):
    return np.arange(round(d * RATE)) / RATE


def smooth(noise, n):
    return np.convolve(noise, np.ones(n) / n, "same")


def main(plan, out):
    beats = plan["beats"]
    start = np.cumsum([0, *(round(b["seconds"] * 30) for b in beats)]) / 30
    index = {b["scene"]: i for i, b in enumerate(beats)}
    size = round(start[-1] * 30) * 1600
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
        return smooth(rng.normal(size=round(d * RATE)), soft)

    def whoosh(when, d=0.45, gain=0.35, soft=14):
        t = t_(d)
        add(fx, when, noise(d, soft) * np.sin(np.pi * t / d) ** 2, gain * np.sqrt(soft))

    def clank(when, hz=620, gain=0.13):
        t = t_(0.35)
        a = sum(np.sin(TAU * hz * r * t) * np.exp(-t * k) for r, k in [(1, 16), (2.76, 22), (5.4, 34)])
        add(fx, when, a + 0.6 * noise(0.35, 2) * np.exp(-90 * t), gain)

    def ding(when, gain=0.1):
        for i, m in enumerate((76, 83, 88)):
            t = t_(0.9)
            hz = 440 * 2 ** ((m - 69) / 12)
            add(fx, when + 0.06 * i, (np.sin(TAU * hz * t) + 0.3 * np.sin(TAU * 3 * hz * t)) * np.exp(-6 * t), gain)

    def boom(when, gain=0.6):
        t = t_(1.5)
        low = np.sin(TAU * (46 * t - 2.6 * np.exp(-16 * t))) * np.exp(-4 * t)
        crack = smooth(rng.normal(size=len(t)), 3) * np.exp(-9 * t)
        body = np.sin(TAU * (150 * t - 1.5 * np.exp(-30 * t))) * np.exp(-14 * t)
        add(fx, when, low + 0.75 * crack + 0.6 * body, gain)

    def pshh(when, d=0.9, gain=0.5):
        t = t_(d)
        n = rng.normal(size=len(t))
        flutter = 1 + 0.35 * np.sin(TAU * 27 * t)
        add(fx, when, (n - smooth(n, 5)) * np.minimum(t * 90, 1) * np.exp(-t * 4.2 / d) * flutter, gain * 0.35)

    def slide(when, d, a, b, gain=0.06):
        t = t_(d)
        hz = a * (b / a) ** (t / d)
        ph = TAU * np.cumsum(hz) / RATE
        add(fx, when, (np.sin(ph) + 0.25 * np.sin(2 * ph)) * np.sin(np.pi * t / d) ** 0.4, gain)

    def moo(when, gain=0.16):
        t = t_(1.15)
        hz = 150 + 45 * np.sin(np.pi * np.minimum(t / 0.95, 1)) + 3 * np.sin(TAU * 6 * t)
        ph = TAU * np.cumsum(hz) / RATE
        a = sum(np.sin(k * ph) * g for k, g in [(1, 0.5), (2, 1), (3, 0.8), (4, 0.35), (5, 0.3), (6, 0.12)])
        add(fx, when, np.tanh(a * 0.6) * np.minimum(t * 12, 1) * np.minimum((1.15 - t) * 6, 1), gain)

    # The engine and the wheel you can hear all film long.
    def curve(keys):
        x = np.arange(size) / RATE
        v = np.full(size, float(keys[0][1]))
        for when, value, d in keys[1:]:
            u = np.clip((x - when) / d, 0, 1)
            v += (value - v) * u * u * (3 - 2 * u)
        return v

    rev = curve([(0, 1, 1), (at("second", "needs"), 0.35, 0.8), (at("turbo"), 0.9, 0.5), (at("turbo", "crams"), 1.4, 0.6), (at("grind"), 1, 0.6),
                 (at("crust", "park"), 0, 0.5), (at("runaway", "floor"), 1.2, 0.3), (at("runaway", "more"), 2.6, 3), (at("runaway", "pops"), 0, 0.15),
                 (at("wastegate"), 1.3, 0.6), (at("slam", "lift"), 0.7, 0.4), (at("valve"), 1.1, 0.5), (at("lag", "stomp"), 0.5, 0.3), (at("lag", "everything"), 3, 0.5), (at("home"), 1.4, 0.8)])
    alive = np.clip(rev * 6, 0, 1)
    ph = TAU * np.cumsum(38 + 34 * rev) / RATE
    # A flat four burbles because its pulses arrive unevenly.
    fx += 0.05 * alive * (np.sin(ph) + 0.8 * np.sin(1.5 * ph + 0.6) + 0.5 * np.sin(2 * ph) + 0.25 * np.sin(4.5 * ph))
    whine = curve([(0, 0, 1), (at("turbo", "crams"), 0.8, 0.8), (at("grind", "spins"), 1.4, 0.5), (at("grind", "chews"), 0.3, 0.5), (at("oil", "floats"), 1.3, 0.5),
                   (at("crust", "park"), 0, 1.4), (at("runaway", "floor"), 0.7, 0.6), (at("runaway", "more"), 2.6, 3), (at("runaway", "pops"), 0, 0.2), (at("wastegate"), 0.9, 0.5),
                   (at("slam", "bounces"), 0.2, 0.2), (at("valve"), 0.8, 0.5), (at("lag", "stomp"), 0.05, 0.2), (at("lag", "everything"), 2.2, 0.5), (at("home"), 1, 0.8)])
    fx += 0.012 * np.clip(whine, 0, 1.6) * np.sin(TAU * np.cumsum(700 + 1500 * whine) / RATE)

    whoosh(at("blower", "cram") - 0.2, 0.8)
    t = t_(2.6)
    add(fx, at("blower", "leaf"), noise(2.6, 7) * np.sin(np.pi * t / 2.6) ** 0.5 * (1 + 0.3 * np.sin(TAU * 105 * t)), 0.17)
    slide(at("second", "engine") - 0.75, 0.55, 1500, 300)
    boom(at("second", "engine") + 0.05, 0.42)
    moo(at("second", "two") + 0.1)
    whoosh(at("turbo") - 0.05, 0.9)
    for scene, word, dt in [("turbo", "wheel", 0.1), ("turbo", "second", 0.1), ("turbo", "shaft", 0), ("oil", "pump", 0.25), ("jacket", "wrap", 0.4), ("wastegate", "cut", 0.3), ("cooler", "send", 0.35), ("valve", "little", 0.2)]:
        clank(at(scene, word) + dt, 520 + 40 * index[scene])
    t = t_(1.5)
    grit = np.abs(np.sin(TAU * 31 * t)) ** 5
    add(fx, at("grind", "metal"), (noise(1.5, 2) * grit + 0.3 * np.sign(np.sin(TAU * 1130 * t)) * grit) * np.sin(np.pi * t / 1.5) ** 0.5, 0.12)
    for i in range(9):
        slide(at("grind", "glitter") + 0.05 * i, 0.12, 2300 + 260 * (i * 5 % 7), 2900, 0.02)
    slide(at("oil", "floats") - 0.1, 0.8, 330, 760, 0.045)
    t = t_(1.8)
    add(fx, at("crust", "bakes"), (rng.normal(size=len(t)) - noise(1.8, 6)) * (rng.random(len(t)) > 0.4) * np.sin(np.pi * t / 1.8), 0.035)
    slide(at("jacket", "soaking"), 0.7, 900, 420, 0.03)
    clank(at("jacket", "dinner"), 1900, 0.05)
    clank(at("jacket", "dinner") + 0.22, 2150, 0.04)
    boom(at("runaway", "pops"), 0.72)
    slide(at("runaway", "pops") + 0.05, 0.6, 300, 1500, 0.05)
    whoosh(at("wastegate", "shoves"), 0.6)
    clank(at("wastegate", "shoves"), 340)
    for i in range(6):
        clank(at("knock", "set") + 0.05 + 0.24 * i, 300 + 25 * (i % 2), 0.15)
    whoosh(at("cooler", "cool") - 0.2, 0.7, 0.22, 6)
    clank(at("slam", "slams"), 210, 0.24)
    whoosh(at("slam", "bounces") - 0.1, 0.5)
    boom(at("slam", "punches"), 0.3)
    pshh(at("valve", "pops"))
    pshh(at("valve", "thats") + 1.25, 0.4, 0.42)
    pshh(at("valve", "thats") + 1.75, 0.55, 0.46)
    slide(at("lag", "gigantic"), 0.5, 180, 420, 0.06)
    boom(at("lag", "everything"), 0.6)
    whoosh(at("lag", "everything"), 1.5, 0.6, 9)
    moo(at("lag", "everything") + 0.55, 0.12)
    for i in range(6):
        ding_at = at("home", "six") + 0.3 * i
        t = t_(0.4)
        add(fx, ding_at, np.sin(TAU * 440 * 2 ** ((i * 2 + 3) / 12) * t) * np.exp(-11 * t), 0.08)
    for scene in ("turbo", "oil", "jacket", "wastegate", "cooler", "valve"):
        ding(at(scene, "thats"))

    # ---- music: a two-bar vamp that loses its drums whenever something breaks ----
    beat = 60 / 116
    bad = [(start[i], start[i + 1]) for i, b in enumerate(beats) if b["role"] == "failure"]
    hush = (at("lag", "stomp"), at("lag", "everything"))

    def pluck(when, midi, gain, d=0.5, bright=0.3):
        t = t_(d)
        hz = 440 * 2 ** ((midi - 69) / 12)
        a = (np.sin(TAU * hz * t) + bright * np.sin(TAU * 2.003 * hz * t) + bright * 0.5 * np.sin(TAU * 3.9 * hz * t)) * np.exp(-6.5 * t / d)
        add(music, when, a * np.minimum(t * 400, 1), gain)

    roots = [40, 40, 45, 43]
    for k in range(int(start[-1] / beat)):
        when = k * beat
        if hush[0] <= when < hush[1] or at("runaway", "pops") <= when < at("runaway", "pops") + 1.3 or when > start[-1] - 1:
            continue
        broken = any(a <= when < b for a, b in bad)
        root = roots[k // 4 % 4] + (1 if broken and k % 4 == 3 else 0)
        pluck(when, root, 0.13, 0.42)
        if k % 2:
            pluck(when + beat / 2, root + 12, 0.075, 0.25)
        third = 15 if broken else 16
        for off, step in ((0.5, third), (0.75, 19)) if k % 2 == 0 else ((0.5, 22),):
            pluck(when + beat * off, root + 12 + step, 0.032 if broken else 0.045, 0.3, 0.6)
        if not broken:
            t = t_(0.16)
            if k % 2 == 0:
                add(music, when, np.sin(TAU * (50 * t - 1.7 * np.exp(-40 * t))) * np.exp(-20 * t), 0.16)
            else:
                add(music, when, smooth(rng.normal(size=len(t)), 2) * np.exp(-34 * t), 0.06)
        t = t_(0.05)
        add(music, when + beat / 2, (rng.normal(size=len(t))) * np.exp(-110 * t), 0.014)
    for m in (40, 52, 59, 64, 68, 76):
        pluck(start[-1] - 1, m, 0.09, 1.0)

    out.mkdir(parents=True, exist_ok=False)
    for name, a in (("music", music), ("effects", fx)):
        with wave.open(str(out / f"{name}.wav"), "wb") as f:
            f.setparams((1, 2, RATE, 0, "NONE", ""))
            f.writeframes((np.tanh(a) * 32767).astype("<i2").tobytes())


if __name__ == "__main__":
    main(json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2]))
