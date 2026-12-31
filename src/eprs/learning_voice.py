"""Put spoken takes on the learning-video frame clock, then mix under them.

Any narrator works: a microphone, a cleared local voice, or a consented clone.
Supply one audio file per beat, sorted by filename. Nothing is uploaded.

    eprs learning fit PLAN --takes DIR --out NEW --whisper whisper
    eprs learning mix --voice NEW/voice.wav --bed score.wav --out mix.wav

An optional ``hold`` on a beat keeps that many quiet seconds after the line, for
a prediction or a joke.
"""

import difflib
import json
import math
from pathlib import Path
import re
import subprocess
import tempfile
import wave

import numpy as np

from .explainer import FPS, _check_plan_data

RATE = 48000
SAMPLES = RATE // FPS
LEAD = 0.1
TAIL = 0.35
AUDIO = {".wav", ".flac", ".aif", ".aiff", ".m4a", ".mp3"}


def _plain(word):
    return re.sub(r"[^a-z0-9]", "", word.lower())


def after_pauses(heard, pcm):
    """Move words off the silence before them, where Whisper tends to start them.

    ``heard`` is a list of (word, start, end). Returns (word, start) pairs.
    """
    hop = RATE // 100
    audio = np.frombuffer(pcm, dtype="<i2").astype(float) / 32768
    level = np.sqrt((audio[: len(audio) // hop * hop].reshape(-1, hop) ** 2).mean(axis=1))
    if not level.size or not level.max():
        return [(w, start) for w, start, _ in heard]
    edges = np.flatnonzero(np.diff(np.r_[0, level < 0.03 * level.max(), 0]))
    pauses = [(a / 100, b / 100) for a, b in edges.reshape(-1, 2) if b - a >= 12]
    result = []
    for word, start, end in heard:
        for quiet, sound in pauses:
            # The pause must begin around the claimed start and end within the word.
            # A short word before a pause already ended, so it stays put.
            if quiet - 0.12 <= start < sound < end:
                start = sound
        result.append((word, start))
    return result


def match_starts(words, heard, frames):
    """Return a start per caption word, plus the words the transcript lacks.

    ``heard`` is a list of (word, seconds). Unmatched words are spread between
    their matched neighbours, so "1881" can stand in for "eighteen eighty-one".
    """
    if len(words) > frames:
        raise ValueError("Beat has more words than frames")
    matcher = difflib.SequenceMatcher(
        None, [_plain(w) for w in words], [_plain(w) for w, _ in heard], autojunk=False
    )
    known = {
        a + i: heard[b + i][1]
        for a, b, size in matcher.get_matching_blocks()
        for i in range(size)
    }
    missed = [i for i in range(len(words)) if i not in known]
    anchors = [(-1, 0.0), *sorted(known.items()), (len(words), frames / FPS)]
    # An unheard opening starts with the audio; an unheard ending stays near it.
    if heard and 0 not in known:
        anchors[0] = (-1, max(0.0, heard[0][1] - 1 / FPS))
    if heard and len(words) - 1 not in known:
        anchors[-1] = (len(words), min(frames / FPS, heard[-1][1] + 0.3))
    seconds = []
    for (left, start), (right, end) in zip(anchors, anchors[1:]):
        for i in range(left + 1, right):
            seconds.append(start + (end - start) * (i - left) / (right - left))
        if right < len(words):
            seconds.append(end)
    # Captions need distinct frames. Push forward, then back from the end.
    ticks = [round(s * FPS) for s in seconds]
    for i in range(1, len(ticks)):
        ticks[i] = max(ticks[i], ticks[i - 1] + 1)
    limit = frames - 1
    for i in range(len(ticks) - 1, -1, -1):
        ticks[i] = max(0, min(ticks[i], limit))
        limit = ticks[i] - 1
    return [round(t / FPS, 4) for t in ticks], [words[i] for i in missed]


def _ffmpeg(*args, **kwargs):
    result = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostdin", *map(str, args)],
        capture_output=True,
        **kwargs,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors="replace")[-1500:])
    return result


def _wav(path, pcm):
    with path.open("xb") as f, wave.open(f, "wb") as w:
        w.setparams((1, 2, RATE, 0, "NONE", ""))
        w.writeframes(pcm)


def _transcribe(whisper, model, paths, folder):
    """Return (word, start, end) per file."""
    subprocess.run(
        [
            whisper, *map(str, paths), "--model", model, "--language", "en",
            "--word_timestamps", "True", "--condition_on_previous_text", "False",
            "--output_format", "json", "--output_dir", str(folder), "--verbose", "False",
        ],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    return [
        [
            (w["word"].strip(), w["start"], w["end"])
            for s in json.loads((folder / f"{p.stem}.json").read_text())["segments"]
            for w in s["words"]
        ]
        for p in paths
    ]


def fit(plan, takes, out, whisper=None, model="small.en"):
    """Level the takes, let speech set each beat, and write voice.wav + plan.json."""
    _check_plan_data(plan)
    beats = plan["beats"]
    files = sorted(p for p in takes.iterdir() if p.suffix.lower() in AUDIO)
    if len(files) != len(beats):
        raise ValueError(f"Found {len(files)} takes for {len(beats)} beats in {takes}")
    out.mkdir(parents=True, exist_ok=False)
    timed, pcm, notes = [], [], []
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        paths = []
        for i, (beat, take) in enumerate(zip(beats, files, strict=True), 1):
            hold = beat.get("hold", 0)
            if type(hold) not in (int, float) or not 0 <= hold <= 10:
                raise ValueError(f"{beat['scene']}.hold needs 0 to 10 seconds")
            speech = _ffmpeg(
                "-v", "error", "-i", take, "-map", "0:a:0", "-af",
                "highpass=f=75,loudnorm=I=-17:TP=-2:LRA=8",
                "-ac", 1, "-ar", RATE, "-f", "s16le", "-",
            ).stdout
            if not speech:
                raise ValueError(f"{take.name} has no audio")
            length = LEAD + len(speech) / 2 / RATE + TAIL + hold
            frames = math.ceil(length * FPS)
            line = (bytes(round(LEAD * RATE) * 2) + speech).ljust(frames * SAMPLES * 2, b"\0")
            pcm.append(line)
            # The planned length was a guess made before anyone spoke.
            timed.append({k: v for k, v in beat.items() if k != "starts"})
            timed[-1]["seconds"] = round(frames / FPS, 4)
            paths.append(folder / f"beat-{i:02}.wav")
            _wav(paths[-1], line)
        if whisper:
            transcripts = _transcribe(whisper, model, paths, folder)
            for beat, line, raw in zip(timed, pcm, transcripts, strict=True):
                heard = after_pauses(raw, line)
                words = beat["caption"].split()
                starts, missed = match_starts(words, heard, round(beat["seconds"] * FPS))
                beat["starts"] = starts
                said = [_plain(w) for w, _ in heard]
                extra = [w for w in said if w and w not in map(_plain, words)]
                if missed or extra:
                    notes.append(
                        {
                            "scene": beat["scene"],
                            "caption_words_not_heard": missed,
                            "heard": " ".join(w for w, _ in heard),
                        }
                    )
    _wav(out / "voice.wav", b"".join(pcm))
    result = {**plan, "beats": timed}
    (out / "plan.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return {
        "plan": str(out / "plan.json"),
        "voice": str(out / "voice.wav"),
        "seconds": round(sum(b["seconds"] for b in timed), 3),
        "aligned": bool(whisper),
        "listen_for": notes,
        "listened": False,
    }


def mix(voice, beds, out, lufs=-14.0, duck=True):
    """Duck beds under the voice and hit the loudness target. Two measured passes."""
    if out.exists():
        raise FileExistsError(out)
    n = len(beds)
    inputs = [x for p in [voice, *beds] for x in ("-i", p)]
    stereo = f"aresample={RATE},aformat=sample_fmts=fltp:channel_layouts=stereo"
    parts = [f"[0:a]{stereo},asplit=2[say][key]"]
    parts += [f"[{i}:a]{stereo}[b{i}]" for i in range(1, n + 1)]
    parts.append("".join(f"[b{i}]" for i in range(1, n + 1)) + f"amix=inputs={n}:normalize=0[bed]")
    if duck:
        parts.append(
            "[bed][key]sidechaincompress=threshold=0.03:ratio=4:attack=15:release=280[low]"
        )
    else:
        parts.append("[key]anullsink;[bed]anull[low]")
    parts.append("[say][low]amix=inputs=2:normalize=0:duration=first")
    graph = ";".join(parts)
    target = f"loudnorm=I={lufs}:TP=-1.5:LRA=11"
    first = _ffmpeg(
        *inputs, "-filter_complex", f"{graph},{target}:print_format=json", "-f", "null", "-"
    ).stderr.decode(errors="replace")
    got = json.loads(first[first.rindex("{") : first.rindex("}") + 1])
    measured = ":".join(
        f"{a}={got[b]}"
        for a, b in [
            ("measured_I", "input_i"), ("measured_TP", "input_tp"),
            ("measured_LRA", "input_lra"), ("measured_thresh", "input_thresh"),
            ("offset", "target_offset"),
        ]
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(voice)) as f:
        samples = round(f.getnframes() * RATE / f.getframerate())
    _ffmpeg(
        "-v", "error", "-n", *inputs, "-filter_complex",
        f"{graph},{target}:{measured},aresample={RATE},apad=whole_len={samples},"
        f"atrim=end_sample={samples}",
        "-c:a", "pcm_s24le", out,
    )
    return {
        "mix": str(out), "before_lufs": float(got["input_i"]),
        "target_lufs": lufs, "listened": False,
    }
