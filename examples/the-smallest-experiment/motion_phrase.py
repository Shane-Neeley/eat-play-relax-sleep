"""Turn a six-second field shot into an eighteen-step visual and musical phrase.

Requires FFmpeg, Pillow, NumPy, and SoundFile. The field shot and music come
from the caller. The accent layer is synthesized from the change between images.
"""

import argparse
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageDraw, ImageFont
import soundfile as sf

FPS = 30
DURATION = 6
COUNT = 18
STEP = 0.25
START = 0.5
INK = (10, 26, 35)
PAPER = (234, 240, 232)
FOAM = (144, 208, 198)


def typeface(size, serif=False):
    for name in (
        ("Georgia.ttf", "DejaVuSerif.ttf") if serif else ("Arial.ttf", "DejaVuSans.ttf")
    ):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def sample(clip, start, scratch):
    pattern = scratch / "frame-%02d.png"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-ss",
            str(start),
            "-i",
            str(clip),
            "-an",
            "-vf",
            "fps=3,scale=360:640:force_original_aspect_ratio=increase,crop=360:640",
            "-frames:v",
            str(COUNT),
            str(pattern),
        ],
        check=True,
    )
    frames = [
        Image.open(path).convert("RGB") for path in sorted(scratch.glob("frame-*.png"))
    ]
    if len(frames) != COUNT:
        raise ValueError("The field shot needs six seconds after the selected start.")
    return frames


def energies(frames):
    """Use image change near the waterline as an editorial loudness control."""
    levels = [0.0]
    prev = None
    for frame in frames:
        gray = np.array(frame.convert("L").resize((90, 160)), dtype=float)[75:145]
        if prev is not None:
            levels.append(np.abs(gray - prev).mean())
        prev = gray
    values = np.array(levels)
    return (values - values.min()) / max(np.ptp(values), 1.0)


def layout(frames, portrait, location, credit):
    size = (1080, 1920) if portrait else (1920, 1080)
    canvas = Image.new("RGB", size, INK)
    draw = ImageDraw.Draw(canvas)
    if portrait:
        w, h, x0, y0 = 180, 320, 0, 350
        draw.text((66, 125), "A beat in the water", font=typeface(79, True), fill=PAPER)
        draw.text((68, 245), location, font=typeface(37), fill=FOAM)
        draw.text((68, 1333), credit, font=typeface(31), fill=PAPER)
    else:
        w, h, x0, y0 = 194, 345, 736, 23
        draw.text((80, 124), location, font=typeface(33), fill=FOAM)
        draw.multiline_text(
            (74, 238),
            "A beat in\nthe water",
            font=typeface(106, True),
            fill=PAPER,
            spacing=0,
        )
        draw.text((80, 556), credit, font=typeface(28), fill=PAPER)
    cells = []
    for index, frame in enumerate(frames):
        x = x0 + (index % 6) * w
        y = y0 + (index // 6) * h
        tile = frame.resize((w, h), Image.Resampling.LANCZOS)
        canvas.paste(tile, (x, y))
        cells.append((x, y, tile))
    return canvas, cells


def render(frames, out, portrait, location, credit):
    base, cells = layout(frames, portrait, location, credit)
    cmd = [
        "ffmpeg",
        "-loglevel",
        "error",
        "-n",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{base.width}x{base.height}",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-an",
        "-vf",
        "scale=out_color_matrix=bt709,format=yuv420p",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-c:v",
        "libx264",
        "-crf",
        "17",
        "-preset",
        "veryfast",
        "-movflags",
        "+faststart",
        str(out),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
        for number in range(FPS * DURATION):
            time = number / FPS
            frame = base.copy()
            index = int((time - START) // STEP)
            if START <= time < START + COUNT * STEP:
                x, y, tile = cells[index]
                phase = (time - START - index * STEP) / STEP
                # A traveling frame border keeps the sea and the horizon visible.
                strength = 1 - 0.65 * phase
                edge = tuple(
                    round(a * strength + b * (1 - strength))
                    for a, b in zip(PAPER, FOAM)
                )
                border = ImageDraw.Draw(frame)
                border.rectangle(
                    (x + 2, y + 2, x + tile.width - 3, y + tile.height - 3),
                    outline=edge,
                    width=5,
                )
                border.rectangle(
                    (
                        x + 4,
                        y + tile.height - 10,
                        x + tile.width - 5,
                        y + tile.height - 5,
                    ),
                    fill=edge,
                )
            encoder.stdin.write(frame.tobytes())
        encoder.stdin.close()
        if encoder.wait():
            raise RuntimeError(f"Could not encode {out.name}")


def accent_mix(music, output, levels):
    mix, rate = sf.read(music, always_2d=True)
    if mix.shape[1] != 2 or len(mix) < DURATION * rate:
        raise ValueError("Supply a stereo score of at least six seconds.")
    rng = np.random.default_rng(724)
    for i, level in enumerate(levels):
        start = round((START + i * STEP) * rate)
        t = np.arange(round(0.19 * rate)) / rate
        pitch = [294, 440, 330, 349, 294, 220][i % 6]
        body = np.sin(2 * np.pi * pitch * t) + 0.27 * np.sin(
            2 * np.pi * 2.39 * pitch * t
        )
        # Faster changes open the noisy part of the strike and increase its weight.
        noise = rng.normal(0, 1, len(t))
        brush = np.diff(noise, prepend=0.0) * (0.05 + 0.16 * level) * np.exp(-t / 0.019)
        strike = (body * np.exp(-t / 0.039) + brush) * np.minimum(1, t / 0.0025)
        strike *= (0.035 + level * 0.080) * (1.15 if i % 6 == 0 else 1.0)
        pan = 0.25 + 0.5 * (i % 6) / 5
        mix[start : start + len(t)] += strike[:, None] * np.sqrt([1 - pan, pan])
    peak = np.abs(mix).max()
    if peak > 0.91:
        mix *= 0.91 / peak
    sf.write(output, mix, rate, subtype="PCM_24")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clip", type=Path, required=True)
    parser.add_argument("--start", type=float, default=0)
    parser.add_argument("--music", type=Path, required=True)
    parser.add_argument("--location", required=True)
    parser.add_argument("--credit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    targets = [
        args.output / name
        for name in ("waves-opener-wide.mp4", "waves-opener-short.mp4", "waves.wav")
    ]
    if any(path.exists() for path in targets):
        parser.error("Use an output directory without existing renders.")
    with TemporaryDirectory(dir=args.output) as temp:
        scratch = Path(temp)
        frames = sample(args.clip, args.start, scratch)
        for path, portrait in zip(targets[:2], (False, True)):
            render(frames, scratch / path.name, portrait, args.location, args.credit)
        accent_mix(args.music, scratch / targets[2].name, energies(frames))
        for path in targets:
            (scratch / path.name).replace(path)


if __name__ == "__main__":
    main()
