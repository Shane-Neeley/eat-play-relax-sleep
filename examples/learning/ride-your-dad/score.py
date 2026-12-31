"""Original score and effects for the dad manual. Every cue follows a spoken word."""

import json
import sys
from pathlib import Path
import wave

import numpy as np

RATE, TAU = 48000, 2 * np.pi
here = Path(__file__).parent
plan = json.loads((here / "plan.json").read_text())
beats = plan["beats"]
starts = np.cumsum([0, *(round(b["seconds"] * 30) for b in beats)]) / 30
size = round(starts[-1] * 30) * 1600
music, fx = np.zeros(size), np.zeros(size)
rng = np.random.default_rng(8)
names = [b["scene"] for b in beats]


def at(name, word=None, nth=0):
    i = names.index(name)
    if word is None:
        return starts[i]
    words = ["".join(filter(str.isalnum, w.lower())) for w in beats[i]["caption"].split()]
    return starts[i] + beats[i]["starts"][[j for j, w in enumerate(words) if w == word][nth]]


def add(track, when, a):
    i = round(when * RATE)
    if 0 <= i < size:
        track[i : i + len(a)] += a[: size - i]


def times(d):
    return np.arange(round(d * RATE)) / RATE


def hz(midi):
    return 440 * 2 ** ((midi - 69) / 12)


def pluck(when, midi, gain=0.07, d=0.5, bright=1.0):
    t = times(d)
    a = sum(np.sin(TAU * hz(midi) * r * t) * np.exp(-t * k) * g for r, k, g in [(1, 7, 1), (3.93, 16, 0.35 * bright), (9.2, 30, 0.12 * bright)])
    add(music, when, gain * a * np.minimum(t * 700, 1) * np.minimum((d - t) * 40, 1))


def tuba(when, midi, gain=0.1, d=0.3):
    t = times(d)
    a = sum(np.sin(TAU * hz(midi) * n * t) / n**1.4 for n in range(1, 7))
    add(music, when, gain * a * np.minimum(t * 60, 1) * np.minimum((d - t) * 14, 1))


def box(when, midi, gain=0.05, d=1.3):
    t = times(d)
    add(music, when, gain * (np.sin(TAU * hz(midi) * t) + 0.3 * np.sin(TAU * hz(midi) * 3.01 * t) * np.exp(-8 * t)) * np.exp(-3.4 * t) * np.minimum(t * 400, 1))


def shaker(when, gain=0.02):
    t = times(0.06)
    n = rng.normal(size=len(t))
    add(music, when, gain * (n - np.roll(n, 1)) * np.exp(-60 * t))


def sweep(when, d, a, b, gain=0.06, wobble=0.0):
    t = times(d)
    f = a * (b / a) ** (t / d) * (1 + wobble * np.sin(TAU * 11 * t))
    ph = TAU * np.cumsum(f) / RATE
    add(fx, when, gain * (np.sin(ph) + 0.25 * np.sin(2 * ph)) * np.sin(np.pi * np.minimum(t / d, 1)) ** 0.5)


def noise(when, d, gain, low=0.0, decay=8.0):
    t = times(d)
    n = rng.normal(size=len(t))
    if low:
        n = np.convolve(n, np.ones(int(low)) / low**0.5, "same")
    add(fx, when, gain * n * np.exp(-decay * t) * np.minimum(t * 300, 1))


def thud(when, gain=0.4):
    t = times(0.35)
    add(fx, when, gain * (np.sin(TAU * (55 * t - 1.6 * np.exp(-30 * t))) * np.exp(-12 * t) + 0.6 * np.sin(TAU * (170 * t - np.exp(-50 * t))) * np.exp(-28 * t)))
    noise(when, 0.12, 0.05, 6, 30)


def knock(when, pitch=620, gain=0.24):
    t = times(0.14)
    add(fx, when, gain * (np.sin(TAU * pitch * t) + 0.5 * np.sin(TAU * pitch * 2.4 * t)) * np.exp(-42 * t))


def bong(when, gain=0.3):
    t = times(1.5)
    add(fx, when, gain * sum(np.sin(TAU * f * t) * np.exp(-t * k) for f, k in [(196, 3), (523, 4.2), (817, 6), (1290, 9)]) / 2)


def ding(when, midi=88, gain=0.09):
    for i, k in enumerate([0, 4, 7, 12]):
        t = times(0.8)
        add(fx, when + 0.05 * i, gain * np.sin(TAU * hz(midi + k) * t) * np.exp(-6 * t))


def oompah(a, b, step, root=48, gain=1.0):
    """A small, slightly smug walking tune."""
    chords = [(0, [4, 7]), (0, [4, 7]), (5, [9, 12]), (7, [11, 14])]
    tune = [12, None, 16, 14, 12, None, 7, None, 9, None, 12, 9, 7, 5, 4, None]
    n, t = 0, a
    while t < b - 0.05:
        bass, up = chords[(n // 4) % 4]
        if n % 2 == 0:
            tuba(t, root - 12 + bass + (7 if n % 4 == 2 else 0) - (12 if bass + (7 if n % 4 == 2 else 0) > 9 else 0), 0.085 * gain, step * 0.8)
        else:
            for u in up:
                pluck(t, root + 12 + u, 0.028 * gain, 0.25)
            shaker(t, 0.02 * gain)
        q = tune[n % 16]
        if q is not None:
            pluck(t, root + 12 + q, 0.05 * gain, 0.45)
        n, t = n + 1, t + step


def lullaby(a, b):
    for i, k in enumerate([76, 72, 76, 72, 74, 71, 67, 67, 76, 72, 76, 72]):
        if a + 0.42 * i < b:
            box(a + 0.42 * i, k)


crack, sleep, wake = at("crack", "crack") + 0.42, at("crack", "falls") - 0.1, at("button", "pop")
top, tip, turn = at("stairs", "starts"), at("stairs", "tips") - 0.1, at("steer", "turn") + 0.05
bonk, nap = at("bonk", "door") + 0.36, at("bonk", "falls") - 0.1
pour, up, down = at("ants", "fire") - 0.1, at("ants", "now") - 0.25, at("run") - 0.35
couch, lap, mom, splash = at("run", "over") + 0.25, at("run", "around"), at("run", "past"), at("run", "bathtub") + 0.45
reveal, wow = at("bowl", "whole") - 0.1, at("found")

oompah(0.05, crack - 0.1, 0.27)
lullaby(sleep + 0.7, wake - 0.3)
oompah(wake + 0.9, tip, 0.27)
oompah(turn + 0.6, bonk - 0.05, 0.27)
lullaby(nap + 0.6, at("worn", "nothing") - 0.2)
oompah(up + 0.1, splash - 0.4, 0.145, 52, 1.05)
oompah(splash + 1.0, at("bowl", "hidden") - 0.2, 0.3, 48, 0.6)
for i, k in enumerate([60, 64, 67, 72, 76, 79]):  # the bowl
    box(reveal + 0.07 * i, k + 12, 0.06, 1.8)
for d, k in [(0, 67), (0.15, 67), (0.3, 67), (0.45, 72), (0.9, 67), (1.05, 72), (1.2, 76)]:  # congratulations
    for h in (0, 4, 7):
        pluck(wow + d, k + h, 0.045, 0.9 if d in (0.45, 1.2) else 0.2, 1.6)
    tuba(wow + d, 48 if d < 0.9 else 43, 0.08, 0.3)
end = at("found", "cream") + 1.0
pluck(end, 48, 0.09, 0.9)
pluck(end + 0.35, 42, 0.1, 1.2)

# Feet, taps, floors and one door.
sweep(at("climb", "climb") - 0.25, 0.4, 260, 900, 0.05)
ding(at("climb", "free"), 91, 0.05)
noise(crack, 0.16, 0.6, 0, 34)
for i in range(4):
    noise(crack + 0.035 * i, 0.05, 0.3, 0, 90)
thud(sleep + 0.4)
for w in ("once", "twice", "times"):  # after each word, where you can hear it
    knock(at("button", w) + 0.34, 620, 0.32)
    knock(at("worn", w) + 0.34, 300, 0.26)
sweep(wake, 0.25, 420, 1300, 0.07)
ding(at("button", "thats"))
for i in range(6):
    knock(top + 0.32 * i, 210 - 9 * i, 0.12)
sweep(tip, 1.5, 700, 190, 0.045, 0.05)
sweep(turn - 0.05, 0.5, 240, 760, 0.06, 0.12)
ding(at("steer", "thats"))
bong(bonk)
thud(bonk, 0.35)
sweep(bonk + 0.2, 0.9, 900, 500, 0.03, 0.14)
thud(nap + 0.4)
sweep(at("worn", "nothing"), 0.6, 300, 150, 0.06, 0.02)
for i in range(34):  # ants, pouring
    knock(pour + 0.1 + i * 0.035 + rng.uniform(0, 0.02), rng.uniform(1500, 3400), 0.035)
sweep(up, 0.6, 260, 1700, 0.09, 0.05)
t = up + 0.5
while t < splash - 0.35:  # small fast feet
    knock(t, 170 + rng.uniform(-20, 20), 0.085)
    t += 0.085
ding(at("ants", "thats"), 91)
for i in range(9):
    knock(down + 0.08 * i, 330 - 16 * i, 0.12)
sweep(couch, 0.5, 300, 1000, 0.07)
noise(couch + 0.1, 0.5, 0.05, 0, 7)
sweep(lap, 0.8, 500, 800, 0.045, 0.3)
sweep(splash - 0.45, 0.42, 1100, 320, 0.06)
noise(splash, 1.1, 0.42, 5, 4.2)
thud(splash, 0.35)
for i in range(7):
    knock(at("bowl", "paper") + 0.15 + 0.09 * i, 950 - 60 * i, 0.06)
for i in range(6):
    noise(wow + 0.02 + 0.03 * i, 0.12, 0.09, 0, 34)
knock(end + 0.02, 1900, 0.08)


def write(path, a):
    with path.open("xb") as f, wave.open(f, "wb") as w:
        w.setparams((1, 2, RATE, 0, "NONE", ""))
        w.writeframes((np.clip(a, -1, 1) * 32767).astype("<i2").tobytes())


out = Path(sys.argv[1])
out.mkdir(parents=True)
write(out / "score.wav", music)
write(out / "effects.wav", fx)
