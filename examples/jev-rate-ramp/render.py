"""Original sample-accurate synthesis and trace-driven film for Let the Current Choose."""

import argparse
import bisect
import json
import math
from pathlib import Path
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

SONG = None  # Set from the explicit --song argument; no operator paths in source.
SR = 48000
DURATION = 120
RATES = [1, 2, 4, 8, 16]
BED = [0.85, 0.65, 0.45, 0.22, 0]
NAMES = ["D", "E", "F", "G", "A", "B", "C"]
PC = dict(zip(NAMES, [2, 4, 5, 7, 9, 11, 0]))


def trace():
    rows = [
        json.loads(x)
        for x in (SONG / "notes/jev-ramp-v2.jsonl").read_text().splitlines()
    ]
    expected = [(24 * c + k / h, h) for c, h in enumerate(RATES) for k in range(24 * h)]
    if len(rows) != len(expected) or any(
        (row["time"], row["hz"]) != slot for row, slot in zip(rows, expected)
    ):
        raise ValueError(
            "A complete 744-decision trace with the exact five-chapter schedule is required"
        )
    return rows


def write_wav(path, signal):
    if path.exists():
        raise FileExistsError(path)
    data = np.clip(signal, -0.999, 0.999)
    with wave.open(str(path), "wb") as out:
        out.setparams((2, 3, SR, 0, "NONE", "not compressed"))
        vals = (data.reshape(-1) * 8388607).astype("<i4")
        out.writeframes(vals.view(np.uint8).reshape(-1, 4)[:, :3].tobytes())


def synth(midi, duration, kind, seed=0):
    t = np.arange(int(duration * SR), dtype=np.float64) / SR
    f = 440 * 2 ** ((midi - 69) / 12)
    phase = 2 * np.pi * f * t
    if kind == "kick":
        phase = 2 * np.pi * (45 * t + 40 * 0.025 * (1 - np.exp(-t / 0.025)))
        x = np.sin(phase) * np.exp(-t * 12)
    elif kind in ("brush", "rim"):
        noise = np.random.default_rng(seed).normal(0, 1, len(t))
        noise = np.concatenate(([0], np.diff(noise))) * 0.18
        x = (noise + 0.25 * np.sin(2 * np.pi * 1250 * t)) * np.exp(
            -t * (45 if kind == "rim" else 24)
        )
    elif kind == "bass":
        x = (
            np.sin(phase) + 0.15 * np.sin(phase * 2) + 0.04 * np.sin(phase * 3)
        ) * np.exp(-t * 3)
    elif kind == "spark":
        x = np.sin(phase) * np.exp(-t * 8) + 0.27 * np.sin(phase * 2.003) * np.exp(
            -t * 16
        )
    elif kind == "sustain":
        x = (
            np.sin(phase) + 0.18 * np.sin(phase * 2.002) + 0.08 * np.sin(phase * 3)
        ) * np.exp(-t * 1.8)
    else:
        x = (
            np.sin(phase + 0.7 * np.sin(phase * 2) * np.exp(-t * 8))
            + 0.12 * np.sin(phase * 3) * np.exp(-t * 12)
        ) * np.exp(-t * (5 if kind == "pluck" else 3.5))
    attack = 0.03 if kind == "sustain" else 0.006 if kind == "bass" else 0.002
    env = np.minimum(1, t / attack) * np.minimum(
        1, np.maximum(0, (duration - t)) / 0.045
    )
    return (x * env).astype(np.float32)


def add(buf, at, midi, dur, kind, amp, pan=0, seed=0):
    start = round(at * SR)
    if start >= len(buf):
        return
    x = synth(midi, dur, kind, seed)[: len(buf) - start] * amp
    angle = (pan + 1) * np.pi / 4
    buf[start : start + len(x), 0] += x * np.cos(angle)
    buf[start : start + len(x), 1] += x * np.sin(angle)


def audio(version=1, sketch=None):
    seconds = 20 if sketch else DURATION
    n = SR * seconds
    bed = np.zeros((n, 2), np.float32)
    live = np.zeros_like(bed)
    # Original harmonic foundation; the D A E F identity moves through inversions.
    chords = [[50, 57, 60, 64], [53, 60, 64, 69], [48, 55, 62, 64], [43, 55, 59, 64]]
    motif = [(0, 62), (0.75, 69), (1.5, 76), (2.75, 65), (3.5, 64), (5, 69), (6.5, 62)]
    for bar in range(math.ceil(seconds / 2)):
        at = bar * 2
        chord = chords[(bar // 4) % 4]
        for k, note in enumerate(chord):
            add(bed, at + k * 0.015, note, 2.6, "sustain", 0.095, (-1) ** k * 0.24)
        for offset in [0, 1.25] if sketch != "b" else [0, 0.75, 1.5]:
            add(bed, at + offset, chord[0] - 12, 0.6, "bass", 0.23, -0.05)
        for off in [0, 1.25] if sketch != "b" else [0, 0.75, 1.5]:
            add(bed, at + off, 36, 0.4, "kick", 0.36)
        for off in [0.5, 1.5]:
            add(bed, at + off, 60, 0.16, "rim", 0.13, 0.12, bar)
        for off in [0.25, 0.75, 1.25, 1.75]:
            add(bed, at + off, 60, 0.14, "brush", 0.075, -0.25, bar + 4)
    for base in np.arange(0, seconds, 8):
        for off, note in motif:
            add(bed, base + off, note, 1.1, "pluck", 0.17, 0.18)
    events = []
    for row in trace():
        at = row["time"]
        if at >= seconds:
            break
        s = row["selected"]
        kind = s["gesture"]
        hz = row["hz"]
        octave = (
            2
            if kind == "bass"
            else 5
            if kind == "spark"
            else 3
            if kind in ("answer", "sustain")
            else 4
        )
        note = 12 * (octave + 1) + PC[s["note"]]
        dur = {
            "pluck": 0.65,
            "answer": 0.85,
            "bass": 0.40,
            "spark": 0.30,
            "brush": 0.12,
            "sustain": 1.7,
            "space": 0,
        }[kind]
        dur *= {"continue": 1, "lift": 0.9, "release": 1.15, "resolve": 1.3}[
            s["transition"]
        ]
        if hz >= 8:
            dur *= 0.7
        gain = {
            "pluck": 0.25,
            "answer": 0.22,
            "bass": 0.34,
            "spark": 0.105,
            "brush": 0.16,
            "sustain": 0.16,
            "space": 0,
        }[kind]
        gain *= (1 / (max(1, hz / 3) ** 0.35)) * [0.55, 0.70, 0.85, 1.0, 1.1][
            row["chapter"]
        ]
        if version == 2 and kind == "spark":
            gain *= 0.70
        if s["transition"] == "release":
            gain *= 0.75
        pan = {"orbit": -0.20, "rise": 0.18, "fold": -0.08, "open": 0.30}[s["motion"]]
        if kind != "space":
            add(live, at, note, dur, kind, gain, pan, row["index"])
        events.append({"time": at, "midi": note, "duration": dur, "gain": gain, **s})
    # Smooth the chapter boundaries; exact authored silence by t=97.5 seconds.
    timeline = np.arange(n) / SR
    envelope = np.interp(
        timeline,
        [0, 22.5, 25.5, 46.5, 49.5, 70.5, 73.5, 94.5, 97.5, 120],
        [0.85, 0.85, 0.65, 0.65, 0.45, 0.45, 0.22, 0.22, 0, 0],
    )
    bed *= envelope[:, None]
    # A quiet tempo-linked stereo space, without piling up a wash at 16 Hz.
    dry = bed + live
    mix = dry.copy()
    for delay, gain in [(0.375, 0.14), (0.75, 0.065), (1.125, 0.025)]:
        offset = round(delay * SR)
        mix[offset:] += dry[:-offset, ::-1] * gain
    mix *= np.minimum(1, timeline / 0.08)[:, None]
    mix *= np.minimum(1, np.maximum(0, (seconds - timeline)) / 2.5)[:, None]
    peak = float(np.max(np.abs(mix)))
    mix *= min(1, 0.87 / max(peak, 0.001))
    name = f"sketch-{sketch}" if sketch else f"candidate-v{version}"
    path = SONG / "audio" / f"{name}.wav"
    write_wav(path, mix)
    if not sketch:
        write_wav(SONG / "audio" / f"authored-bed-v{version}.wav", bed)
        write_wav(SONG / "audio" / f"jev-stem-v{version}.wav", live)
        (SONG / "notes" / f"events-v{version}.json").write_text(
            json.dumps(events, indent=2)
        )
    print(
        json.dumps(
            {"output": str(path), "peak_before_scaling": peak, "seconds": seconds}
        )
    )


W, H, FPS = 1920, 1080, 60
FONT = "/System/Library/Fonts/Supplemental/Arial.ttf"
SERIF = "/System/Library/Fonts/Supplemental/Georgia.ttf"
F = {
    k: ImageFont.truetype(p, s)
    for k, p, s in [
        ("small", FONT, 23),
        ("label", FONT, 27),
        ("body", FONT, 34),
        ("big", FONT, 116),
        ("title", SERIF, 55),
        ("chapter", SERIF, 38),
    ]
}
COLORS = [
    (165, 225, 212),
    (156, 218, 229),
    (178, 193, 242),
    (216, 187, 229),
    (241, 206, 155),
]


class Film:
    def __init__(self):
        self.rows = trace()
        self.times = [r["time"] for r in self.rows]
        yy, xx = np.mgrid[0:H, 0:W]
        radial = np.exp(
            -(
                (xx - W * 0.55) ** 2 / (W * 0.6) ** 2
                + (yy - H * 0.51) ** 2 / (H * 0.65) ** 2
            )
            * 2
        )
        self.bg = Image.fromarray(
            np.stack(
                [9 + 7 * radial, 17 + 13 * radial, 27 + 17 * radial], axis=2
            ).astype(np.uint8)
        )
        self.params = []
        current = np.array([0.0, 0.0, 0.0])
        for row in self.rows:
            s = row["selected"]
            target = np.array(
                [
                    NAMES.index(s["note"]) / 6,
                    list(["orbit", "rise", "fold", "open"]).index(s["motion"]) / 3,
                    list(["continue", "lift", "release", "resolve"]).index(
                        s["transition"]
                    )
                    / 3,
                ]
            )
            blend = 1 - math.exp(-1 / row["hz"] / 0.42)
            current = current + (target - current) * blend
            self.params.append(current.copy())

    def frame(self, t):
        image = self.bg.copy()
        draw = ImageDraw.Draw(image)
        i = min(len(self.rows) - 1, max(0, bisect.bisect_right(self.times, t) - 1))
        row = self.rows[i]
        c = min(4, int(t / 24))
        hz = RATES[c]
        frac = min(1, (t - row["time"]) * hz)
        a = self.params[max(0, i - 1)] * (1 - frac) + self.params[i] * frac
        color = COLORS[c]
        # Narrow event beads and continuously moving contours; no luminance flashes.
        u = np.linspace(-1, 1, 270)
        curves = []
        for k in range(9):
            envelope = np.maximum(0, 1 - u * u) ** 0.7
            x = 980 + 665 * u
            y = (
                555
                + envelope
                * (
                    104 * np.sin(u * (3.0 + a[1] * 2) + t * 0.30 + k * 0.085)
                    + (18 + 40 * a[0]) * np.sin(u * 7 - t * 0.4 + k * 0.1)
                )
                + (k - 4) * 10 * envelope
            )
            curves.append(list(zip(x, y)))
        glow = Image.new("RGB", (W // 4, H // 4))
        gd = ImageDraw.Draw(glow)
        for pts in curves[::2]:
            gd.line(
                [(int(x / 4), int(y / 4)) for x, y in pts],
                fill=tuple(int(v * 0.42) for v in color),
                width=3,
            )
        glow = glow.filter(ImageFilter.GaussianBlur(5)).resize(
            (W, H), Image.Resampling.BILINEAR
        )
        image = Image.fromarray(
            np.minimum(
                255, np.asarray(image, dtype=np.uint16) + np.asarray(glow)
            ).astype(np.uint8)
        )
        draw = ImageDraw.Draw(image)
        for k, pts in enumerate(curves):
            cc = tuple(int(v * (0.35 + 0.65 * (1 - abs(k - 4) / 5))) for v in color)
            draw.line(pts, fill=cc, width=2 if k != 4 else 3)
        # All decisions appear on a six-second time ribbon; recent choices steer its shape.
        for j in range(max(0, i - 100), i + 1):
            age = t - self.rows[j]["time"]
            if age > 6:
                continue
            u0 = 1 - age / 3
            xx = 980 + 665 * u0
            yy = 555 + max(0, 1 - u0 * u0) ** 0.7 * (
                104 * math.sin(u0 * (3 + a[1] * 2) + t * 0.30 + 4 * 0.085)
                + (18 + 40 * a[0]) * math.sin(u0 * 7 - t * 0.4 + 4 * 0.1)
            )
            radius = 2.3 if hz >= 8 else 4
            draw.ellipse(
                (xx - radius, yy - radius, xx + radius, yy + radius), fill=color
            )
        ivory = (234, 233, 220)
        muted = (144, 165, 174)
        draw.text(
            (106, 72), "JEV  /  LET THE CURRENT CHOOSE", font=F["label"], fill=ivory
        )
        draw.text(
            (106, 120), "A song hands over its next move.", font=F["small"], fill=muted
        )
        draw.text((106, 238), f"{hz}", font=F["big"], fill=color)
        number_width = draw.textlength(str(hz), font=F["big"])
        draw.text((120 + number_width, 305), "Hz", font=F["chapter"], fill=color)
        draw.text((110, 373), "decisions per song-second", font=F["small"], fill=muted)
        title = [
            "A motif takes shape",
            "The next move opens",
            "More chances to turn",
            "The score steps back",
            "The current takes over",
        ][c]
        draw.text((106, 785), title, font=F["title"], fill=ivory)
        captions = [
            "Time + recent notes → JEV probabilities → the next gesture",
            "Every selected note becomes the next request’s memory",
            "Seeded variation follows JEV’s predicted probabilities",
            "JEV chooses notes, gestures, transitions and motion",
            "Listen: does faster decision-making create more flow?",
        ]
        draw.text((110, 862), captions[c], font=F["label"], fill=muted)
        snapshot = max(0, bisect.bisect_right(self.times, math.floor(t)) - 1)
        choice = self.rows[snapshot]["selected"]
        stamp = math.floor(t)
        draw.text(
            (110, 690),
            f"AT {stamp // 60}:{stamp % 60:02d}  /  {choice['note']} · {choice['gesture'].upper()} · {choice['transition'].upper()}",
            font=F["small"],
            fill=muted,
        )
        # Chapter position and authored gain, with stable labels that can be read.
        draw.text((1400, 253), "AUTHORED BACKING", font=F["small"], fill=muted)
        gain = float(
            np.interp(
                t,
                [0, 22.5, 25.5, 46.5, 49.5, 70.5, 73.5, 94.5, 97.5, 120],
                [0.85, 0.85, 0.65, 0.65, 0.45, 0.45, 0.22, 0.22, 0, 0],
            )
        )
        draw.line((1400, 311, 1800, 311), fill=(46, 62, 74), width=5)
        if gain > 0:
            draw.line(
                (1400, 311, 1400 + 400 * gain / 0.85, 311),
                fill=(208, 197, 171),
                width=5,
            )
        draw.text(
            (1400, 339),
            f"{round(gain / 0.85 * 100)}% of opening level",
            font=F["small"],
            fill=ivory,
        )
        draw.text(
            (1400, 391), f"{i + 1:03d} / 744 decisions", font=F["small"], fill=muted
        )
        for j, hz0 in enumerate(RATES):
            x = 110 + j * 350
            draw.line((x, 948, x + 315, 948), fill=(40, 59, 71), width=3)
            prog = max(0, min(1, (t - j * 24) / 24))
            if prog > 0:
                draw.line((x, 948, x + 315 * prog, 948), fill=COLORS[j], width=3)
            draw.text(
                (x, 970),
                f"{hz0} Hz",
                font=F["small"],
                fill=COLORS[j] if c == j else muted,
            )
        draw.text(
            (110, 1030),
            "Real JEV predictions • captured sequentially, replayed here • local synthesis + smooth visual motion",
            font=ImageFont.truetype(FONT, 19),
            fill=(114, 137, 150),
        )
        if t > 115:
            # A held closing thought over the continuing last chapter.
            draw.text(
                (690, 690),
                "More decisions. Still a song.",
                font=F["chapter"],
                fill=ivory,
            )
        return image


def film(preview=False):
    renderer = Film()
    if preview:
        frames = []
        for t in [8, 30, 56, 82, 108, 118]:
            frame = renderer.frame(t)
            frame.save(SONG / "video" / f"frame-{t}.png")
            frames.append(frame.resize((640, 360)))
        sheet = Image.new("RGB", (1280, 1080))
        for i, im in enumerate(frames):
            sheet.paste(im, ((i % 2) * 640, (i // 2) * 360))
        sheet.save(SONG / "notes/contact-sheet.jpg", quality=92)
        return
    target = SONG / "video/let-the-current-choose-v1.mp4"
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-n",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{W}x{H}",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-i",
        str(SONG / "masters/master-v2.wav"),
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "320k",
        "-t",
        "120",
        "-movflags",
        "+faststart",
        str(target),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for frame in range(DURATION * FPS):
            proc.stdin.write(renderer.frame(frame / FPS).tobytes())
            if frame % (FPS * 10) == 0:
                print(f"film {frame / FPS:.0f}/120 seconds", flush=True)
    finally:
        proc.stdin.close()
    if proc.wait():
        raise RuntimeError("Video encode failed")


def thumbnail():
    im = Film().bg.copy()
    # Dedicated artwork has no cropped labels from the actual film.
    curves = []
    for k in range(11):
        pts = []
        for u in np.linspace(-1, 1, 400):
            x = 960 + 820 * u
            y = (
                555
                + max(0, 1 - u * u) ** 0.7
                * (105 * math.sin(u * 4.5 + 0.3) + 35 * math.sin(u * 8 + k * 0.12))
                + (k - 5) * 12
            )
            pts.append((x, y))
        curves.append(pts)
    glow = Image.new("RGB", im.size)
    gd = ImageDraw.Draw(glow)
    for pts in curves:
        gd.line(pts, fill=(50, 66, 66), width=6)
    glow = glow.filter(ImageFilter.GaussianBlur(15))
    im = Image.fromarray(
        np.minimum(255, np.asarray(im, dtype=np.uint16) + np.asarray(glow)).astype(
            np.uint8
        )
    )
    d = ImageDraw.Draw(im)
    for k, pts in enumerate(curves):
        d.line(pts, fill=(135 + k * 6, 168 + k * 5, 169 + k * 4), width=2)
    d.text((115, 115), "JEV", font=ImageFont.truetype(FONT, 90), fill=(235, 232, 218))
    d.text(
        (110, 245),
        "Let the current choose.",
        font=ImageFont.truetype(SERIF, 94),
        fill=(235, 232, 218),
    )
    d.text(
        (115, 760),
        "1 → 2 → 4 → 8 → 16 Hz",
        font=ImageFont.truetype(FONT, 90),
        fill=(183, 229, 219),
    )
    d.text(
        (120, 890),
        "MORE DECISIONS. LESS PREWRITTEN MUSIC.",
        font=F["body"],
        fill=(189, 203, 206),
    )
    im.resize((1280, 720), Image.Resampling.LANCZOS).save(
        SONG / "video/thumbnail.jpg", quality=95
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["audio", "preview", "film", "thumbnail"])
    p.add_argument("--song", type=Path, required=True)
    p.add_argument("--version", type=int, default=1)
    p.add_argument("--sketch", choices=["a", "b"])
    a = p.parse_args()
    SONG = a.song.resolve()
    if a.action == "audio":
        audio(a.version, a.sketch)
    elif a.action == "preview":
        film(True)
    elif a.action == "film":
        film()
    else:
        thumbnail()
