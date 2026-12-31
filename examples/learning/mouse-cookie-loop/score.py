"""Original Rube-Goldberg chamber-pizzicato music and foley SFX for mouse-cookie-loop.

python3 score.py PLAN OUT  writes music.wav and effects.wav, 48 kHz mono.
Distinct from turbo-buildup: F-major 128 BPM pizzicato/marimba/upright-bass/woodblock
clockwork groove with deadpan silence gaps before comedic punchlines.
"""

import json
import sys
import wave
from pathlib import Path

import numpy as np

RATE = 48000
TAU = 2 * np.pi
rng = np.random.default_rng(1985)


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

    # ---- bespoke comedic foley SFX ----
    def pop(when, f0=260, f1=620, d=0.14, gain=0.22):
        t = t_(d)
        hz = f0 * (f1 / f0) ** (t / d)
        add(fx, when, np.sin(TAU * np.cumsum(hz) / RATE) * np.exp(-16 * t), gain)

    def crunch(when, gain=0.24):
        for k, dt in enumerate((0.0, 0.14, 0.27)):
            t = t_(0.11)
            burst = (noise(0.11, 2) - noise(0.11, 7)) * np.exp(-32 * t)
            add(fx, when + dt, burst, gain * (1.0 - 0.15 * k))

    def slurp(when, d=0.95, gain=0.16):
        t = t_(d)
        hz = 280 + 520 * (t / d) ** 1.4 + 45 * np.sin(TAU * 18 * t)
        a = (np.sin(TAU * np.cumsum(hz) / RATE) * 0.4 + noise(d, 3) * 0.6) * np.sin(np.pi * t / d) ** 0.7
        add(fx, when, a, gain)

    def chime(when, notes=(77, 81, 84), gain=0.09):
        for i, m in enumerate(notes):
            t = t_(0.7)
            hz = 440 * 2 ** ((m - 69) / 12)
            a = (np.sin(TAU * hz * t) + 0.25 * np.sin(TAU * 3 * hz * t)) * np.exp(-7 * t)
            add(fx, when + 0.055 * i, a, gain)

    def snip(when, gain=0.26):
        t = t_(0.12)
        ring = np.sin(TAU * 2450 * t) * np.exp(-42 * t) + 0.5 * np.sin(TAU * 4120 * t) * np.exp(-55 * t)
        click = noise(0.12, 2) * np.exp(-85 * t)
        add(fx, when, ring + 0.8 * click, gain)

    def swish(when, d=0.28, gain=0.18, soft=6):
        t = t_(d)
        add(fx, when, (noise(d, soft) - noise(d, soft * 3)) * np.sin(np.pi * t / d) ** 1.5, gain)

    def splish(when, d=0.42, gain=0.2):
        t = t_(d)
        bloop = np.sin(TAU * np.cumsum(240 + 480 * (t / d) ** 2) / RATE) * np.exp(-9 * t)
        add(fx, when, bloop * 0.45 + noise(d, 4) * np.sin(np.pi * t / d) ** 2 * 0.8, gain)

    def thump(when, hz=135, gain=0.24):
        t = t_(0.18)
        add(fx, when, np.sin(TAU * (hz * t - 1.2 * np.exp(-26 * t))) * np.exp(-18 * t), gain)

    def boing(when, gain=0.24):
        t = t_(0.55)
        hz = 220 + 260 * (t / 0.55) ** 0.7 + 34 * np.sin(TAU * 16 * t)
        add(fx, when, np.sin(TAU * np.cumsum(hz) / RATE) * np.exp(-5.5 * t), gain)

    def zap(when, gain=0.22):
        t = t_(0.32)
        hz = 1200 * (220 / 1200) ** (t / 0.32)
        add(fx, when, (np.sign(np.sin(TAU * np.cumsum(hz) / RATE)) * 0.35 + noise(0.32, 2) * 0.5) * np.exp(-8 * t), gain)

    def scribble(when, d=0.9, gain=0.14):
        t = t_(d)
        mod = 0.5 + 0.5 * np.sin(TAU * 11 * t)
        add(fx, when, (noise(d, 3) - noise(d, 9)) * mod * np.sin(np.pi * t / d) ** 0.5, gain)

    def tape_rip(when, gain=0.2):
        t = t_(0.36)
        rip = (noise(0.36, 2) - noise(0.36, 6)) * (0.6 + 0.4 * np.sin(TAU * 42 * t)) * np.sin(np.pi * t / 0.36)
        add(fx, when, rip, gain)

    def alarm_ping(when, gain=0.14):
        for i in range(4):
            t = t_(0.14)
            hz = 880 if i % 2 == 0 else 1175
            add(fx, when + i * 0.16, np.sin(TAU * hz * t) * np.exp(-16 * t), gain)

    # Wire every sound effect to exact spoken words
    crunch(at("cookie", "cookie") + 0.25)
    pop(at("milk", "glass"), 220, 520)
    slurp(at("milk", "straw") + 0.2, 1.0)
    swish(at("milk", "napkin"), 0.25, 0.14)
    chime(at("milk", "mirror"), (84, 88, 93), 0.08)
    chime(at("milk", "thats"))

    pop(at("trim", "stray"), 420, 920, 0.12, 0.15)
    snip(at("trim", "snip", 0))
    snip(at("trim", "snip", 1))
    snip(at("trim", "snip", 2))
    chime(at("trim", "thats"))

    pop(at("sweep", "broom"), 180, 440)
    for k in range(6):
        swish(at("sweep", "carried") + k * 0.38, 0.26, 0.18)
    for k in range(3):
        splish(at("sweep", "washing") + k * 0.42, 0.38, 0.18)
    chime(at("sweep", "thats"), (72, 75, 79), 0.1)

    swish(at("nap", "thermal"), 0.55, 0.16, 10)
    thump(at("nap", "box"), 120, 0.22)
    thump(at("nap", "once"), 160, 0.2)
    thump(at("nap", "twice"), 180, 0.2)
    thump(at("nap", "three"), 205, 0.22)
    boing(at("nap", "pops"))
    chime(at("nap", "standby"), (77, 74, 70), 0.1)

    swish(at("draw", "story"), 0.3, 0.12, 8)
    zap(at("draw", "voltage"))
    scribble(at("draw", "draws"), 1.0, 0.16)
    snip(at("draw", "pen"), 0.14)
    scribble(at("draw", "sign"), 0.5, 0.14)
    chime(at("draw", "thats"))

    tape_rip(at("fridge", "tape"))
    thump(at("fridge", "sticks"), 185, 0.2)
    alarm_ping(at("fridge", "wired"), 0.12)
    chime(at("fridge", "thats"), (77, 81, 86), 0.11)

    pop(at("loop", "milk", 0), 230, 560)
    pop(at("loop", "cookie", 0), 280, 680)
    chime(at("loop", "forever"), (77, 81, 84, 89), 0.11)

    # ---- original 128 BPM F-major Rube-Goldberg chamber-pizzicato groove ----
    beat = 60 / 128
    hushes = [
        (at("nap", "pops") - 0.15, at("nap", "standby") + 0.35),
        (at("fridge", "look") - 0.1, at("fridge", "wired") + 0.15),
    ]
    escalate = (at("sweep", "carried"), at("nap", "thermal"))

    def pizz(when, midi, gain, d=0.28):
        t = t_(d)
        hz = 440 * 2 ** ((midi - 69) / 12)
        a = (np.sin(TAU * hz * t) + 0.32 * np.sin(TAU * 2 * hz * t) + 0.14 * np.sin(TAU * 3 * hz * t)) * np.exp(-9.5 * t / d)
        add(music, when, a * np.minimum(t * 450, 1), gain)

    def marimba(when, midi, gain, d=0.24):
        t = t_(d)
        hz = 440 * 2 ** ((midi - 69) / 12)
        a = (np.sin(TAU * hz * t) + 0.18 * np.sin(TAU * 4 * hz * t) * np.exp(-26 * t)) * np.exp(-11 * t / d)
        add(music, when, a * np.minimum(t * 600, 1), gain)

    prog = [
        (41, [65, 69, 72, 69]),  # F
        (38, [62, 65, 69, 65]),  # Dm
        (46, [62, 65, 70, 65]),  # Bb
        (48, [64, 67, 70, 72]),  # C7
    ]
    total_beats = int((start[-1] - 0.8) / beat)
    for k in range(total_beats):
        when = k * beat
        if any(a <= when < b for a, b in hushes):
            continue
        bar = (k // 4) % 4
        step = k % 4
        bass_root, arp = prog[bar]
        busy = escalate[0] <= when < escalate[1]
        bass_note = bass_root + (7 if step == 2 else 0)
        pizz(when, bass_note, 0.14, 0.36)
        marimba(when + beat * 0.5, arp[step], 0.055 if busy else 0.044, 0.22)
        if busy or step in (1, 3):
            marimba(when + beat * 0.75, arp[(step + 1) % 4] + 12, 0.028, 0.16)
        if step in (0, 2):
            t = t_(0.11)
            add(music, when, np.sin(TAU * (58 * t - 1.1 * np.exp(-36 * t))) * np.exp(-24 * t), 0.11)
        else:
            t = t_(0.09)
            add(music, when, (noise(0.09, 2) - noise(0.09, 5)) * np.exp(-28 * t), 0.045)
        if step == 3 or busy:
            t = t_(0.055)
            add(music, when + beat * 0.5, np.sin(TAU * (880 if step % 2 else 1120) * t) * np.exp(-62 * t), 0.045)

    for idx, m in enumerate((41, 53, 60, 65, 69, 72)):
        pizz(start[-1] - 1.1 + idx * 0.03, m, 0.085, 0.95)

    out.mkdir(parents=True, exist_ok=False)
    for name, a in (("music", music), ("effects", fx)):
        with wave.open(str(out / f"{name}.wav"), "wb") as f:
            f.setparams((1, 2, RATE, 0, "NONE", ""))
            f.writeframes((np.tanh(a) * 32767).astype("<i2").tobytes())


if __name__ == "__main__":
    main(json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2]))
