"""Cut both music videos from silent 30 fps plates and their original WAV masters."""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FPS = 30
PINE = (19, 52, 43)
PAPER = (246, 234, 203)
ORANGE = (216, 77, 40)
# Each span gives the asset, its first source frame, and the number of frames used.
WIDE = [
    ("whale-open", 0, 60),
    ("landscape-graphics", 60, 1007),
    ("whale-verse", 0, 60),
    ("landscape-graphics", 1127, 740),
    ("whale-solo", 0, 133),
    ("landscape-graphics", 2000, 703),
]
TALL = [
    ("whale-vertical", 0, 101),
    ("portrait-graphics", 101, 99),
    ("whale-vertical", 200, 60),
    ("portrait-graphics", 260, 77),
    ("whale-vertical", 337, 63),
    ("portrait-graphics", 400, 55),
    ("whale-vertical", 455, 53),
    ("portrait-graphics", 508, 54),
    ("whale-vertical", 562, 63),
    ("portrait-graphics", 625, 78),
]


def timestamp(seconds):
    ms = round(1000 * seconds)
    return (
        f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"
    )


def write_captions(cues, path, short):
    start = 30 * 4 * 60 / 108 if short else 0
    selected = [line for line in cues if line["start"] >= start]
    blocks = [
        f"{i}\n{timestamp(line['start'] - start)} --> {timestamp(line['end'] - start)}\n{line['text']}\n"
        for i, line in enumerate(selected, 1)
    ]
    path.write_text("\n".join(blocks), encoding="utf-8")


def typeface(size):
    for name in (
        "Impact.ttf",
        "Anton-Regular.ttf",
        "DejaVuSansCondensed-Bold.ttf",
        "DejaVuSans-Bold.ttf",
    ):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def type_stamp(path, short):
    size = (1080, 1920) if short else (1920, 1080)
    image = Image.new("RGBA", size)
    draw = ImageDraw.Draw(image)
    x, y = (62, 210) if short else (82, 69)
    scale = 1.25 if short else 1

    def at(dx, dy):
        return (x + round(dx * scale), y + round(dy * scale))

    def rectangle(a, b, fill):
        draw.rectangle([at(*a), at(*b)], fill)

    rectangle((2, 2), (274, 40), ORANGE)
    draw.text(
        at(12, 7),
        "FORT ROCK MEDIA",
        font=typeface(round(27 * scale)),
        fill=PAPER,
        anchor="lt",
    )
    for word, y0 in (("KEEP THAT", 47), ("PART", 131)):
        font = typeface(round(76 * scale))
        box = font.getbbox(word, anchor="lt")
        width = round(box[2] / scale) + 27
        rectangle((0, y0), (width, y0 + 83), PINE)
        draw.text(
            at(11, y0 + 5), word, font=font, fill=PAPER, anchor="lt", stroke_width=0
        )
    image.save(path)


def inspect_plate(path):
    probe = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width,height,r_frame_rate,nb_frames",
                "-of",
                "json",
                str(path),
            ]
        )
    )
    return probe["streams"][0]


def render(plates, master, out, cues, short, replace):
    width, height = (1080, 1920) if short else (1920, 1080)
    name = "keep-that-part-short" if short else "keep-that-part-film"
    spans = TALL if short else WIDE
    destination = out / (name + ".mp4")
    if destination.exists() and not replace:
        raise FileExistsError(destination)
    if not master.is_file():
        raise FileNotFoundError(master)
    for asset in {asset for asset, _, _ in spans}:
        details = inspect_plate(plates / f"{asset}.mp4")
        if (details["width"], details["height"], details["r_frame_rate"]) != (
            width,
            height,
            "30/1",
        ):
            raise ValueError(f"Wrong dimensions or frame rate in {asset}: {details}")
        needed = max(first + length for key, first, length in spans if key == asset)
        if int(details["nb_frames"]) < needed:
            raise ValueError(f"{asset} needs at least {needed} frames")

    with tempfile.TemporaryDirectory(dir=out) as scratch:
        directory = Path(scratch)
        stamp = directory / "title.png"
        subtitle = directory / (name + ".srt")
        encoded = directory / "encode.mp4"
        type_stamp(stamp, short)
        write_captions(cues, subtitle, short)
        common = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin"]
        cmd = common + [
            "-f",
            "rawvideo",
            "-pix_fmt",
            "yuv420p",
            "-video_size",
            f"{width}x{height}",
            "-framerate",
            str(FPS),
            "-i",
            "pipe:0",
            "-i",
            str(master),
            "-i",
            str(subtitle),
            "-map",
            "0:v",
            "-map",
            "1:a:0",
            "-map",
            "2:s",
            "-c:s",
            "mov_text",
            "-metadata:s:s:0",
            "language=eng",
            "-metadata:s:s:0",
            "handler_name=English lyrics",
            "-c:v",
            "libx264",
            "-threads",
            "5",
            "-preset",
            "veryfast",
            "-crf",
            "17",
            "-colorspace",
            "bt709",
            "-color_trc",
            "bt709",
            "-color_primaries",
            "bt709",
            "-c:a",
            "aac",
            "-b:a",
            "320k",
            "-ar",
            "48000",
            "-movflags",
            "+faststart",
            str(encoded),
        ]
        encoder = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        try:
            for idx, (asset, first, frames) in enumerate(spans):
                # Selecting by decoded frame index avoids timestamp rounding at each cut.
                source = common + ["-i", str(plates / (asset + ".mp4"))]
                trim = f"trim=start_frame={first}:end_frame={first + frames},setpts=PTS-STARTPTS"
                if idx == 0:
                    chain = (
                        f"[0:v]{trim}[clip];[clip][1:v]overlay=0:0:"
                        "eof_action=repeat,format=yuv420p[v]"
                    )
                    source += [
                        "-i",
                        str(stamp),
                        "-filter_complex",
                        chain,
                        "-map",
                        "[v]",
                    ]
                else:
                    source += ["-map", "0:v", "-vf", trim + ",format=yuv420p"]
                subprocess.run(
                    source
                    + [
                        "-an",
                        "-frames:v",
                        str(frames),
                        "-pix_fmt",
                        "yuv420p",
                        "-threads",
                        "2",
                        "-f",
                        "rawvideo",
                        "pipe:1",
                    ],
                    stdout=encoder.stdin,
                    check=True,
                )
            encoder.stdin.close()
            if encoder.wait() != 0:
                raise RuntimeError("Final video encode failed")
        except BaseException:
            encoder.kill()
            encoder.wait()
            raise
        actual = inspect_plate(encoded)
        if int(actual["nb_frames"]) != sum(n for _, _, n in spans):
            raise ValueError(f"Unexpected output frame count {actual}")
        encoded.replace(destination)
        subtitle.replace(out / subtitle.name)
    print(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plates", type=Path, required=True)
    parser.add_argument("--master", type=Path, required=True)
    parser.add_argument("--jingle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--only", choices=["film", "short"])
    parser.add_argument("--replace", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    cues = json.loads(Path(__file__).with_name("captions.json").read_text())
    for short in [False, True]:
        if args.only and args.only != ("short" if short else "film"):
            continue
        render(
            args.plates,
            args.jingle if short else args.master,
            args.output,
            cues,
            short,
            args.replace,
        )


if __name__ == "__main__":
    main()
