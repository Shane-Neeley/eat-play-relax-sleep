"""Rich pop-funk / indie-bounce multitrack band engine and vocal polish helpers.

Provides warm, dynamic, section-aware 4/4 grooves (layered drums with swing &
chorus claps/shaker, filtered funk bass with octave pops, multi-partial Rhodes
keys, Karplus-Strong rhythmic guitar chops, and studio vocal-bus polish) so
EPRS songs hit with real groove and chorus lift instead of dry sine-wave loops.
"""

from __future__ import annotations

import math
from typing import Sequence

import numpy as np
from scipy.signal import butter, sosfilt

SAMPLE_RATE = 48_000


def midi_to_hz(midi: float) -> float:
    return 440.0 * (2.0 ** ((float(midi) - 69.0) / 12.0))


def _env(length: int, attack_s: float, release_s: float, sr: int = SAMPLE_RATE) -> np.ndarray:
    out = np.ones(length, dtype=np.float64)
    a = min(length // 2, max(1, int(round(attack_s * sr))))
    r = min(length - a, max(1, int(round(release_s * sr))))
    if a > 0:
        out[:a] = np.linspace(0.0, 1.0, a, endpoint=False)
    if r > 0:
        out[-r:] *= np.linspace(1.0, 0.0, r)
    return out


def _pan_stereo(mono: np.ndarray, pan: float = 0.0) -> np.ndarray:
    angle = (max(-1.0, min(1.0, pan)) + 1.0) * (math.pi / 4.0)
    return np.column_stack((mono * math.cos(angle), mono * math.sin(angle)))


def _add_stereo(buf: np.ndarray, start: int, clip: np.ndarray) -> None:
    if start >= len(buf) or len(clip) == 0:
        return
    if start < 0:
        clip = clip[-start:]
        start = 0
    end = min(len(buf), start + len(clip))
    if end > start:
        buf[start:end] += clip[: end - start]


def _step_sample(bar: int, step_in_bar: int, bpm: float, swing: float, sr: int = SAMPLE_RATE) -> int:
    """Return sample index for a 16th-note step (0..15) with optional 16th swing."""
    step_sec = (60.0 / bpm) / 4.0
    offset_steps = bar * 16 + step_in_bar
    swing_shift = (swing * step_sec) if (step_in_bar % 2 == 1) else 0.0
    return int(round(offset_steps * step_sec * sr + swing_shift * sr))


def _lowpass(audio: np.ndarray, cutoff_hz: float, sr: int = SAMPLE_RATE, order: int = 3) -> np.ndarray:
    nyq = sr * 0.5
    norm = max(0.001, min(0.95, cutoff_hz / nyq))
    sos = butter(order, norm, btype="low", output="sos")
    return sosfilt(sos, audio, axis=0)


def _highpass(audio: np.ndarray, cutoff_hz: float, sr: int = SAMPLE_RATE, order: int = 2) -> np.ndarray:
    nyq = sr * 0.5
    norm = max(0.001, min(0.95, cutoff_hz / nyq))
    sos = butter(order, norm, btype="high", output="sos")
    return sosfilt(sos, audio, axis=0)


def _bandpass(audio: np.ndarray, low_hz: float, high_hz: float, sr: int = SAMPLE_RATE, order: int = 2) -> np.ndarray:
    nyq = sr * 0.5
    lo = max(0.001, min(0.92, low_hz / nyq))
    hi = max(lo + 0.01, min(0.96, high_hz / nyq))
    sos = butter(order, [lo, hi], btype="band", output="sos")
    return sosfilt(sos, audio, axis=0)


def _kick(sr: int, vel: float = 1.0) -> np.ndarray:
    n = int(0.32 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    freq = 46.0 + 115.0 * np.exp(-t * 28.0) + 45.0 * np.exp(-t * 95.0)
    phase = 2.0 * np.pi * np.cumsum(freq) / sr
    sub = np.sin(phase) * np.exp(-t * 9.5)
    punch = np.tanh(2.2 * np.sin(phase * 1.02) * np.exp(-t * 18.0)) * 0.42
    click = np.sin(2.0 * np.pi * 2900.0 * t) * np.exp(-t * 140.0) * 0.16
    sig = np.tanh((sub + punch + click) * 1.15) * 0.72 * vel
    return _pan_stereo(sig, 0.0)


def _snare(sr: int, rng: np.random.Generator, vel: float = 1.0, rim: bool = False) -> np.ndarray:
    n = int(0.24 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    if rim:
        body = np.sin(2.0 * np.pi * 410.0 * t) * np.exp(-t * 48.0) * 0.48
        snap = _bandpass(rng.normal(0.0, 1.0, n), 1400.0, 5200.0, sr) * np.exp(-t * 55.0) * 0.35
        return _pan_stereo((body + snap) * 0.65 * vel, 0.06)
    pitch = 178.0 + 90.0 * np.exp(-t * 60.0)
    body = np.sin(2.0 * np.pi * np.cumsum(pitch) / sr) * np.exp(-t * 19.0) * 0.56
    wires = _bandpass(rng.normal(0.0, 1.0, n), 1100.0, 7600.0, sr) * np.exp(-t * 16.0) * 0.52
    crack = _highpass(rng.normal(0.0, 1.0, n), 3500.0, sr) * np.exp(-t * 95.0) * 0.25
    sig = np.tanh((body + wires + crack) * 1.25) * 0.62 * vel
    return _pan_stereo(sig, -0.05)


def _clap(sr: int, rng: np.random.Generator, vel: float = 0.8) -> np.ndarray:
    n = int(0.22 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    env = np.zeros(n, dtype=np.float64)
    for delay_ms in (0.0, 11.0, 21.0, 32.0):
        idx = int(delay_ms * 0.001 * sr)
        rem = n - idx
        if rem > 0:
            env[idx:] += np.exp(-np.arange(rem) / (0.012 * sr)) * (0.7 if delay_ms < 30 else 1.0)
    tail = np.exp(-t * 13.0) * 0.45
    noise = _bandpass(rng.normal(0.0, 1.0, n), 900.0, 4800.0, sr)
    sig = noise * (env * 0.45 + tail) * 0.45 * vel
    return _pan_stereo(sig, 0.14)


def _hihat(sr: int, rng: np.random.Generator, vel: float = 0.6, open_hat: bool = False) -> np.ndarray:
    dur = 0.26 if open_hat else 0.065
    n = int(dur * sr)
    t = np.arange(n, dtype=np.float64) / sr
    decay = 11.0 if open_hat else 65.0
    metallic = (
        np.sign(np.sin(2.0 * np.pi * 3170.0 * t)) * 0.20
        + np.sign(np.sin(2.0 * np.pi * 4420.0 * t)) * 0.18
        + np.sign(np.sin(2.0 * np.pi * 5980.0 * t)) * 0.14
        + rng.normal(0.0, 1.0, n) * 0.55
    )
    sig = _highpass(metallic, 5800.0, sr) * np.exp(-t * decay) * 0.22 * vel
    return _pan_stereo(sig, 0.24)


def _shaker(sr: int, rng: np.random.Generator, vel: float = 0.4) -> np.ndarray:
    n = int(0.08 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    env = np.sin(np.pi * np.minimum(1.0, t / 0.04)) * np.exp(-t * 36.0)
    sig = _bandpass(rng.normal(0.0, 1.0, n), 4500.0, 11000.0, sr) * env * 0.22 * vel
    return _pan_stereo(sig, -0.32)


def _crash(sr: int, rng: np.random.Generator, vel: float = 0.55) -> np.ndarray:
    n = int(1.15 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    metallic = (
        np.sign(np.sin(2.0 * np.pi * 2410.0 * t)) * 0.14
        + np.sign(np.sin(2.0 * np.pi * 3590.0 * t)) * 0.12
        + np.sign(np.sin(2.0 * np.pi * 5110.0 * t)) * 0.10
        + rng.normal(0.0, 1.0, n) * 0.65
    )
    sig = _bandpass(metallic, 3200.0, 12500.0, sr) * np.exp(-t * 3.1) * _env(n, 0.004, 0.12, sr) * 0.22 * vel
    return _pan_stereo(sig, -0.26)


def render_drums(
    bars: int,
    bpm: float,
    section_map: Sequence[str],
    *,
    swing: float = 0.08,
    seed: int = 20261208,
    sr: int = SAMPLE_RATE,
) -> np.ndarray:
    """Render section-aware pop-funk drums: sparse/dry verses, lifted choruses, silent breaks."""
    rng = np.random.default_rng(seed)
    bar_sec = 240.0 / bpm
    total = int(round(bars * bar_sec * sr))
    out = np.zeros((total, 2), dtype=np.float64)

    for bar in range(bars):
        sec = section_map[bar] if bar < len(section_map) else "verse"
        prev_sec = section_map[bar - 1] if bar > 0 and (bar - 1) < len(section_map) else ""
        if sec == "break":
            # Keep space open for verified animal audio!
            continue
        if sec == "chorus" and prev_sec != "chorus":
            _add_stereo(out, _step_sample(bar, 0, bpm, swing, sr), _crash(sr, rng, 0.52))
        for step in range(16):
            pos = _step_sample(bar, step, bpm, swing, sr)
            if sec == "intro":
                if step in (0, 8):
                    _add_stereo(out, pos, _kick(sr, 0.72))
                if step in (4, 12):
                    _add_stereo(out, pos, _snare(sr, rng, 0.62, rim=True))
                if step % 2 == 0:
                    _add_stereo(out, pos, _hihat(sr, rng, 0.42 if step % 4 == 0 else 0.26))
                continue
            if sec == "bridge":
                # Spacious half-time pocket so key changes and modulations hit hard
                if step in (0, 10):
                    _add_stereo(out, pos, _kick(sr, 0.85 if step == 0 else 0.65))
                if step == 8:
                    _add_stereo(out, pos, _snare(sr, rng, 0.78, rim=True))
                if step % 4 == 0:
                    _add_stereo(out, pos, _hihat(sr, rng, 0.36))
                continue

            # Kick pattern: tight funk pocket with chorus push
            kick_steps = (0, 6, 8, 14) if sec in {"chorus", "outro"} else (0, 7, 10)
            if step in kick_steps:
                vel = 1.0 if step == 0 else (0.86 if step == 8 else 0.74)
                _add_stereo(out, pos, _kick(sr, vel))

            # Snare on 2 and 4 + subtle ghost notes
            if step in (4, 12):
                _add_stereo(out, pos, _snare(sr, rng, 0.96 if sec == "chorus" else 0.82))
                if sec == "chorus":
                    _add_stereo(out, pos, _clap(sr, rng, 0.65))
            elif step in (9, 15) and sec != "pre":
                _add_stereo(out, pos, _snare(sr, rng, 0.20))

            # Swung 16th hats + open-hat pickup on step 14
            if step == 14 and sec in {"chorus", "verse"}:
                _add_stereo(out, pos, _hihat(sr, rng, 0.58, open_hat=True))
            elif step % 2 == 0:
                accent = 0.62 if step % 4 == 0 else 0.38
                _add_stereo(out, pos, _hihat(sr, rng, accent))
            elif sec == "chorus":
                _add_stereo(out, pos, _shaker(sr, rng, 0.42))

        # Subtle bar-4 turnaround fill
        if (bar + 1) % 4 == 0 and sec in {"verse", "pre", "chorus"}:
            for fill_step, vel in ((13, 0.35), (14, 0.52), (15, 0.68)):
                _add_stereo(out, _step_sample(bar, fill_step, bpm, swing, sr), _snare(sr, rng, vel, rim=fill_step == 13))

    return out.astype(np.float32)


def _bass_note(midi: float, dur_s: float, vel: float, sr: int = SAMPLE_RATE) -> np.ndarray:
    n = max(1, int(round(dur_s * sr)))
    t = np.arange(n, dtype=np.float64) / sr
    hz = midi_to_hz(midi)
    # Slight pitch settle on pluck attack for real electric-bass feel
    freq = hz * (1.0 + 0.014 * np.exp(-t * 48.0))
    phase = 2.0 * np.pi * np.cumsum(freq) / sr
    sub = np.sin(phase) * 0.68
    saw = (2.0 * ((phase / (2.0 * np.pi)) % 1.0) - 1.0) * 0.45
    harm = np.sin(2.0 * phase) * 0.25 + np.sin(3.0 * phase) * 0.12
    raw = sub + _lowpass(saw + harm, 420.0 + 900.0 * vel, sr, order=2)
    pluck_decay = 0.45 + 0.55 * np.exp(-t * 5.2)
    shaped = np.tanh(raw * 1.25) * pluck_decay * _env(n, 0.006, min(0.05, dur_s * 0.25), sr) * 0.48 * vel
    return _pan_stereo(shaped, 0.0)


def render_funk_bass(
    bars: int,
    bpm: float,
    chord_roots: Sequence[int],
    section_map: Sequence[str],
    *,
    swing: float = 0.08,
    sr: int = SAMPLE_RATE,
) -> np.ndarray:
    """Render punchy palm-muted funk/pop electric bass with octave pops."""
    bar_sec = 240.0 / bpm
    step_sec = bar_sec / 16.0
    total = int(round(bars * bar_sec * sr))
    out = np.zeros((total, 2), dtype=np.float64)

    for bar in range(bars):
        sec = section_map[bar] if bar < len(section_map) else "verse"
        if sec == "break":
            continue
        root = int(chord_roots[bar % len(chord_roots)])
        next_root = int(chord_roots[(bar + 1) % len(chord_roots)])
        if sec == "chorus":
            pattern = [
                (0, root, 2.2, 1.0),
                (3, root, 1.0, 0.72),
                (6, root + 12, 1.4, 0.86),
                (8, root, 2.0, 0.92),
                (11, root + 7, 1.2, 0.80),
                (14, next_root - 2, 1.5, 0.82),
            ]
        elif sec == "intro":
            pattern = [(0, root, 3.0, 0.82), (8, root, 2.5, 0.76), (14, root + 7, 1.4, 0.65)]
        elif sec == "bridge":
            pattern = [(0, root, 7.0, 0.88), (8, root + 7, 5.5, 0.78), (14, next_root - 1, 1.5, 0.72)]
        else:
            pattern = [
                (0, root, 2.4, 0.90),
                (6, root + 7, 1.2, 0.70),
                (10, root, 2.0, 0.82),
                (14, root + 10, 1.4, 0.72),
            ]
        for step, note, len_steps, vel in pattern:
            pos = _step_sample(bar, step, bpm, swing, sr)
            _add_stereo(out, pos, _bass_note(note, len_steps * step_sec, vel, sr))

    return out.astype(np.float32)


def _rhodes_voice(midi: float, dur_s: float, vel: float, pan: float, sr: int = SAMPLE_RATE) -> np.ndarray:
    n = max(1, int(round(dur_s * sr)))
    t = np.arange(n, dtype=np.float64) / sr
    hz = midi_to_hz(midi)
    fundamental = np.sin(2.0 * np.pi * hz * t) * np.exp(-t * 1.45)
    tine = np.sin(2.0 * np.pi * hz * 2.0 * t) * np.exp(-t * 4.2) * 0.24
    bell = np.sin(2.0 * np.pi * hz * 6.98 * t) * np.exp(-t * 22.0) * 0.08
    trem = 1.0 + 0.09 * np.sin(2.0 * np.pi * 4.6 * t)
    sig = (fundamental + tine + bell) * trem * _env(n, 0.008, min(0.14, dur_s * 0.3), sr) * 0.13 * vel
    return _pan_stereo(sig, pan)


def render_rhodes_chords(
    bars: int,
    bpm: float,
    chord_voicings: Sequence[Sequence[int]],
    section_map: Sequence[str],
    *,
    swing: float = 0.08,
    sr: int = SAMPLE_RATE,
) -> np.ndarray:
    """Render warm stereo Rhodes chords with syncopated funk stabs."""
    bar_sec = 240.0 / bpm
    step_sec = bar_sec / 16.0
    total = int(round(bars * bar_sec * sr))
    out = np.zeros((total, 2), dtype=np.float64)

    for bar in range(bars):
        sec = section_map[bar] if bar < len(section_map) else "verse"
        voicing = chord_voicings[bar % len(chord_voicings)]
        if sec == "break":
            # Hold one soft quiet pad chord so the animal field break never feels abruptly cut
            pos = _step_sample(bar, 0, bpm, swing, sr)
            for idx, note in enumerate(voicing):
                pan = -0.35 + (0.70 * idx / max(1, len(voicing) - 1))
                _add_stereo(out, pos, _rhodes_voice(note, bar_sec * 0.95, 0.35, pan, sr))
            continue
        hits = (
            [(0, 4.5, 0.85), (6, 2.2, 0.72), (10, 4.5, 0.80)]
            if sec == "chorus"
            else ([(0, 14.5, 0.62)] if sec == "bridge" else [(0, 3.5, 0.65), (10, 3.0, 0.58)])
        )
        for step, len_steps, vel in hits:
            pos = _step_sample(bar, step, bpm, swing, sr)
            for idx, note in enumerate(voicing):
                pan = -0.45 + (0.90 * idx / max(1, len(voicing) - 1))
                _add_stereo(out, pos + idx * int(0.008 * sr), _rhodes_voice(note, len_steps * step_sec, vel, pan, sr))

    return out.astype(np.float32)


def _karplus_pluck(midi: float, dur_s: float, bright: float, rng: np.random.Generator, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Karplus-Strong plucked guitar string for crisp rhythmic funk strums."""
    n = max(1, int(round(dur_s * sr)))
    hz = midi_to_hz(midi)
    period = max(4, int(round(sr / hz)))
    buf = rng.uniform(-1.0, 1.0, period).astype(np.float64)
    buf -= np.mean(buf)
    out = np.zeros(n, dtype=np.float64)
    damp = 0.985 - (1.0 - bright) * 0.045
    idx = 0
    for i in range(n):
        out[i] = buf[idx]
        nxt = (idx + 1) % period
        buf[idx] = damp * 0.5 * (buf[idx] + buf[nxt])
        idx = nxt
    return out * _env(n, 0.003, min(0.04, dur_s * 0.35), sr)


def render_pluck_guitar(
    bars: int,
    bpm: float,
    chord_voicings: Sequence[Sequence[int]],
    section_map: Sequence[str],
    *,
    swing: float = 0.08,
    seed: int = 20261209,
    sr: int = SAMPLE_RATE,
) -> np.ndarray:
    """Render tight muted funk-pop guitar chops that give choruses infectious bounce."""
    rng = np.random.default_rng(seed)
    bar_sec = 240.0 / bpm
    step_sec = bar_sec / 16.0
    total = int(round(bars * bar_sec * sr))
    out = np.zeros((total, 2), dtype=np.float64)

    for bar in range(bars):
        sec = section_map[bar] if bar < len(section_map) else "verse"
        if sec not in {"chorus", "outro", "intro"}:
            continue
        voicing = [n + 12 if n < 60 else n for n in chord_voicings[bar % len(chord_voicings)][:3]]
        chops = [(2, 0.9, 0.65, 0.8), (6, 1.3, 0.85, 0.95), (10, 0.9, 0.60, 0.75), (14, 1.4, 0.90, 0.95)]
        for step, len_steps, vel, bright in chops:
            pos = _step_sample(bar, step, bpm, swing, sr)
            for idx, note in enumerate(voicing):
                sig = _karplus_pluck(note, len_steps * step_sec, bright, rng, sr) * 0.085 * vel
                _add_stereo(out, pos + idx * int(0.006 * sr), _pan_stereo(sig, 0.34 if bar % 2 == 0 else -0.34))

    return _highpass(out, 240.0, sr).astype(np.float32)


def _horn_note(midi: float, dur_s: float, vel: float, pan: float, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Warm detuned brass-section note with punchy pop-funk filter swell."""
    n = max(1, int(round(dur_s * sr)))
    t = np.arange(n, dtype=np.float64) / sr
    hz = midi_to_hz(midi)
    sig = np.zeros(n, dtype=np.float64)
    for detune in (-0.0045, 0.0, 0.0048):
        phase = (hz * (1.0 + detune) * t) % 1.0
        saw = 2.0 * phase - 1.0
        sig += saw * 0.34
    # Warm low-passed brass core + brighter attack bite
    body = _lowpass(sig, 1450.0, sr, order=2)
    bite = _bandpass(sig, 900.0, 3200.0, sr, order=2) * np.exp(-t * 9.0) * 0.55
    swell = np.minimum(1.0, t / 0.028) * np.exp(-t * 1.1)
    env = _env(n, 0.014, min(0.08, dur_s * 0.30), sr)
    out = np.tanh((body + bite) * 1.15) * swell * env * 0.14 * vel
    return _pan_stereo(out, pan)


def render_horn_stabs(
    bars: int,
    bpm: float,
    chord_voicings: Sequence[Sequence[int]],
    section_map: Sequence[str],
    *,
    swing: float = 0.08,
    sr: int = SAMPLE_RATE,
) -> np.ndarray:
    """Render tight pop-funk brass horn stabs on chorus accents and pre-chorus lifts."""
    bar_sec = 240.0 / bpm
    step_sec = bar_sec / 16.0
    total = int(round(bars * bar_sec * sr))
    out = np.zeros((total, 2), dtype=np.float64)

    for bar in range(bars):
        sec = section_map[bar] if bar < len(section_map) else "verse"
        if sec not in {"chorus", "pre", "outro"}:
            continue
        voicing = [n + 12 if n < 57 else n for n in chord_voicings[bar % len(chord_voicings)][:3]]
        if sec == "pre":
            hits = [(0, 2.0, 0.65), (8, 3.0, 0.78), (12, 2.5, 0.88)]
        else:
            hits = [(0, 2.2, 0.86), (6, 1.4, 0.76), (14, 1.8, 0.90)] if bar % 2 == 0 else [(2, 1.4, 0.72), (10, 2.6, 0.84)]
        for step, len_steps, vel in hits:
            pos = _step_sample(bar, step, bpm, swing, sr)
            for idx, note in enumerate(voicing):
                pan = -0.38 + (0.76 * idx / max(1, len(voicing) - 1))
                _add_stereo(out, pos, _horn_note(note, len_steps * step_sec, vel, pan, sr))

    return _highpass(out, 180.0, sr).astype(np.float32)


def _marimba_note(midi: float, dur_s: float, vel: float, pan: float, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Crisp wooden marimba/kalimba pluck for instant earworm counter-melodies."""
    n = max(1, int(round(dur_s * sr)))
    t = np.arange(n, dtype=np.float64) / sr
    hz = midi_to_hz(midi)
    body = np.sin(2.0 * np.pi * hz * t) * np.exp(-t * 7.5)
    overtone = np.sin(2.0 * np.pi * hz * 4.0 * t) * np.exp(-t * 28.0) * 0.28
    click = np.sin(2.0 * np.pi * hz * 9.2 * t) * np.exp(-t * 90.0) * 0.12
    sig = (body + overtone + click) * _env(n, 0.002, min(0.06, dur_s * 0.35), sr) * 0.24 * vel
    return _pan_stereo(sig, pan)


def render_marimba_hook(
    bars: int,
    bpm: float,
    riff_notes: Sequence[tuple[int, int, float]],
    section_map: Sequence[str],
    *,
    active_sections: Sequence[str] = ("intro", "chorus", "outro"),
    bar_transpose: Sequence[int] | None = None,
    swing: float = 0.08,
    sr: int = SAMPLE_RATE,
) -> np.ndarray:
    """Render a repeating catchy earworm mallet riff (step, midi, vel) across active sections."""
    bar_sec = 240.0 / bpm
    step_sec = bar_sec / 16.0
    total = int(round(bars * bar_sec * sr))
    out = np.zeros((total, 2), dtype=np.float64)
    active = set(active_sections)

    for bar in range(bars):
        sec = section_map[bar] if bar < len(section_map) else "verse"
        if sec not in active:
            continue
        shift = int(bar_transpose[bar]) if bar_transpose and bar < len(bar_transpose) else 0
        for idx, (step, midi, vel) in enumerate(riff_notes):
            pos = _step_sample(bar, step % 16, bpm, swing, sr)
            pan = -0.24 if idx % 2 == 0 else 0.24
            _add_stereo(out, pos, _marimba_note(midi + shift, step_sec * 3.2, vel, pan, sr))

    return out.astype(np.float32)


def polish_vocal_stem(
    mono_or_stereo: np.ndarray,
    sr: int = SAMPLE_RATE,
    *,
    slapback_ms: float = 95.0,
    slapback_mix: float = 0.14,
    double_mix: float = 0.0,
) -> np.ndarray:
    """Apply clean studio vocal EQ, compression, slapback air, and optional chorus double."""
    arr = np.asarray(mono_or_stereo, dtype=np.float64)
    mono = arr[:, 0] if arr.ndim > 1 else arr.copy()
    mono = _highpass(mono, 95.0, sr, order=2)

    # Try Spotify Pedalboard for studio compressor + EQ + tiny room when available
    try:
        from pedalboard import Compressor, HighpassFilter, PeakFilter, Pedalboard, Reverb  # type: ignore[import-not-found]

        board = Pedalboard(
            [
                HighpassFilter(cutoff_frequency_hz=95.0),
                PeakFilter(cutoff_frequency_hz=280.0, gain_db=-2.2, q=1.2),
                PeakFilter(cutoff_frequency_hz=2900.0, gain_db=2.8, q=1.0),
                Compressor(threshold_db=-18.0, ratio=3.2, attack_ms=8.0, release_ms=75.0),
                Reverb(room_size=0.16, damping=0.65, wet_level=0.07, dry_level=0.95, width=0.6),
            ]
        )
        processed = board(mono.astype(np.float32), sr).astype(np.float64)
        stereo = np.column_stack((processed, processed))
    except Exception:
        # Pure-NumPy/SciPy fallback: gentle soft-knee compression + presence boost
        air = _bandpass(mono, 2200.0, 5200.0, sr) * 0.25
        comp = np.tanh((mono + air) * 1.4) / 1.25
        stereo = np.column_stack((comp, comp))

    # Crisp subtle stereo slapback delay for pop vocal presence
    delay_samples = int(round(slapback_ms * 0.001 * sr))
    if slapback_mix > 0 and delay_samples > 0 and delay_samples < len(stereo):
        slap = _bandpass(stereo[:, 0], 600.0, 3800.0, sr)
        stereo[delay_samples:, 0] += slap[:-delay_samples] * (slapback_mix * 0.75)
        stereo[delay_samples:, 1] += slap[:-delay_samples] * (slapback_mix * 1.15)

    if double_mix > 0:
        d1 = int(0.018 * sr)
        d2 = int(0.027 * sr)
        if d2 < len(stereo):
            stereo[d1:, 0] += stereo[:-d1, 0] * double_mix
            stereo[d2:, 1] += stereo[:-d2, 1] * double_mix

    return stereo.astype(np.float32)


def master_mix(
    stems: dict[str, tuple[np.ndarray, float]],
    *,
    ceiling_db: float = -1.0,
    target_rms_db: float = -13.5,
) -> np.ndarray:
    """Sum weighted stereo stems, apply warm tape glue, and enforce true-peak ceiling."""
    if not stems:
        raise ValueError("At least one stem is required")
    length = max(len(arr) for arr, _ in stems.values())
    mix = np.zeros((length, 2), dtype=np.float64)
    for arr, gain_db in stems.values():
        a = np.asarray(arr, dtype=np.float64)
        if a.ndim == 1:
            a = np.column_stack((a, a))
        gain = 10.0 ** (float(gain_db) / 20.0)
        mix[: len(a)] += a * gain

    rms = float(np.sqrt(np.mean(mix**2)))
    if rms > 1e-8:
        desired = 10.0 ** (target_rms_db / 20.0)
        mix *= min(3.5, desired / rms)

    # Gentle bus glue saturation
    mix = np.tanh(mix * 1.08) / math.tanh(1.08)
    peak = float(np.max(np.abs(mix)))
    ceiling = 10.0 ** (ceiling_db / 20.0)
    if peak > ceiling and peak > 0:
        mix *= ceiling / peak
    return mix.astype(np.float32)
