"""Dependency-free deterministic audio renderer for BeatScript prototypes."""

from __future__ import annotations

from array import array
import math
from pathlib import Path
import random
import wave

from .beat import Beat, expanded_steps, track_active


SAMPLE_RATE = 48_000


def _midi(note: str) -> int:
    names = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4,
             "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8,
             "A": 9, "A#": 10, "Bb": 10, "B": 11}
    pitch, octave = note[:-1], int(note[-1])
    return (octave + 1) * 12 + names[pitch[0].upper() + pitch[1:]]


def _frequency(note: str) -> float:
    return 440.0 * 2 ** ((_midi(note) - 69) / 12)


def _envelope(t: float, duration: float, attack: float = 0.006, release: float = 0.08) -> float:
    if t < attack:
        return t / max(attack, 1e-6)
    if t > duration - release:
        return max(0.0, (duration - t) / max(release, 1e-6))
    return 1.0


def _hit(kind: str, duration: float, rng: random.Random, frequency: float | None = None) -> list[float]:
    length = max(1, int(duration * SAMPLE_RATE))
    out = [0.0] * length
    phase = 0.0
    filtered_noise = 0.0
    for index in range(length):
        t = index / SAMPLE_RATE
        if kind == "kick":
            freq = 46 + 105 * math.exp(-t * 35)
            phase += 2 * math.pi * freq / SAMPLE_RATE
            out[index] = math.sin(phase) * math.exp(-t * 11) + (rng.random() * 2 - 1) * math.exp(-t * 90) * 0.08
        elif kind in {"snare", "clap"}:
            # Keep the transient, but avoid a full-band white-noise burst.
            # The old recipe was ear-fatiguing in dense patterns because its
            # noise floor and feedback delay made the upper band read as
            # scratch/fuzz rather than a dry drum.
            burst = 1.0
            if kind == "clap":
                burst = max(math.exp(-((t - center) / 0.008) ** 2) for center in (0.0, 0.026, 0.052))
            noise = rng.random() * 2 - 1
            filtered_noise += 0.18 * (noise - filtered_noise)
            tone = math.sin(2 * math.pi * (205 if kind == "snare" else 175) * t)
            out[index] = (filtered_noise * 0.46 + tone * 0.54) * math.exp(-t * (15 if kind == "snare" else 11)) * burst
        elif kind in {"hat", "shaker", "ride", "crash"}:
            # Use colored noise plus a soft body instead of three fixed
            # metallic partials. This keeps a hat/shaker present without the
            # wire-brush spectrum that was previously baked into every hit.
            noise = rng.random() * 2 - 1
            filtered_noise += {"hat": 0.18, "shaker": 0.24, "ride": 0.18, "crash": 0.12}[kind] * (noise - filtered_noise)
            decay = {"hat": 50, "shaker": 24, "ride": 7.5, "crash": 2.8}[kind]
            body_frequency = {"hat": 420, "shaker": 900, "ride": 520, "crash": 360}[kind]
            body = math.sin(2 * math.pi * body_frequency * t) * 0.16
            out[index] = (filtered_noise * 0.62 + body) * math.exp(-t * decay)
        elif kind == "stick":
            # A short, low-mid wood tick is more useful than a narrow bright
            # sine plus white noise, which reads like metal wire in a groove.
            noise = rng.random() * 2 - 1
            filtered_noise += 0.30 * (noise - filtered_noise)
            wood = math.sin(2 * math.pi * 920 * t + 0.18 * math.sin(2 * math.pi * 175 * t))
            out[index] = (wood * 0.72 + filtered_noise * 0.28) * math.exp(-t * 44)
        elif kind in {"tom", "perc"}:
            freq = 118 if kind == "tom" else 310
            out[index] = math.sin(2 * math.pi * freq * t + 2 * math.exp(-t * 20)) * math.exp(-t * 12)
        elif kind == "pluck":
            # A guitar-like pluck should have a rounded attack and a small,
            # decaying harmonic series. The former sine/triangle blend kept a
            # hard triangle edge alive on every offbeat chord, which read as
            # scratch or digital fuzz when several notes overlapped.
            freq = frequency or 220.0
            phase += 2 * math.pi * freq / SAMPLE_RATE
            body = (
                math.sin(phase) * 0.82
                + math.sin(2 * phase + 0.07) * 0.14
                + math.sin(3 * phase + 0.15) * 0.04
            )
            attack = min(1.0, t / 0.009)
            decay_rate = 5.5 if duration < 0.4 else 1.8
            out[index] = body * attack * math.exp(-t * decay_rate) * _envelope(
                t, duration, attack=0.009, release=min(0.12, duration * 0.45)
            ) * 0.72
        elif kind in {"sub", "warm", "glass", "lead", "air", "bell", "pad"}:
            # JEV's second conductor can choose a tone family as well as a
            # note. These are intentionally small additive instruments so the
            # dependency-free renderer stays deterministic and inspectable.
            freq = frequency or 220.0
            phase += 2 * math.pi * freq / SAMPLE_RATE
            if kind == "sub":
                waveform = math.sin(phase) * 0.94 + math.sin(2 * phase) * 0.06
                envelope = _envelope(t, duration, attack=0.025, release=min(0.22, duration * 0.45))
                out[index] = waveform * envelope * math.exp(-t * 0.55)
            elif kind in {"warm", "pad"}:
                detune = 0.004 if kind == "warm" else 0.009
                wobble = math.sin(2 * math.pi * 4.6 * t) * (0.006 if kind == "pad" else 0.002)
                left_phase = phase * (1.0 - detune + wobble)
                right_phase = phase * (1.0 + detune - wobble)
                waveform = math.sin(left_phase) * 0.46 + math.sin(right_phase) * 0.42 + math.sin(2 * phase) * 0.12
                envelope = _envelope(t, duration, attack=0.08, release=min(0.45, duration * 0.55))
                out[index] = waveform * envelope * math.exp(-t * (0.48 if kind == "pad" else 0.85))
            elif kind in {"glass", "bell"}:
                waveform = (
                    math.sin(phase) * 0.62
                    + math.sin(2.01 * phase + 0.2) * 0.24
                    + math.sin(3.97 * phase + 0.41) * 0.10
                    + math.sin(6.21 * phase) * 0.04
                )
                out[index] = waveform * _envelope(t, duration, attack=0.002, release=min(0.35, duration * 0.6)) * math.exp(-t * (2.8 if kind == "bell" else 1.7))
            elif kind == "lead":
                vibrato = math.sin(2 * math.pi * 5.1 * t) * 0.012
                lead_phase = phase * (1.0 + vibrato)
                waveform = math.sin(lead_phase) * 0.78 + math.sin(2 * lead_phase) * 0.16 + math.sin(3 * lead_phase) * 0.06
                out[index] = waveform * _envelope(t, duration, attack=0.012, release=min(0.18, duration * 0.35)) * math.exp(-t * 0.92)
            else:  # air
                waveform = math.sin(phase) * 0.72 + math.sin(2 * phase) * 0.18 + math.sin(4 * phase) * 0.10
                out[index] = waveform * _envelope(t, duration, attack=0.12, release=min(0.60, duration * 0.65)) * math.exp(-t * 0.42)
        else:
            freq = frequency or 110.0
            phase += 2 * math.pi * freq / SAMPLE_RATE
            sine = math.sin(phase)
            triangle = 2 / math.pi * math.asin(math.sin(phase))
            waveform = 0.72 * sine + 0.28 * triangle
            out[index] = waveform * _envelope(t, duration) * (0.9 if kind == "bass" else 0.65)
    return out


def _level_sample(samples: list[float], options: dict[str, str]) -> list[float]:
    """Apply explicit per-sample leveling without allowing inter-sample overs."""
    mode = options.get("sample_level", "none").lower()
    if mode == "none":
        return samples
    if mode not in {"rms", "peak"}:
        raise ValueError(f"sample_level must be none, rms, or peak: {mode}")
    if not samples:
        return samples
    peak = max(abs(value) for value in samples)
    if peak <= 0:
        return samples
    if mode == "peak":
        target = float(options.get("sample_target_peak", "0.82"))
        scale = target / peak
    else:
        target = float(options.get("sample_target_rms", "0.16"))
        rms = math.sqrt(sum(value * value for value in samples) / len(samples))
        if rms <= 0:
            return samples
        scale = target / rms
    ceiling = float(options.get("sample_peak_ceiling", "0.88"))
    scale = min(scale, ceiling / peak)
    return [value * scale for value in samples]


def _load_sample(path: Path, options: dict[str, str] | None = None) -> tuple[list[float], int]:
    with wave.open(str(path), "rb") as wav:
        channels, width, rate, frames = wav.getnchannels(), wav.getsampwidth(), wav.getframerate(), wav.getnframes()
        if width not in {1, 2, 3, 4}:
            raise ValueError(f"External sample must be 8/16/24/32-bit integer PCM WAV for headless rendering: {path}")
        payload = wav.readframes(frames)
        if width == 1:
            raw = [(value - 128) / 128 for value in payload]
        elif width == 2:
            values = array("h")
            values.frombytes(payload)
            raw = [value / 32768 for value in values]
        else:
            scale = float(1 << (width * 8 - 1))
            raw = [
                int.from_bytes(payload[index:index + width], "little", signed=True) / scale
                for index in range(0, len(payload), width)
            ]
        if channels == 1:
            mono = list(raw)
        else:
            mono = [sum(raw[i : i + channels]) / channels for i in range(0, len(raw), channels)]
    return _level_sample(mono, options or {}), rate


def _resample(samples: list[float], source_rate: int) -> list[float]:
    if source_rate == SAMPLE_RATE:
        return samples
    size = round(len(samples) * SAMPLE_RATE / source_rate)
    return [samples[min(len(samples) - 1, int(i * source_rate / SAMPLE_RATE))] for i in range(size)]


def _gain_pan(options: dict[str, str], velocity: float) -> tuple[float, float]:
    gain = float(options.get("gain", "0.65")) * velocity
    pan = max(-1.0, min(1.0, float(options.get("pan", "0"))))
    return gain * math.sqrt((1 - pan) / 2), gain * math.sqrt((1 + pan) / 2)


def _step_start(beat: Beat, index: int) -> float:
    base = index * beat.seconds_per_step
    if index % 2 == 1:
        base += (beat.swing - 0.5) * 2 * beat.seconds_per_step
    return base


def _check_render_destination(destination: Path, inputs: set[Path]) -> None:
    """Preserve the score and its samples, including symlink and hardlink aliases."""
    target = destination.resolve()
    for source in inputs:
        if target == source.resolve() or (
            target.exists() and source.exists() and target.samefile(source)
        ):
            raise ValueError(f"Render output would overwrite a BeatScript input: {source}")


def render(beat: Beat, output: str | Path) -> Path:
    destination = Path(output)
    base = beat.source.parent if beat.source else Path.cwd()
    samples = {
        track.options["sample"]: base / track.options["sample"]
        for track in beat.tracks if "sample" in track.options
    }
    inputs = set(samples.values())
    if beat.source is not None:
        inputs.add(beat.source)
    _check_render_destination(destination, inputs)
    tail = 1.4
    frame_count = int((beat.duration + tail) * SAMPLE_RATE)
    # Float arrays keep multi-minute renders memory-bounded.
    left = array("f", [0.0]) * frame_count
    right = array("f", [0.0]) * frame_count
    rng = random.Random(beat.seed)

    for track in beat.tracks:
        options = track.options
        sample_data: list[float] | None = None
        if "sample" in options:
            sample_data, rate = _load_sample(samples[options["sample"]], options)
            sample_data = _resample(sample_data, rate)
        events = expanded_steps(track, beat.total_steps)
        for step_index, token in enumerate(events):
            if token in {".", "~"} or not track_active(track, step_index, beat.steps_per_bar):
                continue
            start_seconds = _step_start(beat, step_index) + float(options.get("offset_ms", "0")) / 1000
            humanize_ms = float(options.get("humanize_ms", "0"))
            if humanize_ms:
                start_seconds += rng.uniform(-humanize_ms, humanize_ms) / 1000
            start = max(0, int(start_seconds * SAMPLE_RATE))
            velocity = {"g": 0.33, "x": 0.72, "X": 1.0, "o": 0.82}.get(token, 0.72)
            gain_l, gain_r = _gain_pan(options, velocity)
            if track.kind == "notes":
                notes = token.split("+")
                duration_steps = float(options.get("length", "1.8"))
                sounds = [_hit(options.get("voice", "bass"), beat.seconds_per_step * duration_steps, rng, _frequency(note)) for note in notes]
                sound = [sum(values) / len(sounds) for values in zip(*sounds)]
            elif sample_data is not None:
                sound = sample_data
            else:
                hit_duration = {
                    "kick": 0.55,
                    "snare": 0.42,
                    "clap": 0.35,
                    "hat": 0.52 if token == "o" else 0.15,
                    "shaker": 0.28,
                    "stick": 0.16,
                    "ride": 0.72,
                    "crash": 2.4,
                }.get(track.kind, 0.38)
                sound = _hit(track.kind, hit_duration, rng)
            for offset, value in enumerate(sound):
                target = start + offset
                if target >= frame_count:
                    break
                left[target] += value * gain_l
                right[target] += value * gain_r

    # A short, quiet feedback delay creates room while preserving transients.
    delay = int(0.187 * SAMPLE_RATE)
    for index in range(delay, frame_count):
        left[index] += right[index - delay] * 0.09
        right[index] += left[index - delay] * 0.09
    peak = max(max(abs(x) for x in left), max(abs(x) for x in right))
    # Keep every non-silent render at the same safe peak. The old max(1.0, peak)
    # floor preserved quiet mixes at their input level, making sparse songs
    # needlessly quiet even when they had ample headroom.
    scale = 0.92 / peak if peak else 1.0
    pcm = array("h")
    for l_value, r_value in zip(left, right):
        pcm.append(round(max(-1, min(1, l_value * scale)) * 32767))
        pcm.append(round(max(-1, min(1, r_value * scale)) * 32767))
    # An alias could have appeared during a long render.
    _check_render_destination(destination, inputs)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(destination), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(pcm.tobytes())
    return destination
