"""Cutaways on the EPRS frame clock. Only an explicit scene path runs code."""

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from . import explainer

FPS = explainer.FPS


def add_parser(commands):
    parser = commands.add_parser("learning", help="Build a captioned learning video")
    actions = parser.add_subparsers(dest="learning_command", required=True)
    check = actions.add_parser(
        "check", help="Check evidence, story and caption clock offline"
    )
    render = actions.add_parser(
        "render", help="Make a private review package in a fresh directory"
    )
    for action in (check, render):
        action.add_argument("plan", type=Path)
    render.add_argument(
        "--scenes",
        required=True,
        type=Path,
        help="Trusted .mjs (Three.js) or .py (Pillow)",
    )
    render.add_argument(
        "--mix", type=Path, help="Cleared soundtrack WAV, otherwise a silent draft"
    )
    render.add_argument("--out", type=Path, required=True)


def _phrases(beat, frames):
    words = beat["caption"].split()
    if "starts" in beat:
        starts = beat["starts"]
        if (
            not isinstance(starts, list)
            or len(starts) != len(words)
            or not all(
                type(t) in (int, float) and 0 <= t < frames / FPS for t in starts
            )
        ):
            raise ValueError(
                f"{beat['scene']}: supply one in-beat start in seconds per word"
            )
        ticks = [round(t * FPS) for t in starts]
    else:
        ticks = [i * frames // len(words) for i in range(len(words))]
    if ticks[-1] >= frames or any(a >= b for a, b in zip(ticks, ticks[1:])):
        raise ValueError(
            f"{beat['scene']}: word starts need distinct increasing frames"
        )
    if "phrases" in beat:
        phrases = beat["phrases"]
        if (
            not isinstance(phrases, list)
            or not all(isinstance(p, str) and p.strip() for p in phrases)
            or " ".join(phrases).split() != words
        ):
            raise ValueError(
                f"{beat['scene']}: phrases must reproduce the caption in order"
            )
        i = 0
        for phrase in phrases:
            i += len(phrase.split())
            yield " ".join(phrase.split()), ticks[i] if i < len(words) else frames
        return
    # Hold short phrases together so the muted cut remains readable.
    first = 0
    for i, word in enumerate(words):
        if (
            i + 1 < len(words)
            and i - first < 2
            and len(" ".join(words[first : i + 2])) <= 19
            and not word.endswith((".", "?", "!", ","))
        ):
            continue
        yield (
            " ".join(words[first : i + 1]),
            ticks[i + 1] if i + 1 < len(words) else frames,
        )
        first = i + 1


def clock(plan):
    report = explainer._check_plan_data(plan)
    for src in plan["sources"]:
        explainer._text(src, "supports", "source")
        if "label" in src:
            explainer._text(src, "label", "source")
    names = [explainer._text(b, "role", "beat") for b in plan["beats"]]
    if any(not name.isalpha() for name in names):
        raise ValueError("Use one role per beat")
    roles = " ".join(names)
    if not re.fullmatch(
        r"hook attempt (?:failure fix (?:retest )?)*failure fix retest (?:failure )?landing",
        roles,
    ):
        raise ValueError(
            "Expected hook attempt failure fix retest landing, with optional additional failure/fix pairs or final limitation"
        )
    cues = []
    offset = 0
    pace = []
    for b, n in zip(plan["beats"], report["beat_frames"], strict=True):
        pace.append(round(60 * FPS * len(b["caption"].split()) / n))
        for phrase, end in _phrases(b, n):
            cues.append({"end": offset + end, "text": phrase})
        offset += n
    return {
        **report,
        "words_per_minute": pace,
        "estimated_timing": [b["scene"] for b in plan["beats"] if "starts" not in b],
        "cues": cues,
    }


def timestamp(frame):
    seconds, ms = divmod(round(frame * 1000 / FPS), 1000)
    mins, sec = divmod(seconds, 60)
    return f"{mins // 60:02}:{mins % 60:02}:{sec:02},{ms:03}"


def subtitles(cues):
    lines = []
    start = 0
    for i, cue in enumerate(cues, 1):
        lines.extend(
            [str(i), f"{timestamp(start)} --> {timestamp(cue['end'])}", cue["text"], ""]
        )
        start = cue["end"]
    return "\n".join(lines)


def picture(scene, data, target):
    if scene.suffix == ".mjs":
        runner = Path(__file__).resolve().parents[2] / "visuals" / "learning-render.mjs"
        if not runner.exists():
            raise ValueError("Use the EPRS source checkout with visuals for Three.js")
        command = ["node", str(runner), str(data), str(scene)]
        fmt = ["-f", "image2pipe", "-c:v", "mjpeg"]
    else:
        command = [
            sys.executable,
            str(Path(__file__).with_name("learning_pillow.py")),
            str(data),
            str(scene),
        ]
        fmt = ["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920"]
    with subprocess.Popen(command, stdout=subprocess.PIPE) as artist:
        try:
            result = subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-xerror",
                    "-nostdin",
                    "-n",
                    *fmt,
                    "-framerate",
                    "30",
                    "-i",
                    "pipe:0",
                    "-an",
                    "-c:v",
                    "libx264",
                    "-preset",
                    "fast",
                    "-crf",
                    "16",
                    "-vf",
                    "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
                    "-color_range",
                    "tv",
                    "-colorspace",
                    "bt709",
                    "-color_trc",
                    "bt709",
                    "-color_primaries",
                    "bt709",
                    str(target),
                ],
                stdin=artist.stdout,
            )
            if result.returncode:
                raise RuntimeError("Learning picture encoding failed")
            if artist.wait():
                raise RuntimeError("Learning scene renderer failed")
        finally:
            if artist.poll() is None:
                artist.kill()


def run(args):
    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    report = clock(plan)
    if args.learning_command == "check":
        return report
    scene = args.scenes.resolve(strict=True)
    if scene.suffix not in (".mjs", ".py"):
        raise ValueError("--scenes needs a trusted .mjs or .py file")
    if args.mix:
        args.mix = args.mix.resolve(strict=True)
        if args.mix.suffix.lower() != ".wav":
            raise ValueError("--mix needs a WAV soundtrack")
    out = args.out.absolute()
    out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=out) as folder:
        data = Path(folder) / "clock.json"
        data.write_text(json.dumps({**plan, **report}), encoding="utf-8")
        source = Path(folder) / "picture.mp4"
        picture(scene, data, source)
        film = out / "film.mp4"
        result = explainer._assemble_external(
            argparse.Namespace(
                picture=source, voice=args.mix, reject_black_segments=True
            ),
            report,
            film,
        )
    (out / "captions.srt").write_text(subtitles(report["cues"]), encoding="utf-8")
    (out / "plan.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")
    credits = "\n\n".join(
        f"{s.get('label', s['id'])} · {s['url']}\n{s['supports']}"
        for s in plan["sources"]
    )
    (out / "sources.txt").write_text(
        plan["title"] + "\n\n" + credits + "\n", encoding="utf-8"
    )
    at = sum(report["beat_frames"][:3]) - report["beat_frames"][2] // 4
    if (
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-nostdin",
                "-n",
                "-ss",
                str(at / FPS),
                "-i",
                str(film),
                "-frames:v",
                "1",
                str(out / "still.png"),
            ]
        ).returncode
        or not (out / "still.png").exists()
    ):
        raise RuntimeError("Review still extraction failed")
    result.pop("cues")
    return {**result, "renderer": scene.name, "silent_draft": args.mix is None}
