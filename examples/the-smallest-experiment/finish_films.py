"""Finish the three science films. Requires FFmpeg/ffprobe, Pillow and NumPy.

Run from any directory, supplying source directories and an output directory:
    python finish_films.py --pictures rendered-scenes --music rendered-score/audio \
        --voice takes --output finished
Titles, scripts and intended entrance times live in films.json beside this file.
The voice directory contains narration-01.wav through narration-13.wav, in
script order. Each film has a 32-second body. Supply --brand-audio to append
a sung closing signature and a matching end card. Use --waves-opener-wide
and --waves-opener-short for finished, precredited opening sequences. The
optional raw whale clip/still mode requires the original credit and location.
Use --only suite with the original suite master for the 96-second instrumental.
"""

import argparse
import io
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter

RATE = 48000
DURATION = 32
FILMS = ("waves", "plate", "seeds")
PORTRAIT = (1080, 1920)
WIDTH, HEIGHT = 1920, 1080
CREAM = (247, 241, 220)
ACCENTS = {"waves": (163, 217, 211), "plate": (173, 219, 194), "seeds": (255, 196, 139)}
DETAILS = {"waves": "Surface detail", "plate": "Grain detail", "seeds": "Seed detail"}
REGIONS = {"waves": (0.52, 0.50), "plate": (0.63, 0.54), "seeds": (0.65, 0.53)}


def ff(*args, input_bytes=None, capture=False):
    command = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostdin",
        "-y",
        *map(str, args),
    ]
    return subprocess.run(
        command,
        input=input_bytes,
        stdout=subprocess.PIPE if capture else None,
        check=True,
    ).stdout


def font(style, size):
    families = {
        "serif": [
            "Georgia.ttf",
            "SourceSerif4-Regular.ttf",
            "LiberationSerif-Regular.ttf",
            "DejaVuSerif.ttf",
        ],
        "sans": [
            "Arial.ttf",
            "SourceSans3-Regular.ttf",
            "LiberationSans-Regular.ttf",
            "DejaVuSans.ttf",
        ],
        "bold": [
            "Arial Bold.ttf",
            "SourceSans3-Semibold.ttf",
            "LiberationSans-Bold.ttf",
            "DejaVuSans-Bold.ttf",
        ],
    }
    for name in families[style]:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def fit_font(texts, style, maximum, width):
    for size in range(maximum, 15, -1):
        face = font(style, size)
        if max(face.getlength(t) for t in texts) <= width:
            return face
    raise ValueError("Title cannot fit")


def decode(path, channels, filtergraph=None):
    filters = ["-af", filtergraph] if filtergraph else []
    raw = ff(
        "-i",
        path,
        *filters,
        "-f",
        "f32le",
        "-ar",
        RATE,
        "-ac",
        channels,
        "pipe:1",
        capture=True,
    )
    return np.frombuffer(raw, dtype="<f4").reshape(-1, channels)


def trimmed_voice(path):
    x = decode(path, 1)[:, 0].copy()
    window = RATE // 100
    blocks = np.pad(x, (0, (-len(x)) % window)).reshape(-1, window)
    rms = np.sqrt(np.mean(blocks**2, axis=1))
    voiced = np.flatnonzero(rms > max(0.0018, 0.027 * rms.max()))
    if len(voiced) == 0:
        raise ValueError(f"No speech detected in {path.name}")
    start = max(0, (voiced[0] - 3) * window)
    end = min(len(x), (voiced[-1] + 5) * window)
    x = x[start:end]
    # Match the mean-square level of active speech, and protect sharp plosives.
    active = rms[rms > max(0.002, 0.10 * rms.max())]
    x *= 0.157 / max(float(np.sqrt(np.mean(active**2))), 0.005)
    x = 0.79 * np.tanh(x / 0.79)
    fade = min(240, len(x) // 2)
    x[:fade] *= np.linspace(0, 1, fade)
    x[-fade:] *= np.linspace(1, 0, fade)
    return x


def mix_and_time(name, lines, paths, music_path, tmp, tag_path=None):
    voice = [trimmed_voice(p) for p in paths]
    lengths = np.array([len(x) / RATE for x in voice])
    starts = np.array([p[0] for p in lines], dtype=float)
    # Backward pass protects the ending; forward pass keeps all lines separate.
    latest = DURATION - 0.21
    for i in reversed(range(len(starts))):
        starts[i] = min(starts[i], latest - lengths[i])
        latest = starts[i] - 0.12
    starts[0] = max(0.12, starts[0])
    for i in range(1, len(starts)):
        starts[i] = max(starts[i], starts[i - 1] + lengths[i - 1] + 0.12)
    if starts[-1] + lengths[-1] > DURATION:
        raise ValueError("Narration exceeds running time")
    filt = "treble=f=5200:g=-1.5:t=q:w=0.707" if name == "seeds" else None
    music = decode(music_path, 2, filt)
    if len(music) != RATE * DURATION:
        raise ValueError("Expected exactly 32 seconds of music")
    grid = np.arange(len(music)) / RATE
    level = np.zeros(len(music))
    speaker = np.zeros(len(music))
    timings = []
    for (_unused, text), start, clip in zip(lines, starts, voice):
        i = round(start * RATE)
        end = (i + len(clip)) / RATE
        speaker[i : i + len(clip)] = clip
        # Smoothly reach a 7 dB duck shortly before the first syllable and
        # give the groove back within a third of a second after the last.
        shape = np.interp(
            grid,
            [start - 0.13, start, start + 0.015, end, end + 0.32],
            [0, 0.88, 1, 1, 0],
        )
        level = np.maximum(level, shape)
        timings.append((i / RATE, end, text))
    mix = music * 10 ** (-7 * level[:, None] / 20) + speaker[:, None]
    peak = np.max(np.abs(mix))
    if peak > 0.89:
        mix *= 0.89 / peak
    if tag_path:
        tag = decode(tag_path, 2)
        if len(tag) < 1 or len(tag) > 15 * RATE:
            raise ValueError("Expected a sonic tag of up to 15 seconds")
        mix = np.concatenate([mix, tag])
        timings.append((DURATION, len(mix) / RATE, "♪ Fort Rock Media ♪"))
    wave = tmp / (name + "-mix.wav")
    ff(
        "-f",
        "f32le",
        "-ar",
        RATE,
        "-ac",
        2,
        "-i",
        "pipe:0",
        "-c:a",
        "pcm_s24le",
        wave,
        input_bytes=mix.astype("<f4").tobytes(),
    )
    return wave, timings


def srt_time(seconds):
    millis = round(seconds * 1000)
    return f"00:00:{millis // 1000:02},{millis % 1000:03}"


def wrap(text, face, width):
    lines = []
    part = ""
    for word in text.split():
        candidate = (part + " " + word).strip()
        if part and face.getlength(candidate) > width:
            lines.append(part)
            part = word
        else:
            part = candidate
    return [*lines, part]


def tile(w, h):
    return Image.new("RGBA", (w, h))


def scrim(w, h, height_decay, width_decay, opacity):
    x = np.linspace(0, 1, w)
    y = np.linspace(0, 1, h)

    # Smoothstep gives the transparent edge a gentle roll along both axes.
    def falloff(z, solid):
        v = np.clip((z - solid) / (1 - solid), 0, 1)
        return 1 - v * v * (3 - 2 * v)

    mask = (
        opacity * falloff(x, width_decay)[None, :] * falloff(y, height_decay)[:, None]
    ).astype("uint8")
    im = Image.new("RGBA", (w, h), (5, 10, 11, 0))
    im.putalpha(Image.fromarray(mask))
    return im


def title_tile(name, film):
    im = scrim(880, 335, 0.48, 0.60, 188)
    d = ImageDraw.Draw(im)
    x = 78
    face = fit_font(film["display_title"], "serif", 80, WIDTH * 0.31)
    d.text(
        (x, 52),
        "THE SMALLEST EXPERIMENT",
        font=font("bold", 22),
        fill=ACCENTS[name],
        anchor="lt",
    )
    for j, line in enumerate(film["display_title"]):
        d.text((x, 92 + j * (face.size + 5)), line, font=face, fill=CREAM, anchor="lt")
    return im


def caption_tile(text, portrait):
    if portrait:
        im = tile(1080, 275)
        face = font("bold", 42)
        lines = wrap(text, face, 818)
        top = 24
        left = 67
    else:
        face = font("bold", 46)
        lines = wrap(text, face, 1280)
        w = min(WIDTH, int(max(face.getlength(s) for s in lines)) + 320)
        im = ImageOps.flip(scrim(w, 245, 0.48, 0.77, 229))
        top = 164 - (len(lines) - 1) * 57
        left = 78
    d = ImageDraw.Draw(im)
    for n, line in enumerate(lines):
        d.text(
            (left, top + n * (face.size + 10)),
            line,
            font=face,
            fill=(252, 249, 239),
            anchor="lt",
            stroke_width=1,
            stroke_fill=(29, 33, 34),
        )
    return im


def portrait_furniture(name, film):
    im = tile(*PORTRAIT)
    d = ImageDraw.Draw(im)
    d.text(
        (67, 85),
        "THE SMALLEST EXPERIMENT",
        font=font("bold", 25),
        fill=ACCENTS[name],
        anchor="lt",
    )
    f = fit_font(film["display_title"], "serif", 72, 830)
    for i, line in enumerate(film["display_title"]):
        d.text((62, 139 + i * 78), line, font=f, fill=CREAM, anchor="lt")
    d.text(
        (67, 979), DETAILS[name], font=font("sans", 29), fill=ACCENTS[name], anchor="lt"
    )
    return im


def save_srt(path, timings):
    blocks = [
        f"{i}\n{srt_time(start)} --> {srt_time(end)}\n{text}\n"
        for i, (start, end, text) in enumerate(timings, 1)
    ]
    path.write_text("\n".join(blocks), encoding="utf-8")


def brand_card(picture, name, portrait):
    raw = ff(
        "-ss",
        "31.8",
        "-i",
        picture,
        "-frames:v",
        1,
        "-f",
        "image2pipe",
        "-c:v",
        "png",
        "pipe:1",
        capture=True,
    )
    scene = Image.open(io.BytesIO(raw)).convert("RGB")
    size = PORTRAIT if portrait else (WIDTH, HEIGHT)
    image = ImageOps.fit(scene, size, centering=(0.63, 0.50)).filter(
        ImageFilter.GaussianBlur(4)
    )
    image = Image.blend(image, Image.new("RGB", size, (7, 15, 17)), 0.72)
    d = ImageDraw.Draw(image)
    x = 68 if portrait else 118
    y = 710 if portrait else 425
    face = fit_font(
        ["Fort Rock Media"], "serif", 100 if portrait else 128, size[0] * 0.85
    )
    d.text(
        (x, y - 58),
        "THE SMALLEST EXPERIMENT",
        font=font("bold", 25 if portrait else 28),
        fill=ACCENTS[name],
        anchor="lt",
    )
    d.text((x - 3, y), "Fort Rock Media", font=face, fill=CREAM, anchor="lt")
    d.text(
        (x, 1490 if portrait else 937),
        "♪ Fort Rock Media ♪",
        font=font("bold", 42),
        fill=CREAM,
        anchor="lt",
    )
    return image


def render_film(args, tmp, name, film, picture, wave, srt, timings, portrait):
    stem = name + ("-short" if portrait else "")
    target = args.output / (stem + ".mp4")
    inputs = ["-i", picture, "-i", wave, "-i", srt]
    filters = []
    if portrait:
        cx, cy = REGIONS[name]
        filters += [
            "[0:v]split=2[field_src][detail_src]",
            "[field_src]scale=1080:608:flags=lanczos,pad=1080:1920:0:322:color=0x0c1416[field]",
            f"[detail_src]crop=840:322:iw*{cx}-420:ih*{cy}-161,scale=1080:414:flags=lanczos[detail]",
            "[field][detail]overlay=0:1024[base]",
        ]
    else:
        filters += ["[0:v]setsar=1[base]"]
    runtime = timings[-1][1] if args.brand_audio else DURATION
    filters.append(
        f"[base]tpad=stop_mode=clone:stop_duration={runtime - DURATION:.6f}[extended]"
    )
    imgs = 0
    previous = "extended"

    def overlay(im, x, y, start=None, end=None):
        nonlocal imgs, previous
        path = tmp / f"{stem}-{imgs}.png"
        im.save(path)
        inputs.extend(["-i", path])
        index = imgs + 3
        new = f"o{imgs}"
        expr = "" if start is None else f":enable='gte(t,{start:.5f})*lt(t,{end:.5f})'"
        filters.append(f"[{previous}][{index}:v]overlay={x}:{y}{expr}[{new}]")
        previous = new
        imgs += 1

    opener = (
        (args.waves_opener_short if portrait else args.waves_opener_wide)
        if name == "waves"
        else None
    )

    def supplied_opener(path):
        nonlocal imgs, previous
        seconds = float(
            subprocess.check_output(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-select_streams",
                    "v:0",
                    "-show_entries",
                    "stream=duration",
                    "-of",
                    "csv=p=0",
                    str(path),
                ],
                text=True,
            ).strip()
        )
        if not 0 < seconds < DURATION - 4.5:
            raise ValueError("Opening sequence duration out of range")
        dimensions = "1080:1920" if portrait else "1920:1080"
        idx = imgs + 3
        inputs.extend(["-i", path])
        imgs += 1
        filters.append(
            f"[{idx}:v]setpts=PTS-STARTPTS,fps=30,scale={dimensions}:flags=lanczos,setsar=1[opener]"
        )
        filters.append(
            f"[{previous}][opener]overlay=0:0:enable='lt(t,{seconds:.5f})'[with_opener]"
        )
        previous = "with_opener"
        return seconds

    if portrait:
        overlay(portrait_furniture(name, film), 0, 0)
        if opener:
            end = supplied_opener(opener)
            cue = Image.new("RGBA", (319, 58), (8, 23, 27, 238))
            ImageDraw.Draw(cue).text(
                (18, 12),
                "Ripple simulation",
                font=font("bold", 31),
                fill=ACCENTS[name],
                anchor="lt",
            )
            overlay(cue, 58, 353, end, end + 3)

        elif name == "waves" and (args.whale_clip or args.whale_image):
            end = 2.70
            if args.whale_clip:
                idx = imgs + 3
                inputs.extend(["-i", args.whale_clip])
                imgs += 1
                filters.append(
                    f"[{idx}:v]setpts=PTS-STARTPTS,fps=30,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920[whale]"
                )
                filters.append(
                    f"[{previous}][whale]overlay=0:0:enable='lt(t,{end})'[with_whale]"
                )
                previous = "with_whale"
            else:
                with Image.open(args.whale_image) as original:
                    inset = ImageOps.fit(
                        ImageOps.exif_transpose(original).convert("RGB"),
                        PORTRAIT,
                        Image.Resampling.LANCZOS,
                    )
                overlay(inset, 0, 0, 0, end)
            label = scrim(1000, 285, 0.43, 0.67, 225)
            d = ImageDraw.Draw(label)
            d.text(
                (67, 99),
                args.whale_location,
                font=font("bold", 43),
                fill=CREAM,
                anchor="lt",
            )
            d.text(
                (67, 159),
                args.whale_credit,
                font=fit_font([args.whale_credit], "sans", 32, 830),
                fill=CREAM,
                anchor="lt",
            )
            overlay(label, 0, 0, 0, end)
            overlay(ImageOps.flip(scrim(1080, 465, 0.46, 0.82, 218)), 0, 1360, 0, end)
            cue = Image.new("RGBA", (319, 58), (8, 23, 27, 238))
            ImageDraw.Draw(cue).text(
                (18, 12),
                "Ripple simulation",
                font=font("bold", 31),
                fill=ACCENTS[name],
                anchor="lt",
            )
            overlay(cue, 58, 353, end, 6.4)
    else:
        start = supplied_opener(opener) if opener else 0
        overlay(title_tile(name, film), 0, 0, start, start + 4.5)
    for start, end, text in timings:
        if start >= DURATION:
            overlay(brand_card(picture, name, portrait), 0, 0, start, end)
            continue
        overlay(
            caption_tile(text, portrait),
            0,
            1463 if portrait else HEIGHT - 245,
            start,
            end,
        )
    filters.append(
        f"[{previous}]setsar=1,format=yuv420p,setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709[finished]"
    )
    out = tmp / (stem + ".mp4")
    ff(
        *inputs,
        "-filter_complex_threads",
        "3",
        "-filter_complex",
        ";".join(filters),
        "-map",
        "[finished]",
        "-map",
        "1:a",
        "-map",
        "2:s",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-threads",
        "5",
        "-crf",
        "17",
        "-c:a",
        "aac",
        "-b:a",
        "256k",
        "-c:s",
        "mov_text",
        "-metadata:s:s:0",
        "language=eng",
        "-metadata:s:s:0",
        "title=English",
        "-disposition:s:0",
        "0",
        "-t",
        runtime,
        "-movflags",
        "+faststart",
        out,
    )
    os.replace(out, target)


def render_suite(args, tmp):
    # Native silent pictures in sequence; its soundtrack is the exact suite
    # master used in the production record, encoded once for MP4 playback.
    files = tmp / "suite-inputs.ffconcat"
    files.write_text(
        "ffconcat version 1.0\n"
        + "".join(
            "file '"
            + str((args.pictures / (n + ".mp4")).resolve()).replace("'", "'\\''")
            + "'\n"
            for n in FILMS
        )
    )
    out = tmp / "suite-instrumental.mp4"
    ff(
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        files,
        "-i",
        args.music / "the-smallest-experiment.wav",
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "320k",
        "-t",
        96,
        "-movflags",
        "+faststart",
        out,
    )
    os.replace(out, args.output / out.name)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("pictures", "music", "output"):
        p.add_argument("--" + arg, type=Path, required=True)
    p.add_argument("--voice", type=Path)
    p.add_argument("--films", type=Path, default=Path(__file__).with_name("films.json"))
    p.add_argument(
        "--only", nargs="+", choices=(*FILMS, "suite"), default=[*FILMS, "suite"]
    )
    p.add_argument("--format", choices=["both", "wide", "short"], default="both")
    p.add_argument("--whale-image", type=Path)
    p.add_argument(
        "--waves-opener-wide",
        type=Path,
        help="Precredited finished 16:9 opening sequence; original pixels and duration are preserved.",
    )
    p.add_argument(
        "--waves-opener-short",
        type=Path,
        help="Precredited finished 9:16 opening sequence.",
    )
    p.add_argument("--whale-clip", type=Path)
    p.add_argument("--brand-audio", type=Path)
    p.add_argument("--whale-location", default="")
    p.add_argument("--whale-credit")
    args = p.parse_args()
    if any(n in args.only for n in FILMS) and not args.voice:
        p.error("Release films require --voice")
    if (args.whale_image or args.whale_clip) and (
        not args.whale_credit or not args.whale_location
    ):
        p.error("Footage use requires a location and credit")
    args.output.mkdir(parents=True, exist_ok=True)
    data = json.loads(args.films.read_text())
    offset = 0
    with tempfile.TemporaryDirectory(dir=args.output, prefix=".finish-") as work:
        tmp = Path(work)
        for name in FILMS:
            film = data[name]
            count = len(film["lines"])
            nums = range(offset + 1, offset + 1 + count)
            offset += count
            if name not in args.only:
                continue
            paths = [args.voice / f"narration-{i:02}.wav" for i in nums]
            wave, times = mix_and_time(
                name,
                film["lines"],
                paths,
                args.music / (name + ".wav"),
                tmp,
                args.brand_audio,
            )
            srt = tmp / (name + ".srt")
            save_srt(srt, times)
            for portrait in (
                [False, True] if args.format == "both" else [args.format == "short"]
            ):
                render_film(
                    args,
                    tmp,
                    name,
                    film,
                    args.pictures / (name + ".mp4"),
                    wave,
                    srt,
                    times,
                    portrait,
                )
                if portrait:
                    shutil.copyfile(srt, args.output / (name + "-short.srt"))
            shutil.copyfile(srt, args.output / srt.name)
            print(name, [(round(a, 2), round(b, 2)) for a, b, _ in times], flush=True)
        if "suite" in args.only:
            render_suite(args, tmp)


if __name__ == "__main__":
    main()
