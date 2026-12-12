"""Voice-prompt conditioning, register safety, and catchy-hook score helpers.

Pure-Python core with no heavy ML/audio dependencies so score authoring and
pre-render catchiness audits run fast in unit tests and planning scripts.
"""

from __future__ import annotations

import math
import re
from typing import Any

from .singing_score import validate_score

DEFAULT_MIN_TAIL_SECONDS = 0.35
WORD_TOKEN_PATTERN = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")


def hz_to_midi(hz: float) -> float:
    """Convert fundamental frequency in Hz to fractional MIDI pitch."""
    if not math.isfinite(hz) or hz <= 0:
        raise ValueError("Frequency in Hz must be positive and finite")
    return 69.0 + 12.0 * math.log2(hz / 440.0)


def recommended_vocal_range(reference_midi_median: float) -> dict[str, int]:
    """Suggest starting notes for a render trial.

    Speech pitch alone cannot establish anyone's comfortable singing range.
    Check a sung take at the target notes before choosing a prompt.
    """
    if not math.isfinite(reference_midi_median) or not 24.0 <= reference_midi_median <= 96.0:
        raise ValueError("reference_midi_median must be a realistic MIDI value (24..96)")
    base = round(reference_midi_median)
    return {
        "reference_median_midi": base,
        "comfortable_low_midi": max(36, base - 2),
        "comfortable_high_midi": min(84, base + 13),
        "sweet_spot_low_midi": max(38, base + 1),
        "sweet_spot_high_midi": min(82, base + 11),
        "hard_warn_high_midi": min(86, base + 15),
    }


OCTAVE_WARNING = "Isolated octave jump in reference. Cross-check the syllable with another pitch estimator."


def validate_reference_prompt_score(reference_score: list[dict[str, Any]]) -> list[str]:
    """Check a single-phrase SoulX reference score for common conditioning traps."""
    validate_score(reference_score)
    if len(reference_score) != 1:
        raise ValueError("Reference prompt score must contain exactly one phrase")
    seg = reference_score[0]
    if float(seg["time"][0]) != 0.0:
        raise ValueError("Reference prompt must start at 0 ms")

    warnings: list[str] = []
    durations = [float(x) for x in seg["duration"].split()]
    pitches = [int(x) for x in seg["note_pitch"].split()]
    words = seg["text"].split()
    sung_pitches = [p for w, p in zip(words, pitches) if w != "<SP>" and p > 0]
    if not sung_pitches:
        raise ValueError("Reference prompt must contain at least one voiced note")
    total_sec = sum(durations)

    if len(sung_pitches) >= 4 and len(set(sung_pitches)) == 1:
        warnings.append(
            "Constant reference note_pitch detected (every word has the same MIDI note); "
            "measure actual per-word median F0 from the audio instead of hardcoding a flat note."
        )
    if any(abs(left - mid) >= 12 and abs(right - mid) >= 12 and abs(left - right) <= 5
           for left, mid, right in zip(sung_pitches, sung_pitches[1:], sung_pitches[2:])):
        warnings.append(OCTAVE_WARNING)
    if total_sec < 2.5:
        warnings.append(f"Reference prompt is very short ({total_sec:.2f}s); 3.5-6.5s gives steadier timbre conditioning.")
    elif total_sec > 8.5:
        warnings.append(f"Reference prompt is long ({total_sec:.2f}s); trimming to one crisp 4-6.5s phrase improves stability.")
    return warnings


def audit_score_catchiness(
    segments: list[dict[str, Any]],
    *,
    reference_midi_median: float | None = None,
) -> dict[str, Any]:
    """Inspect a SoulX score for sluggish phrasing, extreme pitch stretch, or flat contour.

    This is an authoring diagnostic before inference, not a claim of musical taste.
    """
    validate_score(segments)
    word_durations: list[float] = []
    sung_pitches: list[int] = []
    phrase_texts: list[str] = []
    warnings: list[str] = []

    for seg in segments:
        words = seg["text"].split()
        durations = [float(x) for x in seg["duration"].split()]
        pitches = [int(x) for x in seg["note_pitch"].split()]
        clean_words: list[str] = []
        for word, dur, pitch in zip(words, durations, pitches):
            if word == "<SP>":
                continue
            word_durations.append(dur)
            sung_pitches.append(pitch)
            clean_words.append(word.lower())
        if clean_words:
            phrase_texts.append(" ".join(clean_words))

    mean_word_dur = sum(word_durations) / max(1, len(word_durations))
    max_word_dur = max(word_durations) if word_durations else 0.0
    min_pitch = min(sung_pitches) if sung_pitches else 0
    max_pitch = max(sung_pitches) if sung_pitches else 0
    unique_pitches = len(set(sung_pitches))
    repeated_phrases = len(phrase_texts) - len(set(phrase_texts))

    if mean_word_dur > 0.62:
        warnings.append(
            f"Sluggish phrasing: mean word duration is {mean_word_dur:.2f}s "
            "(upbeat catchy pop hooks typically sit around 0.22-0.48s/word)."
        )
    if max_word_dur > 1.35:
        warnings.append(
            f"Very long held word ({max_word_dur:.2f}s); overly stretched words often sound warbly in zero-shot SVS."
        )
    if unique_pitches <= 2 and len(sung_pitches) >= 6:
        warnings.append("Melodic contour uses only 1-2 distinct pitches; add an interval leap or answering phrase.")
    if len(phrase_texts) >= 4 and repeated_phrases == 0:
        warnings.append("No repeated refrain phrase detected; repeating a crisp 2-5 word hook aids memorability.")

    range_info: dict[str, int] | None = None
    if reference_midi_median is not None:
        range_info = recommended_vocal_range(reference_midi_median)
        if max_pitch > range_info["hard_warn_high_midi"]:
            warnings.append(
                f"Register strain risk: highest target MIDI {max_pitch} exceeds recommended ceiling "
                f"{range_info['hard_warn_high_midi']} for reference median MIDI {range_info['reference_median_midi']}."
            )
        if min_pitch < range_info["comfortable_low_midi"] - 3:
            warnings.append(
                f"Low-end strain risk: lowest target MIDI {min_pitch} drops well below "
                f"reference median MIDI {range_info['reference_median_midi']}."
            )

    return {
        "phrase_count": len(segments),
        "word_count": len(word_durations),
        "mean_word_seconds": round(mean_word_dur, 3),
        "max_word_seconds": round(max_word_dur, 3),
        "min_midi": min_pitch,
        "max_midi": max_pitch,
        "unique_pitches": unique_pitches,
        "repeated_phrases": repeated_phrases,
        "recommended_range": range_info,
        "warnings": warnings,
        "ok": len(warnings) == 0,
    }


def build_phrase_segment(
    *,
    index: str,
    start_seconds: float,
    words: list[str],
    word_durations: list[float],
    pitches: list[int],
    phoneme_lookup: dict[str, str],
    lead_in_rest: float = 0.0,
    tail_rest: float = DEFAULT_MIN_TAIL_SECONDS,
    language: str = "English",
) -> dict[str, Any]:
    """Assemble one validated SoulX-Singer segment with explicit rests and ARPABET tokens."""
    if not words or not (len(words) == len(word_durations) == len(pitches)):
        raise ValueError("words, word_durations, and pitches must be nonempty and equal length")
    if start_seconds < 0:
        raise ValueError("start_seconds must be non-negative")
    if tail_rest < 0.3:
        raise ValueError("tail_rest must be at least 0.3 seconds")

    tokens_text: list[str] = []
    tokens_phone: list[str] = []
    tokens_dur: list[float] = []
    tokens_pitch: list[int] = []
    tokens_type: list[int] = []

    if lead_in_rest > 0:
        tokens_text.append("<SP>")
        tokens_phone.append("<SP>")
        tokens_dur.append(lead_in_rest)
        tokens_pitch.append(0)
        tokens_type.append(1)

    for word, dur, pitch in zip(words, word_durations, pitches):
        clean = word.strip()
        if clean == "<SP>":
            tokens_text.append("<SP>")
            tokens_phone.append("<SP>")
            tokens_dur.append(float(dur))
            tokens_pitch.append(0)
            tokens_type.append(1)
            continue
        key = clean.lower()
        if key not in phoneme_lookup:
            raise KeyError(f"Missing ARPABET phoneme entry for word {clean!r}")
        if pitch <= 0:
            raise ValueError(f"Sung word {clean!r} requires a positive MIDI pitch")
        tokens_text.append(clean)
        tokens_phone.append(phoneme_lookup[key])
        tokens_dur.append(float(dur))
        tokens_pitch.append(int(pitch))
        tokens_type.append(2)

    tokens_text.append("<SP>")
    tokens_phone.append("<SP>")
    tokens_dur.append(float(tail_rest))
    tokens_pitch.append(0)
    tokens_type.append(1)

    total_seconds = sum(tokens_dur)
    seg = {
        "index": str(index),
        "language": language,
        "time": [round(start_seconds * 1000.0), round((start_seconds + total_seconds) * 1000.0)],
        "duration": " ".join(f"{d:.4f}" for d in tokens_dur),
        "text": " ".join(tokens_text),
        "phoneme": " ".join(tokens_phone),
        "note_pitch": " ".join(str(p) for p in tokens_pitch),
        "note_type": " ".join(str(t) for t in tokens_type),
    }
    validate_score([seg])
    return seg


def build_pop_hook_score(
    *,
    bpm: float,
    phrases: list[dict[str, Any]],
    phoneme_lookup: dict[str, str],
    tail_rest_beats: float = 0.75,
) -> list[dict[str, Any]]:
    """Build a beat-locked SoulX vocal score from compact bar/beat phrase specs.

    Each phrase dict expects:
      - ``index``: string label
      - ``bar``: 1-based bar number (in 4/4)
      - ``beat_offset``: optional beat offset inside the bar (default 0.0)
      - ``words``: list of words (or ``<SP>`` for internal rhythmic rests)
      - ``beats``: list of note durations in quarter-note beats
      - ``pitches``: list of MIDI pitches (0 for ``<SP>``)
    """
    if bpm <= 0:
        raise ValueError("bpm must be positive")
    beat_sec = 60.0 / bpm
    tail_sec = max(DEFAULT_MIN_TAIL_SECONDS, tail_rest_beats * beat_sec)
    segments: list[dict[str, Any]] = []
    for phrase in phrases:
        bar = int(phrase["bar"])
        if bar < 1:
            raise ValueError("bar numbers are 1-based")
        beat_offset = float(phrase.get("beat_offset", 0.0))
        start_sec = ((bar - 1) * 4.0 + beat_offset) * beat_sec
        word_durs = [float(b) * beat_sec for b in phrase["beats"]]
        seg = build_phrase_segment(
            index=str(phrase["index"]),
            start_seconds=start_sec,
            words=list(phrase["words"]),
            word_durations=word_durs,
            pitches=[int(p) for p in phrase["pitches"]],
            phoneme_lookup=phoneme_lookup,
            tail_rest=tail_sec,
        )
        segments.append(seg)
    validate_score(segments)
    return segments
