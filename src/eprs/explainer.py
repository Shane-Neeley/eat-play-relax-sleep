"""Source-linked science films with an explicit, trusted local scene renderer."""

from __future__ import annotations

import argparse
from fractions import Fraction
from html import escape
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit

WIDTH, HEIGHT, FPS = 1080, 1920, 30


def add_parser(commands) -> None:
    parser = commands.add_parser(
        "explainer", help="Check or render a vertical science film"
    )
    actions = parser.add_subparsers(dest="explainer_command", required=True)
    check = actions.add_parser(
        "check", help="Validate source references and calculate frame counts"
    )
    render = actions.add_parser(
        "render", help="Encode a checked plan with a trusted Python renderer"
    )
    html = actions.add_parser("export-html", help="Export a browser storyboard and HyperFrames source")
    assembly = actions.add_parser(
        "assemble-picture", help="Verify an external picture and attach an optional narration"
    )
    for action in (check, render, html, assembly):
        action.add_argument("plan", type=Path, help="JSON scene plan")
    render.add_argument(
        "--renderer",
        type=Path,
        required=True,
        help="Trusted local Python script emitting RGB24 frames",
    )
    render.add_argument("--output", type=Path, required=True, help="New MP4 file")
    render.add_argument("--voice", type=Path, help="Optional spoken narration WAV")
    html.add_argument("--output", type=Path, required=True, help="New HTML file")
    assembly.add_argument("--picture", type=Path, required=True, help="External renderer MP4")
    assembly.add_argument("--voice", type=Path, help="Optional spoken narration WAV")
    assembly.add_argument("--output", type=Path, required=True, help="New MP4 file")
    assembly.add_argument(
        "--reject-black-segments", action="store_true",
        help="Reject unexpected near-black runs of at least a quarter second"
    )


def _text(row: dict, key: str, where: str) -> str:
    value = row.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{where}.{key} needs nonempty text")
    return value


def _rows(plan: dict, key: str) -> list[dict]:
    rows = plan.get(key)
    if (
        not isinstance(rows, list)
        or not rows
        or not all(isinstance(row, dict) for row in rows)
    ):
        raise ValueError(f"{key} must be a nonempty list of objects")
    return rows


def check_plan(path: Path) -> dict:
    return _check_plan_data(json.loads(path.read_text(encoding="utf-8")))


def _check_plan_data(plan: object) -> dict:
    if not isinstance(plan, dict):
        raise ValueError("explainer plan must be an object")
    title = _text(plan, "title", "plan")
    for key, expected in (("width", WIDTH), ("height", HEIGHT), ("fps", FPS)):
        if plan.get(key, expected) != expected:
            raise ValueError(f"{key} must be {expected}")

    sources = set()
    for i, row in enumerate(_rows(plan, "sources")):
        source = _text(row, "id", f"sources[{i}]")
        if source in sources:
            raise ValueError(f"duplicate source id {source!r}")
        url = _text(row, "url", f"sources[{i}]")
        parsed = urlsplit(url)
        if (
            parsed.scheme not in ("http", "https")
            or not parsed.hostname
            or any(c.isspace() for c in url)
        ):
            raise ValueError(f"sources[{i}].url needs an HTTP or HTTPS URL")
        sources.add(source)

    counts = []
    for i, beat in enumerate(_rows(plan, "beats")):
        where = f"beats[{i}]"
        _text(beat, "scene", where)
        _text(beat, "caption", where)
        if _text(beat, "source", where) not in sources:
            raise ValueError(f"{where}.source refers to an unknown source")
        seconds = beat.get("seconds")
        if (
            isinstance(seconds, bool)
            or not isinstance(seconds, (int, float))
            or not 0 < seconds <= sys.float_info.max / FPS
        ):
            raise ValueError(f"{where}.seconds must be a positive finite number")
        frames = round(seconds * FPS)
        if frames < 1:
            raise ValueError(f"{where} rounds to zero frames")
        counts.append(frames)
    total = sum(counts)
    return {
        "title": title,
        "width": WIDTH,
        "height": HEIGHT,
        "fps": FPS,
        "beat_frames": counts,
        "frames": total,
        "seconds": total / FPS,
    }


def _export_html(plan: dict, report: dict, output: Path) -> dict:
    """Generate a silent, editable timed storyboard; never run an exporter."""
    if output.suffix.lower() != ".html":
        raise ValueError("--output needs an .html extension")
    sources = {s["id"]: s["url"] for s in plan["sources"]}
    start = 0
    clips = []
    for index, (beat, frames) in enumerate(
        zip(plan["beats"], report["beat_frames"], strict=True), start=1
    ):
        clip_id = f"beat-{index:03d}"
        label = escape(beat["caption"])
        scene = escape(beat["scene"])
        source_id = escape(beat["source"])
        source_url = escape(sources[beat["source"]], quote=True)
        clips.append(
            f'<section id="{clip_id}" class="clip" data-track-index="1" '
            f'data-start="{start / FPS:.9f}" data-duration="{frames / FPS:.9f}" '
            f'data-first-frame="{start}" data-frame-count="{frames}" '
            f'data-source-id="{source_id}" data-source-url="{source_url}">'
            f'<div class="chapter">FIELD NOTE / {index:02d}</div>'
            f'<div class="chapter-name">{scene}</div><h2>{label}</h2>'
            f'<footer>SOURCE / {source_id}</footer></section>'
        )
        start += frames
    title = escape(report["title"])
    document = (
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{title}</title>'
        '<style>'
        '*{box-sizing:border-box}body{margin:0;background:#091715;color:#f5f0dc;'
        'font-family:system-ui,sans-serif}'
        '#storyboard{width:1080px;height:1920px;position:relative;overflow:hidden;'
        'background:#11221d;container-type:inline-size}'
        '.clip{position:absolute;inset:0;padding:12% 9%;background:#11221d;'
        'display:flex;flex-direction:column;justify-content:center}'
        '.clip:first-child{z-index:1}.chapter,footer{color:#d1eaa3;letter-spacing:.14em;'
        'font-weight:700;font-size:3.1cqw}.chapter-name{font-size:4cqw;color:#c7cfb9;'
        'margin-top:8cqw;overflow-wrap:anywhere}h2{font-size:10cqw;line-height:1.04;'
        'margin:2cqw 0 0;overflow-wrap:anywhere}footer{position:absolute;bottom:9%;left:9%}'
        '#controls{display:none}body.preview #storyboard{width:min(100vw,56.25vh);'
        'height:auto;aspect-ratio:9/16;margin:auto}body.preview #controls{display:block;'
        'padding:.7rem;text-align:center}#source-link{color:#d1eaa3;display:inline-block;margin:.8rem}'
        'body.preview .clip:not(.selected){display:none}'
        '</style><body>'
        f'<main id="storyboard" data-composition-id="eprs-explainer" data-no-timeline data-start="0" '
        f'data-width="{WIDTH}" data-height="{HEIGHT}" data-duration="{report["seconds"]:.9f}">'
        + "".join(clips)
        + '</main><div id="controls"><button id="previous" type="button">Previous</button> '
        '<span id="position" aria-live="polite"></span> '
        '<button id="next" type="button">Next</button><br>'
        '<a id="source-link" target="_blank" rel="noopener noreferrer">Source</a></div>'
        '<script>if(location.hash==="#preview"){document.body.classList.add("preview");'
        'const clips=[...document.querySelectorAll(".clip")];let n=0;'
        'function show(){clips.forEach((el,i)=>el.classList.toggle("selected",i===n));'
        'document.getElementById("position").textContent=(n+1)+" / "+clips.length;'
        'const source=document.getElementById("source-link");source.href=clips[n].dataset.sourceUrl;}'
        'document.getElementById("previous").onclick=()=>{n=Math.max(0,n-1);show();};'
        'document.getElementById("next").onclick=()=>{n=Math.min(clips.length-1,n+1);show();};'
        'show();}</script></body></html>'
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as handle:
        handle.write(document)
    return {
        **report,
        "output": str(output),
        "format": "html-storyboard",
        "exported_only": True,
        "preview_fragment": "#preview",
    }


def _probe(path: Path, *, count: bool = False) -> list[dict]:
    command = ["ffprobe", "-v", "error"]
    if count:
        command.append("-count_frames")
    result = subprocess.run(
        [*command, "-show_streams", "-of", "json", str(path)],
        capture_output=True,
        text=True,
    )
    if result.returncode or result.stderr.strip():
        raise RuntimeError(f"ffprobe failed for {path.name}: {result.stderr.strip()}")
    return json.loads(result.stdout)["streams"]


def _validate_external_picture(path: Path, frames: int) -> dict:
    if path.suffix.lower() != ".mp4":
        raise ValueError("--picture needs an .mp4 extension")
    streams = _probe(path, count=True)
    video = [stream for stream in streams if stream.get("codec_type") == "video"]
    if len(video) != 1 or video[0].get("disposition", {}).get("attached_pic"):
        raise ValueError("external picture needs exactly one video stream")
    item = video[0]
    if (item.get("width"), item.get("height"), item.get("avg_frame_rate")) != (
        WIDTH, HEIGHT, f"{FPS}/1"
    ):
        raise ValueError(f"external picture needs {WIDTH}x{HEIGHT} at {FPS} fps")
    if item.get("nb_read_frames") != str(frames):
        raise ValueError(f"expected {frames} frames, decoded {item.get('nb_read_frames', '0')}")
    if item.get("codec_name") != "h264" or item.get("pix_fmt") != "yuv420p":
        raise ValueError("external picture needs H.264 yuv420p for lossless stream copy")
    if item.get("field_order") not in (None, "progressive"):
        raise ValueError("external picture needs progressive scan")
    if int(item.get("start_pts") or 0) != 0:
        raise ValueError("external picture must start at frame zero")
    ratio = Fraction(item["time_base"])
    timestamps = subprocess.run(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_frames",
            "-show_entries", "frame=best_effort_timestamp", "-of", "json", str(path)
        ],
        capture_output=True, text=True,
    )
    if timestamps.returncode or timestamps.stderr.strip():
        raise RuntimeError("external picture has decode errors")
    decoded = json.loads(timestamps.stdout)["frames"]
    if len(decoded) != frames or any(
        stamp.get("best_effort_timestamp") is None
        or abs(int(stamp["best_effort_timestamp"]) * ratio - Fraction(i, FPS))
        > min(ratio, Fraction(1, 2 * FPS))
        for i, stamp in enumerate(decoded)
    ):
        raise ValueError("external picture frame timestamps do not follow the plan clock")
    return item


def _assemble_external(args: argparse.Namespace, report: dict, output: Path) -> dict:
    """Use the delivery packet audit to keep the external picture pixel-exact."""
    from .delivery import _video_packet_hashes
    from .system import sha256

    source = args.picture.resolve(strict=True)
    voice = args.voice.resolve(strict=True) if args.voice else None
    source_digest = sha256(source)
    voice_digest = sha256(voice) if voice else None
    _validate_external_picture(source, report["frames"])
    before = _video_packet_hashes(source)
    if args.reject_black_segments:
        check = subprocess.run(
            [
                "ffmpeg", "-nostdin", "-v", "info", "-xerror", "-i", str(source),
                "-map", "0:v:0", "-vf", "blackdetect=d=0.25:pic_th=0.98:pix_th=0.10",
                "-an", "-f", "null", "-"
            ],
            capture_output=True, text=True,
        )
        if check.returncode:
            raise RuntimeError("external picture black-segment check could not decode the video")
        if "black_start:" in check.stderr:
            raise ValueError("near-black segment detected; inspect the source render before assembly")
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-xerror", "-i", str(source)]
    if voice:
        streams = _probe(voice)
        if voice.suffix.lower() != ".wav" or len(streams) != 1 or streams[0].get(
            "codec_type"
        ) != "audio":
            raise ValueError("--voice must be a single spoken WAV track")
        if not 0 < float(streams[0].get("duration", 0)) <= report["seconds"] + 0.000001:
            raise ValueError("voice must be nonempty and fit the planned film duration")
        cmd.extend(["-i", str(voice)])
    cmd.extend(["-map", "0:v:0", "-c:v", "copy", "-map_metadata", "-1", "-map_chapters", "-1"])
    if voice:
        samples = report["frames"] * (48000 // FPS)
        cmd.extend([
            "-map", "1:a:0", "-af", f"aresample=48000,apad=whole_len={samples}",
            "-c:a", "aac", "-b:a", "192k"
        ])
    else:
        cmd.append("-an")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as folder:
        target = Path(folder) / "film.mp4"
        result = subprocess.run(
            [*cmd, "-movflags", "+faststart", str(target)], capture_output=True, text=True
        )
        if result.returncode or result.stderr.strip():
            raise RuntimeError(f"ffmpeg assembly failed: {result.stderr.strip()}")
        picture = _validate_external_picture(target, report["frames"])
        if sha256(source) != source_digest or before != _video_packet_hashes(target):
            raise RuntimeError("picture source changed or output video packets were not preserved")
        if voice and sha256(voice) != voice_digest:
            raise RuntimeError("narration source changed during assembly")
        streams = _probe(target)
        audio = [stream for stream in streams if stream.get("codec_type") == "audio"]
        if len(audio) != int(voice is not None) or len(streams) != 1 + len(audio):
            raise RuntimeError("unexpected assembled stream layout")
        if audio and abs(float(audio[0].get("duration", 0)) - report["seconds"]) > 1 / FPS:
            raise RuntimeError("assembled narration does not match the picture clock")
        os.link(target, output)
    return {
        **report, "output": str(output), "voice": voice is not None,
        "input_picture_sha256": source_digest, "input_voice_sha256": voice_digest,
        "output_sha256": sha256(output),
        "video_packets_preserved": len(before),
        "picture_color_space": picture.get("color_space"),
        "checked_for_black_segments": args.reject_black_segments,
        "picture_reviewed": False, "publication_authorized": False,
    }


def _encode(
    plan: Path, renderer: Path, target: Path, voice: Path | None, frames: int
) -> None:
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-nostdin",
        "-xerror",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{WIDTH}x{HEIGHT}",
        "-r",
        str(FPS),
        "-i",
        "pipe:0",
    ]
    if voice is not None:
        streams = _probe(voice)
        if (
            voice.suffix.lower() != ".wav"
            or len(streams) != 1
            or streams[0]["codec_type"] != "audio"
        ):
            raise ValueError("--voice must be a single spoken WAV track")
        duration = float(streams[0].get("duration", 0))
        if not 0 < duration <= frames / FPS + 0.000001:
            raise ValueError("voice must be nonempty and fit the planned film duration")
        samples = frames * (48000 // FPS)
        cmd.extend(
            [
                "-i",
                str(voice),
                "-map",
                "0:v",
                "-map",
                "1:a",
                "-af",
                f"aresample=48000,apad=whole_len={samples}",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
            ]
        )
    cmd.extend(
        [
            "-map_metadata",
            "-1",
            "-c:v",
            "libx264",
            "-crf",
            "16",
            "-preset",
            "fast",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(target),
        ]
    )
    with subprocess.Popen(
        [sys.executable, str(renderer), str(plan)], stdout=subprocess.PIPE
    ) as artist:
        try:
            result = subprocess.run(
                cmd, stdin=artist.stdout, stderr=subprocess.PIPE, text=True
            )
            if result.returncode:
                raise RuntimeError(f"ffmpeg failed: {result.stderr.strip()}")
            if artist.wait():
                raise RuntimeError(f"renderer exited with code {artist.returncode}")
        finally:
            if artist.poll() is None:
                artist.kill()


def run(args: argparse.Namespace) -> dict:
    try:
        plan = args.plan.resolve(strict=True)
        payload = json.loads(plan.read_text(encoding="utf-8"))
        report = _check_plan_data(payload)
        if args.explainer_command == "check":
            return report
        output = args.output.absolute()
        if args.explainer_command == "export-html":
            return _export_html(payload, report, output)
        if output.suffix.lower() != ".mp4":
            raise ValueError("--output needs an .mp4 extension")
        if output.exists() or output.is_symlink():
            raise FileExistsError(f"refusing to overwrite {output}")
        if args.explainer_command == "assemble-picture":
            return _assemble_external(args, report, output)
        renderer = args.renderer.resolve(strict=True)
        voice = args.voice.resolve(strict=True) if args.voice else None
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=output.parent) as folder:
            target = Path(folder) / "film.mp4"
            _encode(plan, renderer, target, voice, report["frames"])
            streams = _probe(target, count=True)
            video = next((s for s in streams if s["codec_type"] == "video"), {})
            actual = video.get("nb_read_frames", "0")
            if actual != str(report["frames"]):
                raise RuntimeError(
                    f"expected {report['frames']} frames, decoded {actual}"
                )
            if (video["width"], video["height"], video["avg_frame_rate"]) != (
                WIDTH,
                HEIGHT,
                f"{FPS}/1",
            ):
                raise RuntimeError("unexpected film dimensions or frame rate")
            if any(s["codec_type"] == "audio" for s in streams) != (voice is not None):
                raise RuntimeError("unexpected audio stream layout")
            # Publish the verified bytes atomically without replacing a concurrent render.
            os.link(target, output)
        return {**report, "output": str(output), "voice": voice is not None}
    except OSError as exc:
        raise RuntimeError(str(exc)) from exc
