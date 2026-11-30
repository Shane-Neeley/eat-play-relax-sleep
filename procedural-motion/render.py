"""Render a deterministic, time-addressable science study against a cue score."""

import argparse
import hashlib
import importlib
import json
import math
import os
import subprocess
import tempfile
import time
from bisect import bisect_right
from pathlib import Path

import numpy as np
from PIL import Image, __version__ as pillow_version


DURATION = 32
DECAYS = {"kick": 0.18, "snare": 0.13, "hook": 0.38, "bass": 0.30}
ROOT = Path(__file__).resolve().parent


class Score:
    """Score seconds map to frame time zero. A new onset can interrupt a tail."""

    def __init__(self, path):
        self.times = {kind: [] for kind in DECAYS}
        self.velocities = {kind: [] for kind in DECAYS}
        if path is None:
            return
        score = json.loads(path.read_text())
        if score["duration"] != DURATION or not isinstance(score["events"], list):
            raise ValueError(f"expected a {DURATION}-second score with an events array")
        for event in sorted(score["events"], key=lambda entry: entry["time"]):
            kind = event["kind"]
            t = float(event["time"])
            velocity = float(event.get("velocity", 1))
            if kind not in DECAYS or not 0 <= velocity <= 1 or not 0 <= t <= DURATION:
                raise ValueError(f"invalid score event {event}")
            if self.times[kind] and t == self.times[kind][-1]:
                self.velocities[kind][-1] = max(velocity, self.velocities[kind][-1])
            else:
                self.times[kind].append(t)
                self.velocities[kind].append(velocity)

    def sample(self, t):
        result = {}
        for kind, decay in DECAYS.items():
            times = self.times[kind]
            i = bisect_right(times, t) - 1
            result[kind] = (
                self.velocities[kind][i] * math.exp(-(t - times[i]) / decay)
                if i >= 0
                else 0.0
            )
        return result


def size(text):
    try:
        w, h = map(int, text.lower().split("x"))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected WIDTHxHEIGHT") from exc
    if w <= 0 or h <= 0 or w % 2 or h % 2 or w * 9 != h * 16:
        raise argparse.ArgumentTypeError(
            "use even 16:9 dimensions, e.g. 960x540 or 1920x1080"
        )
    return w, h


def digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest()


def encode(args, scene, score, output):
    w, h = args.size
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pixel_format",
        "rgb24",
        "-video_size",
        f"{w}x{h}",
        "-framerate",
        str(args.fps),
        "-i",
        "pipe:0",
        "-an",
        "-vf",
        "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
        "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=limited",
        "-c:v",
        "libx264",
        "-threads",
        "4",
        "-preset",
        "veryfast",
        "-crf",
        "16",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-colorspace",
        "bt709",
        "-color_range",
        "tv",
        "-movflags",
        "+faststart",
        str(output),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        try:
            for n in range(DURATION * args.fps):
                t = n / args.fps
                frame = scene.frame(t, score.sample(t))
                if frame.shape != (h, w, 3) or frame.dtype != np.uint8:
                    raise ValueError(
                        "scene must return a height × width × 3 uint8 RGB frame"
                    )
                proc.stdin.write(memoryview(np.ascontiguousarray(frame)))
            proc.stdin.close()
            if proc.wait():
                raise RuntimeError("FFmpeg could not encode the film")
        finally:
            if proc.poll() is None:
                proc.kill()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", choices=("waves", "plate", "seeds"))
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--cues", type=Path, help="32-second score JSON")
    source.add_argument(
        "--study", action="store_true", help="timing study with every audio cue at zero"
    )
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--size", type=size, default=(1920, 1080))
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--seed", type=int, default=17)
    parser.add_argument(
        "--still", type=float, help="render one PNG at this time in seconds"
    )
    args = parser.parse_args()
    if args.fps < 1 or args.seed < 0:
        parser.error("fps must be positive and seed must be nonnegative")
    if args.still is not None and not 0 <= args.still < DURATION:
        parser.error("still time is outside the film")
    suffix = ".mp4" if args.still is None else ".png"
    if args.out.suffix.lower() != suffix:
        parser.error(f"expected an output ending in {suffix}")
    score = Score(args.cues)
    scene = importlib.import_module(f"scenes.{args.scene}").Scene(*args.size, args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.out.parent) as tmp:
        path = Path(tmp) / args.out.name
        started = time.monotonic()
        if args.still is not None:
            Image.fromarray(scene.frame(args.still, score.sample(args.still))).save(
                path
            )
        else:
            encode(args, scene, score, path)
        elapsed = time.monotonic() - started
        record = {
            "renderer": "eprs.procedural-motion/v1",
            "scene": args.scene,
            "seed": args.seed,
            "size": args.size,
            "fps": args.fps,
            "duration": DURATION,
            "still_time": args.still,
            "elapsed_seconds": round(elapsed, 3),
            "cue_sha256": digest(args.cues) if args.cues else None,
            "source_sha256": {
                name: digest(ROOT / name)
                for name in ("render.py", f"scenes/{args.scene}.py")
            },
            "numpy": np.__version__,
            "pillow": pillow_version,
            "output_sha256": digest(path),
        }
        if args.still is None:
            record["encoder"] = subprocess.check_output(
                ["ffmpeg", "-version"], text=True
            ).splitlines()[0]
        receipt = Path(tmp) / "receipt.json"
        receipt.write_text(json.dumps(record, indent=2) + "\n")
        os.replace(path, args.out)
        os.replace(receipt, args.out.with_suffix(args.out.suffix + ".json"))
        print(f"Rendered {args.out} in {elapsed:.2f}s", flush=True)


if __name__ == "__main__":
    main()
