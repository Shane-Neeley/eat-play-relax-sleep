#!/usr/bin/env python3
"""Cut four silent picture stems for Keep That Part from independently supplied footage.

The EDL is for the two original Los Cóbanos shots. Pass the 720x1280 tail-slap
take and the 848x478 breach take as local inputs. Run with Python 3 and FFmpeg
with libx264; source files and outputs are never bundled with this recipe.

    python whale_cut.py --tail tail.mp4 --breach breach.mp4 --out build/whales

The 133-frame solo goes at full-film [1867, 2000), the two 60-frame cutaways at
[0, 60) and [1067, 1127). The separate 703-frame vertical EDL starts at the
jingle cut's frame zero. Keep its soundtrack at its original sample length.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import subprocess
import tempfile

FPS = 30
PAPER = "0xece4d0"


@dataclass(frozen=True)
class View:
    camera: str
    start: float
    speed: float
    # Width, height, start x/y and end x/y, in original-camera pixels.
    window: tuple[int, int, int, int, int, int]


@dataclass(frozen=True)
class Shot:
    frames: int
    layout: str
    views: tuple[View, ...]


def tail(at, speed=0.5, window=(720, 1280, 0, 0, 0, 0)):
    return View("tail", at, speed, window)


def breach(at, window, speed=1.0):
    return View("breach", at, speed, window)


def single(n, view):
    return Shot(n, "single", (view,))


def diptych(n, at, delay, cx, finish):
    # Two actual times from one breach. The second photograph catches up to
    # the landing after the first has shown the splash and distant shoreline.
    return Shot(
        n,
        "diptych",
        (
            breach(at, (510, 456, cx, 7, finish, 8)),
            breach(at - delay, (472, 420, cx + 12, 18, finish + 12, 18)),
        ),
    )


SHOTS = {
    # The first hit establishes the full-bodied breach. Section changes follow
    # the scored wood rolls at 63.7611 and 65.3333 seconds (local frames 46/93).
    "solo": [
        single(46, breach(69.889, (604, 340, 0, 14, 29, 18))),
        Shot(
            47,
            "triptych",
            (
                tail(25.055, 0.50, (716, 1154, 2, 124, 2, 124)),
                tail(25.363, 0.50, (716, 1154, 2, 124, 2, 124)),
                tail(25.674, 0.50, (716, 1154, 2, 124, 2, 124)),
            ),
        ),
        # Landing at 33.7–33.8s answers the strong closing strike at local 123.
        single(40, breach(32.698, (568, 320, 89, 45, 95, 44))),
    ],
    "open": [single(60, breach(16.492, (582, 328, 0, 16, 49, 27)))],
    "verse": [single(60, tail(12.017, 1.0, (714, 402, 2, 583, 2, 612)))],
    "vertical": [
        single(79, tail(25.866, 0.50)),
        diptych(100, 16.257, 0.71, 22, 88),
        single(100, tail(12.000, 0.50, (660, 1174, 15, 96, 24, 100))),
        single(133, tail(16.150, 0.50, (680, 1208, 8, 50, 24, 60))),
        diptych(107, 69.558, 0.80, 12, 72),
        single(119, tail(25.600, 0.50)),
        single(65, tail(28.246, 1.0, (688, 1224, 14, 46, 14, 46))),
    ],
}


def run(*parts):
    return subprocess.run(
        [str(p) for p in parts], check=True, capture_output=True, text=True
    )


def properties(path, count=False):
    args = ["ffprobe", "-v", "error"]
    if count:
        args += ["-count_frames"]
    args += [
        "-show_entries",
        "stream=codec_type,width,height,r_frame_rate,nb_read_frames",
        "-of",
        "json",
        path,
    ]
    return json.loads(run(*args).stdout)["streams"]


def view_filter(v, size, n):
    src_w, src_h, x0, y0, x1, y1 = v.window
    dur = n / FPS
    # Quantize once to a 30 Hz timeline after real source time is remapped.
    pan = f"min(t/{dur:.9f},1)"
    crop = f"crop={src_w}:{src_h}:'{x0}+({x1}-{x0})*{pan}':'{y0}+({y1}-{y0})*{pan}'"
    return (
        f"setpts=(PTS-STARTPTS)/{v.speed},fps={FPS},{crop},"
        f"scale={size[0]}:{size[1]}:flags=lanczos,setsar=1,format=yuv420p,"
        f"trim=end_frame={n},setpts=N/({FPS}*TB)"
    )


def encode(sources, name, shots, output):
    wide = (1920, 1080)
    vertical = (1080, 1920)
    canvas = vertical if name == "vertical" else wide
    inputs = []
    filters = []
    counter = 0
    for number, shot in enumerate(shots):
        if shot.layout == "triptych":
            panels = [(616, 994)] * 3
        elif shot.layout == "diptych":
            panels = [(1080, 954)] * 2
        else:
            panels = [canvas]
        labels = []
        for v, size in zip(shot.views, panels):
            inputs += [
                "-ss",
                str(v.start),
                "-t",
                f"{shot.frames / FPS * v.speed + 0.16:.8f}",
                "-i",
                sources[v.camera],
            ]
            label = f"v{counter}"
            filters.append(f"[{counter}:v]{view_filter(v, size, shot.frames)}[{label}]")
            labels.append(f"[{label}]")
            counter += 1
        if shot.layout == "triptych":
            # A thin warm mounting board separates three moving frames from
            # a single slap, read left to right at three successive phases.
            comp = f"xstack=inputs=3:layout=0_0|633_0|1266_0:fill={PAPER},pad=1920:1080:19:43:color={PAPER}"
        elif shot.layout == "diptych":
            comp = f"xstack=inputs=2:layout=0_0|0_966:fill={PAPER}"
        else:
            comp = "null"
        filters.append("".join(labels) + comp + f"[s{number}]")
    labels = "".join(f"[s{i}]" for i in range(len(shots)))
    filters.append(labels + f"concat=n={len(shots)}:v=1:a=0,fps={FPS},setsar=1[movie]")
    total = sum(s.frames for s in shots)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        staged = Path(temp) / "video.mp4"
        run(
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-filter_complex_threads",
            "3",
            *inputs,
            "-filter_complex",
            ";".join(filters),
            "-map",
            "[movie]",
            "-an",
            "-map_metadata",
            "-1",
            "-frames:v",
            total,
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "17",
            "-pix_fmt",
            "yuv420p",
            "-colorspace",
            "bt709",
            "-color_trc",
            "bt709",
            "-color_primaries",
            "bt709",
            "-video_track_timescale",
            "30000",
            "-movflags",
            "+faststart",
            staged,
        )
        streams = properties(staged, count=True)
        if len(streams) != 1:
            raise RuntimeError(f"{name} needs one silent picture stream")
        info = streams[0]
        if (
            (info["width"], info["height"]) != canvas
            or info["r_frame_rate"] != "30/1"
            or int(info["nb_read_frames"]) != total
        ):
            raise RuntimeError(f"{name} failed frame verification: {info}")
        staged.replace(output)
        print(f"{output.name}  {canvas[0]}×{canvas[1]}  {total} frames", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tail", required=True, type=Path)
    parser.add_argument("--breach", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--only", choices=SHOTS)
    a = parser.parse_args()
    inputs = {"tail": a.tail, "breach": a.breach}
    for k, dimensions in [("tail", (720, 1280)), ("breach", (848, 478))]:
        video = next(s for s in properties(inputs[k]) if s["codec_type"] == "video")
        if (video["width"], video["height"]) != dimensions:
            raise ValueError(
                f"{k} requires the original {dimensions[0]}×{dimensions[1]} camera framing"
            )
    a.out.mkdir(parents=True, exist_ok=True)
    for name in [a.only] if a.only else SHOTS:
        encode(inputs, name, SHOTS[name], a.out / f"whale-{name}.mp4")


if __name__ == "__main__":
    main()
