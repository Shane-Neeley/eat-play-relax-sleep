#!/usr/bin/env python3
"""Derive a clean, gain-matched, F0-aligned SoulX-Singer prompt from a consented WAV.

Never modifies the original reference file. Writes a 24 kHz mono normalized
clip, an aligned reference JSON with per-word measured pyworld median F0, and a
privacy-safe manifest recording only file hashes and audio stats.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from eprs.autotune import sha256
from eprs.system import utc_now
from eprs.voice_reference import pitch_track
from eprs.vocal_prompt import (
    hz_to_midi,
    recommended_vocal_range,
    validate_reference_prompt_score,
)


def _phoneme_token(word: str, lookup: dict[str, list[list[str]]], custom: dict[str, str]) -> str:
    low = word.lower()
    if low in custom:
        return custom[low]
    entries = lookup.get(low)
    if not entries:
        raise KeyError(f"Word {word!r} not in cmudict; provide it via --custom-phonemes JSON")
    return "en_" + "-".join(entries[0])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Immutable consented human reference WAV.")
    parser.add_argument(
        "--words-json",
        type=Path,
        required=True,
        help="JSON list of {word, start, end} entries (in seconds relative to source) for the chosen phrase.",
    )
    parser.add_argument("--out-dir", type=Path, required=True, help="New output directory (refuses overwrite).")
    parser.add_argument("--consent", action="store_true", required=True, help="Confirm explicit speaker consent.")
    parser.add_argument("--target-rms-db", type=float, default=-18.0, help="Target phrase RMS dBFS before fades and tail (default: -18).")
    parser.add_argument("--highpass-hz", type=float, default=80.0, help="High-pass cutoff Hz (default: 80).")
    parser.add_argument("--tail-rest", type=float, default=0.35, help="Trailing silence in seconds (0.3–10, default 0.35).")
    parser.add_argument("--custom-phonemes", type=Path, help="Optional JSON map {word: 'en_P-H-O-N-E'}.")
    args = parser.parse_args()

    if not 0.3 <= args.tail_rest <= 10:
        parser.error("--tail-rest must be between 0.3 and 10 seconds")
    if not -120 <= args.target_rms_db <= 0:
        parser.error("--target-rms-db must be between -120 and 0")
    if args.out_dir.exists():
        parser.error(f"Output directory already exists: {args.out_dir}")

    try:
        import cmudict  # type: ignore[import-not-found]
        cmu: dict[str, list[list[str]]] = cmudict.dict()
    except ModuleNotFoundError:
        cmu = {}
    import numpy as np
    from scipy.signal import butter, resample_poly, sosfiltfilt
    import soundfile as sf

    words_spec: list[dict[str, Any]] = json.loads(args.words_json.read_text(encoding="utf-8"))
    if not isinstance(words_spec, list) or not words_spec:
        parser.error("--words-json must be a nonempty list of {word, start, end}")

    custom_phones: dict[str, str] = {}
    if args.custom_phonemes is not None:
        custom_phones = {k.lower(): v for k, v in json.loads(args.custom_phonemes.read_text(encoding="utf-8")).items()}

    with sf.SoundFile(args.source) as source:
        sr = source.samplerate
        if not 0 <= args.highpass_hz < sr / 2:
            parser.error("--highpass-hz must be nonnegative and below the Nyquist frequency")
        previous_end = 0.0
        for i, item in enumerate(words_spec):
            try:
                start, end = float(item["start"]), float(item["end"])
                word = item["word"]
            except (KeyError, TypeError, ValueError):
                parser.error(f"Invalid word record at index {i}")
            if not isinstance(word, str) or len(word.split()) != 1:
                parser.error(f"Expected one word at index {i}")
            if not previous_end <= start < end <= source.frames / sr or end - start < 0.001:
                parser.error(f"Word {i} must have ordered, non-overlapping timestamps inside the recording")
            previous_end = end
        phrase_start = float(words_spec[0]["start"])
        phrase_end = previous_end
        clip_start = max(0.0, phrase_start - 0.08)
        actual_lead = phrase_start - clip_start
        first = round(clip_start * sr)
        source.seek(first)
        audio = source.read(round(phrase_end * sr) - first, dtype="float64", always_2d=True)
    if len(audio) < 16 or not np.isfinite(audio).all():
        parser.error("Select a longer phrase with finite samples")
    channel = int(np.argmax(np.mean(audio**2, axis=0)))
    clip = audio[:, channel]

    # High-pass filter rumble before resampling to 24 kHz mono
    if args.highpass_hz > 0:
        sos = butter(4, args.highpass_hz, btype="highpass", fs=sr, output="sos")
        clip = sosfiltfilt(sos, clip)

    target_sr = 24000
    if sr != target_sr:
        gcd = int(np.gcd(sr, target_sr))
        clip = resample_poly(clip, target_sr // gcd, sr // gcd)

    # Normalize RMS cleanly with soft peak ceiling at -1.5 dBFS
    rms = float(np.sqrt(np.mean(clip**2)))
    if rms <= 1e-8:
        parser.error("Selected phrase clip is effectively silent")
    desired_rms = 10.0 ** (args.target_rms_db / 20.0)
    gain = desired_rms / rms
    peak_ceiling = 10.0 ** (-1.5 / 20.0)
    if float(np.max(np.abs(clip))) * gain > peak_ceiling:
        gain = peak_ceiling / float(np.max(np.abs(clip)))
    clip = clip * gain

    # Short anti-click fades and explicit trailing rest
    fade = min(len(clip) // 8, round(0.01 * target_sr))
    if fade > 1:
        clip[:fade] *= np.linspace(0.0, 1.0, fade)
        clip[-fade:] *= np.linspace(1.0, 0.0, fade)
    tail_samples = round(args.tail_rest * target_sr)
    clip = np.concatenate([clip, np.zeros(tail_samples, dtype=np.float64)])

    # Measure real F0 contour with PyWorld DIO + StoneMask
    f0, times = pitch_track(np.ascontiguousarray(clip), target_sr)
    voiced_all = f0[np.isfinite(f0) & (f0 > 45.0)]
    if len(voiced_all) < 2:
        parser.error("No reliable voiced pitch in this prompt. Select a different phrase.")
    fallback_midi = round(hz_to_midi(float(np.median(voiced_all))))

    tokens_text: list[str] = []
    tokens_phone: list[str] = []
    tokens_dur: list[float] = []
    tokens_pitch: list[int] = []
    tokens_type: list[int] = []

    cursor = 0.0
    if actual_lead >= 0.02:
        tokens_text.append("<SP>")
        tokens_phone.append("<SP>")
        tokens_dur.append(actual_lead)
        tokens_pitch.append(0)
        tokens_type.append(1)
        cursor = actual_lead

    measured_word_midis: list[float] = []
    for item in words_spec:
        word = str(item["word"]).strip()
        w_start = float(item["start"]) - clip_start
        w_end = float(item["end"]) - clip_start
        if w_start - cursor >= 0.04:
            gap = w_start - cursor
            tokens_text.append("<SP>")
            tokens_phone.append("<SP>")
            tokens_dur.append(gap)
            tokens_pitch.append(0)
            tokens_type.append(1)
            cursor = w_start
        dur = w_end - cursor
        left, right = np.searchsorted(times, [w_start, w_end])
        window_f0 = f0[left:right]
        window_f0 = window_f0[np.isfinite(window_f0) & (window_f0 > 45.0)]
        if len(window_f0):
            midi_val = hz_to_midi(float(np.median(window_f0)))
            measured_word_midis.append(midi_val)
            note_midi = round(midi_val)
        else:
            note_midi = fallback_midi
        tokens_text.append(word)
        tokens_phone.append(_phoneme_token(word, cmu, custom_phones))
        tokens_dur.append(dur)
        tokens_pitch.append(note_midi)
        tokens_type.append(2)
        cursor = w_end

    if not measured_word_midis:
        parser.error("No word has measurable pitch. Check the word timestamps.")
    median_midi = float(np.median(measured_word_midis))

    # Trailing rest matches exact remaining audio length
    actual_dur = len(clip) / target_sr
    final_rest = actual_dur - cursor
    tokens_text.append("<SP>")
    tokens_phone.append("<SP>")
    tokens_dur.append(final_rest)
    tokens_pitch.append(0)
    tokens_type.append(1)

    segment = [
        {
            "index": "consented-prompt",
            "language": "English",
            "time": [0, round(sum(tokens_dur) * 1000.0)],
            "duration": " ".join(f"{d:.4f}" for d in tokens_dur),
            "text": " ".join(tokens_text),
            "phoneme": " ".join(tokens_phone),
            "note_pitch": " ".join(str(p) for p in tokens_pitch),
            "note_type": " ".join(str(t) for t in tokens_type),
        }
    ]
    warnings = validate_reference_prompt_score(segment)
    if abs(actual_dur - sum(map(float, segment[0]["duration"].split()))) > 0.025:
        parser.error("Reference audio duration must match the aligned score")
    estimated = len(words_spec) - len(measured_word_midis)
    if estimated:
        warnings.append(f"{estimated} words lacked a pitch estimate and used the phrase median.")
    recommended_range = recommended_vocal_range(median_midi)

    args.out_dir.mkdir(parents=True)
    prompt_wav = args.out_dir / "prompt.wav"
    prompt_json = args.out_dir / "prompt.json"
    sf.write(prompt_wav, clip.astype(np.float32), target_sr, subtype="PCM_24")
    prompt_json.write_text(json.dumps(segment, indent=2) + "\n", encoding="utf-8")

    manifest = {
        "schema": "eprs.soulx-prompt/v1",
        "created_at": utc_now(),
        "consent": True,
        "source_sha256": sha256(args.source),
        "prompt_wav_sha256": sha256(prompt_wav),
        "prompt_json_sha256": sha256(prompt_json),
        "sample_rate": target_sr,
        "duration_seconds": round(actual_dur, 4),
        "clip_rms_dbfs": round(float(20 * np.log10(np.sqrt(np.mean(clip**2)) + 1e-9)), 2),
        "clip_peak_dbfs": round(float(20 * np.log10(np.max(np.abs(clip)) + 1e-9)), 2),
        "measured_median_midi": round(median_midi, 2),
        "measured_word_count": len(measured_word_midis),
        "estimated_word_count": estimated,
        "analysis_channel": channel,
        "recommended_range": recommended_range,
        "warnings": warnings,
    }
    (args.out_dir / "prompt-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
