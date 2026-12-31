"""Original cozy storybook celesta + pizzicato score and foley for the mouse police statement.

python3 score.py PLAN OUT  writes music.wav and effects.wav, 48 kHz mono.
Warm 118 BPM G-major music-box/celesta + upright pizzicato + light shaker groove with
traditional picture-book foley (zero sci-fi alarms or electric zaps).
"""

import json
import sys
import wave
from pathlib import Path

import numpy as np

RATE = 48000
TAU = 2 * np.pi
rng = np.random.default_rng(2026)


def t_(d):
    return np.arange(max(1, round(d * RATE))) / RATE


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

    def noise(d, soft=4):
        return smooth(rng.normal(size=len(t_(d))), soft)

    # ---- storybook foley SFX ----
    def pop(when, f0=250, f1=590, d=0.14, gain=0.2):
        t = t_(d)
        hz = f0 * (f1 / f0) ** (t / d)
        add(fx, when, np.sin(TAU * np.cumsum(hz) / RATE) * np.exp(-16 * t), gain)

    def crunch(when, gain=0.22):
        for k, dt in enumerate((0.0, 0.14, 0.28)):
            t = t_(0.11)
            burst = (noise(0.11, 2) - noise(0.11, 7)) * np.exp(-32 * t)
            add(fx, when + dt, burst, gain * (1.0 - 0.15 * k))

    def slurp(when, d=0.9, gain=0.15):
        t = t_(d)
        hz = 270 + 500 * (t / d) ** 1.4 + 40 * np.sin(TAU * 17 * t)
        a = (np.sin(TAU * np.cumsum(hz) / RATE) * 0.4 + noise(d, 3) * 0.55) * np.sin(np.pi * t / d) ** 0.7
        add(fx, when, a, gain)

    def gliss(when, notes=(79, 83, 86, 91), step=0.05, gain=0.08):
        for i, m in enumerate(notes):
            t = t_(0.65)
            hz = 440 * 2 ** ((m - 69) / 12)
            a = (np.sin(TAU * hz * t) + 0.2 * np.sin(TAU * 3 * hz * t)) * np.exp(-7.5 * t)
            add(fx, when + step * i, a, gain)

    def snip(when, gain=0.25):
        t = t_(0.12)
        ring = np.sin(TAU * 2450 * t) * np.exp(-42 * t) + 0.5 * np.sin(TAU * 4100 * t) * np.exp(-55 * t)
        click = noise(0.12, 2) * np.exp(-85 * t)
        add(fx, when, ring + 0.8 * click, gain)

    def swish(when, d=0.28, gain=0.17, soft=6):
        t = t_(d)
        add(fx, when, (noise(d, soft) - noise(d, soft * 3)) * np.sin(np.pi * t / d) ** 1.5, gain)

    def splish(when, d=0.4, gain=0.19):
        t = t_(d)
        bloop = np.sin(TAU * np.cumsum(230 + 460 * (t / d) ** 2) / RATE) * np.exp(-9 * t)
        add(fx, when, bloop * 0.45 + noise(d, 4) * np.sin(np.pi * t / d) ** 2 * 0.75, gain)

    def thump(when, hz=135, gain=0.22):
        t = t_(0.18)
        add(fx, when, np.sin(TAU * (hz * t - 1.1 * np.exp(-26 * t))) * np.exp(-18 * t), gain)

    def boing(when, gain=0.22):
        t = t_(0.5)
        hz = 210 + 250 * (t / 0.5) ** 0.7 + 30 * np.sin(TAU * 15 * t)
        add(fx, when, np.sin(TAU * np.cumsum(hz) / RATE) * np.exp(-5.8 * t), gain)

    def scribble(when, d=0.95, gain=0.14):
        t = t_(d)
        mod = 0.5 + 0.5 * np.sin(TAU * 11 * t)
        add(fx, when, (noise(d, 3) - noise(d, 9)) * mod * np.sin(np.pi * t / d) ** 0.5, gain)

    def tape_rip(when, gain=0.19):
        t = t_(0.34)
        rip = (noise(0.34, 2) - noise(0.34, 6)) * (0.6 + 0.4 * np.sin(TAU * 42 * t)) * np.sin(np.pi * t / 0.34)
        add(fx, when, rip, gain)

    # Wire every sound effect to exact spoken words
    crunch(at("cookie", "cookie", 0) + 0.22)
    pop(at("milk", "glass"), 220, 520)
    slurp(at("milk", "straw") + 0.18, 0.95)
    swish(at("milk", "napkin"), 0.24, 0.13)
    gliss(at("milk", "mirror"), (83, 86, 91), 0.055, 0.085)

    pop(at("trim", "hair"), 420, 880, 0.12, 0.14)
    snip(at("trim", "snip", 0))
    snip(at("trim", "snip", 1))
    snip(at("trim", "snip", 2))

    pop(at("sweep", "broom"), 185, 440)
    for k in range(6):
        swish(at("sweep", "carried") + k * 0.36, 0.26, 0.17)
    for k in range(3):
        splish(at("sweep", "wash") + k * 0.4, 0.38, 0.18)

    thump(at("nap", "box"), 120, 0.2)
    thump(at("nap", "once"), 160, 0.19)
    thump(at("nap", "twice"), 180, 0.19)
    thump(at("nap", "three"), 205, 0.21)
    boing(at("nap", "isnt") - 0.15)

    swish(at("draw", "story"), 0.28, 0.12, 8)
    gliss(at("draw", "excited"), (79, 83, 86, 91, 95), 0.045, 0.09)
    scribble(at("draw", "draw"), 0.95, 0.15)
    snip(at("draw", "pen"), 0.13)
    scribble(at("draw", "sign"), 0.5, 0.13)

    tape_rip(at("fridge", "tape"))
    thump(at("fridge", "hangs"), 185, 0.19)
    gliss(at("fridge", "reminds"), (86, 91), 0.08, 0.095)

    pop(at("loop", "milk", 0), 230, 560)
    pop(at("loop", "cookie"), 280, 680)
    gliss(at("loop", "thursday"), (79, 83, 86, 91), 0.06, 0.1)

    # ---- original 118 BPM G-major cozy storybook celesta + pizzicato groove ----
    beat = 60 / 118
    hushes = [
        (at("nap", "three") + 0.35, at("nap", "isnt") + 0.35),
    ]
    busy_span = (at("sweep", "carried"), at("nap", "wiped"))

    def pizz(when, midi, gain, d=0.34):
        t = t_(d)
        hz = 440 * 2 ** ((midi - 69) / 12)
        a = (np.sin(TAU * hz * t) + 0.3 * np.sin(TAU * 2 * hz * t) + 0.12 * np.sin(TAU * 3 * hz * t)) * np.exp(-8.5 * t / d)
        add(music, when, a * np.minimum(t * 420, 1), gain)

    def celesta(when, midi, gain, d=0.36):
        t = t_(d)
        hz = 440 * 2 ** ((midi - 69) / 12)
        a = (np.sin(TAU * hz * t) + 0.22 * np.sin(TAU * 2.002 * hz * t) * np.exp(-12 * t) + 0.09 * np.sin(TAU * 4 * hz * t) * np.exp(-24 * t)) * np.exp(-7.5 * t / d)
        add(music, when, a * np.minimum(t * 600, 1), gain)

    # Warm storybook G-major progression: G -> Em -> C -> D7
    prog = [
        (43, [67, 71, 74, 71]),  # G
        (40, [64, 67, 71, 67]),  # Em
        (48, [64, 67, 72, 67]),  # C
        (50, [66, 69, 72, 74]),  # D7
    ]
    total_beats = int((start[-1] - 0.85) / beat)
    for k in range(total_beats):
        when = k * beat
        if any(a <= when < b for a, b in hushes):
            continue
        bar = (k // 4) % 4
        step = k % 4
        root, arp = prog[bar]
        busy = busy_span[0] <= when < busy_span[1]
        pizz(when, root + (7 if step == 2 else 0), 0.135, 0.38)
        celesta(when + beat * 0.5, arp[step] + 12, 0.048 if busy else 0.04, 0.34)
        if busy or step in (0, 2):
            celesta(when + beat * 0.75, arp[(step + 1) % 4] + 12, 0.025, 0.22)
        if step in (0, 2):
            t = t_(0.11)
            add(music, when, np.sin(TAU * (62 * t - 1.0 * np.exp(-36 * t))) * np.exp(-24 * t), 0.095)
        else:
            t = t_(0.085)
            add(music, when, (noise(0.085, 2) - noise(0.085, 5)) * np.exp(-30 * t), 0.04)

    # Warm storybook resolution chord right back to G major
    for idx, m in enumerate((43, 55, 62, 67, 71, 74, 79)):
        celesta(start[-1] - 1.05 + idx * 0.035, m, 0.07, 1.0)

    out.mkdir(parents=True, exist_ok=False)
    for name, a in (("music", music), ("effects", fx)):
        with wave.open(str(out / f"{name}.wav"), "wb") as f:
            f.setparams((1, 2, RATE, 0, "NONE", ""))
            f.writeframes((np.tanh(a) * 32767).astype("<i2").tobytes())


if __name__ == "__main__":
    main(json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2]))
