"""A high-rate JEV conductor for notes, tones, lyric cells, voices, and JSON visuals."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
import json
import os
import random
from typing import Any

from .audio import render
from .beat import Beat, Track, dumps
from .jev import JevClient, JevError, decision_mode_info, load_api_key


DEFAULT_MODEL = "jev-latest"
DEFAULT_DECISION_HZ = 2.0
INPUT_USD_PER_MILLION = 0.042
OUTPUT_USD_PER_MILLION = 0.0

EVENT_OPTIONS = {
    "kick": "place a low rhythmic anchor now",
    "snare": "answer with a backbeat or sharp percussive reply",
    "bass": "move the low register with the selected note",
    "tone": "sustain the selected tone color and note",
    "chord": "open a three-note harmonic shape around the selected note",
    "arp": "turn the selected note into a quick melodic figure",
    "lyric": "place a lyric cell and let the selected voice speak or sing it",
    "animal": "leave a small wild-source pocket for the next transition",
    "space": "remove events and leave a deliberate gap",
}
NOTE_OPTIONS = {
    "C3": "deep root",
    "D3": "low step",
    "E3": "open third",
    "G3": "fifth / lift",
    "A3": "warm sixth",
    "C4": "center",
    "D4": "bright step",
    "E4": "upper third",
    "G4": "upper fifth",
    "A4": "shimmer",
    "C5": "high return",
    "D5": "edge note",
}
TONE_OPTIONS = {
    "sub": "rounded low sine and body",
    "warm": "soft harmonic pad with slow bloom",
    "glass": "bell-like upper partials",
    "lead": "focused melodic edge with vibrato",
    "air": "thin high tone with a long breath",
}
VOICE_OPTIONS = {
    "none": "no voice in this decision",
    "voice-a": "original synthetic close-mic voice A",
    "voice-b": "original synthetic bright voice B",
}
LYRIC_CELLS = {
    "signal-wakes": "Signal wakes inside the wire",
    "turn-the-dark": "Turn the dark into a choir",
    "open-the-gate": "Open the gate, let the colors run",
    "after-the-beat": "After the beat, another one",
    "read-the-shape": "Read the shape, then change the shape",
    "body-of-light": "Body of light, no escape",
    "rise-and-call": "Rise when the low notes call",
    "room-inside": "Leave a room inside it all",
}

QUESTIONS = {
    "event": {
        "type": "choice",
        "instructions": (
            "Choose one concrete musical event for the next slice. Compose a real 16-bar song by rotating "
            "through groove, harmony, melody, vocal, wild, and space. Favor contrast and repetition with "
            "mutation; keep kick, bass, snare, arp, or chord activity alive. Do not choose lyric or space "
            "for more than two consecutive requests unless the transition is deliberately dramatic."
        ),
        "criteria": EVENT_OPTIONS,
    },
    "note": {
        "type": "choice",
        "instructions": "Choose the next authored note from the available note cells.",
        "criteria": NOTE_OPTIONS,
    },
    "tone": {
        "type": "choice",
        "instructions": "Choose the next synthesis tone color; do not keep one timbre forever.",
        "criteria": TONE_OPTIONS,
    },
    "voice": {
        "type": "choice",
        "instructions": (
            "Choose the vocal color for the next slice. During a vocal window, select voice-a or voice-b "
            "and make the lyric audible; choose none for an intentional instrumental rest. The song needs "
            "several contrasting vocal moments, not an all-instrumental result."
        ),
        "criteria": VOICE_OPTIONS,
    },
    "lyric": {
        "type": "choice",
        "instructions": (
            "Choose one short authored lyric cell. When the state marks a vocal window, pair it with a "
            "voice choice and make a memorable lyric entrance."
        ),
        "criteria": LYRIC_CELLS,
    },
    "energy": {
        "type": "score",
        "instructions": "Score the next slice from retreat to surge; shape the transition, not a review.",
        "criteria": [
            "0 = retreat and thin the texture",
            "1 = hold the current energy",
            "2 = lift motion or brightness",
            "3 = surge into the most active option",
        ],
    },
    "wild": {
        "type": "noul",
        "instructions": "Should this slice leave space for a short wild-source gesture?",
        "criteria": {
            "true": "A wild gesture would sharpen the transition.",
            "false": "Keep the next slice entirely synthetic.",
        },
    },
}


class JevJsonError(RuntimeError):
    """An actionable error in the high-rate JEV song lane."""


def _answer(response: dict[str, Any], key: str) -> dict[str, Any]:
    value = response.get("answers", {}).get(key, {})
    return value if isinstance(value, dict) else {}


def _choice(response: dict[str, Any], key: str, options: dict[str, str], fallback: str) -> tuple[str, float | None]:
    answer = _answer(response, key)
    value = answer.get("choice")
    confidence = answer.get("confidence")
    if value not in options:
        return fallback, None
    return str(value), float(confidence) if isinstance(confidence, (int, float)) else None


def _fallback(tick: int, rng: random.Random, previous: dict[str, str]) -> dict[str, Any]:
    event = ("kick", "bass", "tone", "arp", "snare", "lyric", "space")[tick % 7]
    note = tuple(NOTE_OPTIONS)[(tick * 3 + rng.randrange(2)) % len(NOTE_OPTIONS)]
    tone = tuple(TONE_OPTIONS)[tick % len(TONE_OPTIONS)]
    voice = "voice-a" if tick % 5 == 0 else "none"
    lyric = tuple(LYRIC_CELLS)[tick % len(LYRIC_CELLS)]
    return {
        "event": event,
        "note": note,
        "tone": tone,
        "voice": voice,
        "lyric": lyric,
        "energy": 1.0,
        "wild": 0.0,
        "answer_confidence": {},
        "action_source": "local-fallback",
    }


def _state(
    *,
    tick: int,
    elapsed_seconds: float,
    duration_seconds: float,
    tempo: float,
    decision_hz: float,
    energy: float,
    previous: dict[str, str],
    decision_mode: str,
) -> dict[str, Any]:
    mode_info = decision_mode_info(decision_mode)
    progress = elapsed_seconds / max(duration_seconds, 0.001)
    phase = "eat" if progress < 0.2 else "play" if progress < 0.58 else "relax" if progress < 0.82 else "sleep"
    return {
        "clock": {
            "tick": tick,
            "elapsed_seconds": round(elapsed_seconds, 3),
            "duration_seconds": round(duration_seconds, 3),
            "decision_hz": decision_hz,
            "tempo_bpm": tempo,
            "bar": int(elapsed_seconds / (60.0 / tempo * 4.0)) + 1,
            "beat": int(elapsed_seconds / (60.0 / tempo)) % 4 + 1,
        },
        "eprs_phase": phase,
        "decision": {
            "mode": decision_mode,
            "controller": mode_info["controller"],
            "reason_codes": mode_info["reason_codes"],
            "boundary": "JEV receives encoded state; it does not receive or listen to audio.",
        },
        "musical_state": {
            "energy": round(max(0.0, min(1.0, energy)), 3),
            "previous_event": previous.get("event", "none"),
            "previous_note": previous.get("note", "none"),
            "previous_tone": previous.get("tone", "none"),
            "previous_voice": previous.get("voice", "none"),
            "json_pointer": "event.note.tone.voice.lyric.energy.wild",
            "density_hint": "change at least one field; keep a pocket every bar",
            "arrangement_directive": (
                "foundation slot: favor kick, bass, or tone"
                if tick % 16 < 4
                else "backbeat slot: favor snare, arp, or kick"
                if tick % 16 < 8
                else "harmony slot: favor chord, tone, or bass"
                if tick % 16 < 12
                else "breath slot: favor lyric, animal, or space, then set up the next bar"
            ),
            "vocal_window": tick % 8 in (0, 1),
            "vocal_directive": (
                "A vocal entrance is invited now: choose voice-a or voice-b and a lyric cell."
                if tick % 8 in (0, 1)
                else "Instrumental space is welcome; use a voice only when it creates contrast."
            ),
        },
        "lyric_cells": LYRIC_CELLS,
        "voice_roles": VOICE_OPTIONS,
    }


def conduct(
    *,
    duration_seconds: float,
    tempo: float,
    decision_hz: float = DEFAULT_DECISION_HZ,
    seed: int = 20260919,
    client: JevClient | None = None,
    decision_mode: str = "mid-roll",
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if duration_seconds <= 0 or tempo <= 0:
        raise ValueError("duration_seconds and tempo must be positive")
    if not 0.25 <= decision_hz <= 8.0:
        raise ValueError("decision_hz must be between 0.25 and 8")
    mode_info = decision_mode_info(decision_mode)
    ticks = max(1, int(duration_seconds * decision_hz))
    rng = random.Random(seed)
    previous: dict[str, str] = {}
    energy = 0.42
    decisions: list[dict[str, Any]] = []
    failures: list[str] = []
    provider_failed = False
    input_tokens = 0
    output_tokens = 0

    for tick in range(ticks):
        elapsed = tick / decision_hz
        state = _state(
            tick=tick,
            elapsed_seconds=elapsed,
            duration_seconds=duration_seconds,
            tempo=tempo,
            decision_hz=decision_hz,
            energy=energy,
            previous=previous,
            decision_mode=decision_mode,
        )
        response: dict[str, Any] = {"model": "local-fallback", "answers": {}}
        if client is not None and not provider_failed:
            try:
                response = client.system_one(state, QUESTIONS)
            except JevError as exc:
                provider_failed = True
                failures.append(str(exc))
        fallback = _fallback(tick, rng, previous)
        event, event_conf = _choice(response, "event", EVENT_OPTIONS, fallback["event"])
        note, note_conf = _choice(response, "note", NOTE_OPTIONS, fallback["note"])
        tone, tone_conf = _choice(response, "tone", TONE_OPTIONS, fallback["tone"])
        voice, voice_conf = _choice(response, "voice", VOICE_OPTIONS, fallback["voice"])
        lyric, lyric_conf = _choice(response, "lyric", LYRIC_CELLS, fallback["lyric"])
        score_answer = _answer(response, "energy")
        score = score_answer.get("score")
        if not isinstance(score, (int, float)):
            score = fallback["energy"]
        wild = _answer(response, "wild").get("noul")
        if not isinstance(wild, (int, float)):
            wild = fallback["wild"]
        usage = response.get("usage", {}) if isinstance(response.get("usage"), dict) else {}
        input_tokens += int(usage.get("input_tokens", 0) or 0)
        output_tokens += int(usage.get("output_tokens", 0) or 0)
        direct = response.get("model") != "local-fallback" and all(
            value is not None for value in (event_conf, note_conf, tone_conf, voice_conf, lyric_conf)
        )
        decision = {
            "tick": tick,
            "elapsed_seconds": round(elapsed, 3),
            "state": state,
            "event": event,
            "note": note,
            "tone": tone,
            "voice": voice,
            "lyric": lyric,
            "lyric_text": LYRIC_CELLS[lyric],
            "energy": float(score),
            "wild_probability": max(0.0, min(1.0, float(wild))),
            "call": event == "animal" or float(wild) >= 0.72,
            "answer_confidence": {
                "event": event_conf,
                "note": note_conf,
                "tone": tone_conf,
                "voice": voice_conf,
                "lyric": lyric_conf,
            },
            "action_source": "jev-json" if direct else "local-fallback",
            "model": response.get("model"),
            "usage": usage,
            "response": response,
        }
        decisions.append(decision)
        previous = {key: str(decision[key]) for key in ("event", "note", "tone", "voice")}
        energy = max(0.12, min(0.92, energy + (float(score) - 1.35) * 0.07))

    total_tokens = input_tokens + output_tokens
    voice_counts = Counter(item["voice"] for item in decisions)
    evidence = {
        "provider": "TypeSafe Jev" if client is not None else "local-fallback",
        "model": client.model if client is not None else "local-fallback",
        "endpoint": client.endpoint if client is not None else None,
        "decision_hz": decision_hz,
        "decision_mode": decision_mode,
        "decision_controller": mode_info["controller"],
        "decision_reason_codes": mode_info["reason_codes"],
        "decisions": len(decisions),
        "direct_jev_json_decisions": sum(item["action_source"] == "jev-json" for item in decisions),
        "requests_attempted": sum(item["response"].get("model") != "local-fallback" for item in decisions),
        "provider_failed_after_first_error": provider_failed,
        "failures": failures,
        "voice_choices": dict(voice_counts),
        "audible_vocal_events": sum(item["event"] == "lyric" and item["voice"] != "none" for item in decisions),
        "tokens": {
            "input": input_tokens,
            "output": output_tokens,
            "total": total_tokens,
        },
        "billing": {
            "input_usd_per_million_tokens": INPUT_USD_PER_MILLION,
            "output_usd_per_million_tokens": OUTPUT_USD_PER_MILLION,
            "estimated_cost_usd": round(input_tokens / 1_000_000 * INPUT_USD_PER_MILLION, 6),
            "basis": "Estimated from the operator-supplied TypeSafe console rate: $0.042/M input; output shown as free.",
        },
        "secret_recording_policy": "API key is never written to EPRS artifacts",
    }
    return decisions, evidence


def _empty_steps(total_steps: int) -> list[str]:
    return ["."] * total_steps


def _put(steps: list[str], index: int, value: str) -> None:
    if 0 <= index < len(steps):
        steps[index] = value


def build_beat(
    *,
    title: str,
    tempo: float,
    bars: int,
    seed: int,
    decisions: list[dict[str, Any]],
    source: Path,
    voice_samples: dict[str, dict[str, str]],
    animal_sample: str | None = None,
) -> Beat:
    total_steps = bars * 16
    seconds_per_step = 60.0 / tempo / 4.0
    kick = _empty_steps(total_steps)
    snare = _empty_steps(total_steps)
    hat = _empty_steps(total_steps)
    stick = _empty_steps(total_steps)
    bass = _empty_steps(total_steps)
    tone_steps = {voice: _empty_steps(total_steps) for voice in ("warm", "glass", "lead", "air", "sub")}
    arp = _empty_steps(total_steps)
    wild = _empty_steps(total_steps)
    voice_steps: dict[tuple[str, str], list[str]] = {}
    for voice, samples in voice_samples.items():
        for lyric in samples:
            voice_steps[(voice, lyric)] = _empty_steps(total_steps)
    rng = random.Random(seed)
    note_names = tuple(NOTE_OPTIONS)
    for item in decisions:
        step = min(total_steps - 1, max(0, round(float(item["elapsed_seconds"]) / seconds_per_step)))
        event = item["event"]
        note = item["note"]
        tone = item["tone"]
        if event == "kick":
            _put(kick, step, "X")
        elif event == "snare":
            _put(snare, step, "X")
        elif event == "bass":
            _put(bass, step, note)
        elif event in {"tone", "chord"}:
            token = note
            if event == "chord":
                root_index = note_names.index(note)
                token = "+".join((note, note_names[(root_index + 2) % len(note_names)], note_names[(root_index + 4) % len(note_names)]))
            _put(tone_steps[tone], step, token)
        elif event == "arp":
            _put(arp, step, note)
            if step + 2 < total_steps:
                _put(arp, step + 2, note_names[(note_names.index(note) + 2) % len(note_names)])
        elif event == "lyric":
            voice = item["voice"]
            if (voice, item["lyric"]) in voice_steps:
                _put(voice_steps[(voice, item["lyric"])], step, "X")
        elif event == "animal":
            _put(wild, step, "X")
        elif event == "space":
            if step < total_steps:
                hat[step] = "."
                stick[step] = "."
        if item.get("call") and animal_sample:
            _put(wild, step, "X")
        if item["energy"] >= 2.2:
            _put(hat, step, "o")
        if item["energy"] <= 0.6:
            _put(stick, step, ".")
    for step in range(2, total_steps, 4):
        if kick[step] == "." and rng.random() < 0.82:
            kick[step] = "g"
    tracks = [
        Track("jev-kick", "kick", kick, {"gain": "0.68", "humanize_ms": "3"}),
        Track("jev-snare", "snare", snare, {"gain": "0.48", "humanize_ms": "5"}),
        Track("jev-hat", "hat", hat, {"gain": "0.18", "humanize_ms": "3"}),
        Track("jev-stick", "stick", stick, {"gain": "0.20", "humanize_ms": "7", "pan": "0.24"}),
        Track("jev-bass-notes", "notes", bass, {"voice": "sub", "length": "1.6", "gain": "0.42"}),
        Track("jev-arp", "notes", arp, {"voice": "pluck", "length": "0.6", "gain": "0.23", "pan": "0.18"}),
    ]
    tone_gains = {"warm": "0.22", "glass": "0.24", "lead": "0.20", "air": "0.16", "sub": "0.28"}
    for voice, steps in tone_steps.items():
        tracks.append(Track(f"jev-tone-{voice}", "notes", steps, {"voice": voice, "length": "2.4", "gain": tone_gains[voice]}))
    for (voice, lyric), steps in voice_steps.items():
        tracks.append(Track(
            f"{voice}-{lyric}",
            "vocal-cue",
            steps,
            {"sample": voice_samples[voice][lyric], "gain": "0.34", "pan": "-0.20" if voice == "voice-a" else "0.20", "sample_level": "rms", "sample_target_rms": "0.10"},
        ))
    if animal_sample:
        tracks.append(Track("jev-wild-pocket", "animal-call", wild, {"sample": animal_sample, "gain": "0.26", "pan": "0.14", "sample_level": "rms", "sample_target_rms": "0.08"}))
    return Beat(title=title, tempo=tempo, bars=bars, seed=seed, source=source, tracks=tracks, swing=0.53)


def _voice_samples(song_path: Path, code_dir: Path, voice_a_dir: str | Path, voice_b_dir: str | Path) -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    for voice, directory in (("voice-a", voice_a_dir), ("voice-b", voice_b_dir)):
        directory_path = Path(directory).expanduser()
        if not directory_path.is_absolute():
            directory_path = song_path / directory_path
        directory_path = directory_path.resolve()
        samples: dict[str, str] = {}
        for lyric in LYRIC_CELLS:
            path = directory_path / f"{lyric}.wav"
            if path.is_file():
                samples[lyric] = os.path.relpath(path, code_dir)
        if samples:
            result[voice] = samples
    return result


def render_json_song(
    song: str | Path,
    *,
    key_file: str | Path | None = None,
    title: str = "JEV Writes the JSON Garden",
    tempo: float = 100.0,
    bars: int = 16,
    decision_hz: float = DEFAULT_DECISION_HZ,
    seed: int = 20260919,
    offline: bool = False,
    model: str = DEFAULT_MODEL,
    voice_a_dir: str | Path = "audio/voices/voice-a",
    voice_b_dir: str | Path = "audio/voices/voice-b",
    animal_sample: str | Path | None = None,
    decision_mode: str = "mid-roll",
) -> dict[str, Any]:
    song_path = Path(song).expanduser().resolve()
    if not (song_path / "song.json").is_file():
        raise FileNotFoundError(f"EPRS song manifest not found: {song_path / 'song.json'}")
    duration = bars * 4 * 60.0 / tempo
    client: JevClient | None = None
    key_source = "offline local fallback"
    if not offline:
        key, key_source = load_api_key(key_file)
        client = JevClient(api_key=key, model=model)
    decisions, evidence = conduct(
        duration_seconds=duration,
        tempo=tempo,
        decision_hz=decision_hz,
        seed=seed,
        client=client,
        decision_mode=decision_mode,
    )
    code_dir = song_path / "code"
    beats_dir = song_path / "beats"
    notes_dir = song_path / "notes" / "jev"
    code_dir.mkdir(parents=True, exist_ok=True)
    beats_dir.mkdir(parents=True, exist_ok=True)
    notes_dir.mkdir(parents=True, exist_ok=True)
    source_path = code_dir / "jev-json-garden.beat"
    output_path = beats_dir / "jev-json-garden-live.wav"
    trace_path = notes_dir / "json-decision-trace.json"
    run_path = notes_dir / "json-run.json"
    lyrics_path = notes_dir / "lyrics.json"
    for path in (source_path, output_path, trace_path, run_path, lyrics_path):
        if path.exists():
            raise FileExistsError(f"Refusing to overwrite JEV JSON artifact: {path}")

    voice_samples = _voice_samples(song_path, code_dir, voice_a_dir, voice_b_dir)
    animal_reference: str | None = None
    if animal_sample:
        raw = Path(animal_sample).expanduser()
        sample_path = (song_path / raw).resolve() if not raw.is_absolute() else raw.resolve()
        if not sample_path.is_file() or not sample_path.is_relative_to(song_path):
            raise JevJsonError("animal sample must be an existing song-local WAV")
        animal_reference = os.path.relpath(sample_path, code_dir)
    beat = build_beat(
        title=title,
        tempo=tempo,
        bars=bars,
        seed=seed,
        decisions=decisions,
        source=source_path,
        voice_samples=voice_samples,
        animal_sample=animal_reference,
    )
    source_path.write_text(dumps(beat), encoding="utf-8")
    render(beat, output_path)
    trace_path.write_text(json.dumps({"schema": "eprs.jev-json-decision-trace/v1", "questions": QUESTIONS, "decisions": decisions}, indent=2) + "\n", encoding="utf-8")
    lyrics_path.write_text(json.dumps({"schema": "eprs.jev-lyrics/v1", "cells": LYRIC_CELLS, "selected": dict(Counter(item["lyric"] for item in decisions if item["event"] == "lyric"))}, indent=2) + "\n", encoding="utf-8")
    run = {
        "schema": "eprs.jev-json-run/v1",
        "title": title,
        "model": model if client is not None else "local-fallback",
        "key_source": "operator-supplied; not recorded" if client is not None else key_source,
        "tempo_bpm": tempo,
        "bars": bars,
        "duration_seconds": round(duration, 3),
        "decision_hz": decision_hz,
        "decision_mode": decision_mode,
        "decision_profile": decision_mode_info(decision_mode),
        "seed": seed,
        "voices": sorted(voice_samples),
        "animal_sample": animal_reference,
        "provider": evidence,
        "source": str(source_path.relative_to(song_path)),
        "audio": str(output_path.relative_to(song_path)),
        "decision_trace": str(trace_path.relative_to(song_path)),
        "lyrics": str(lyrics_path.relative_to(song_path)),
        "boundary": "JEV selected typed JSON musical fields; EPRS rendered and bounded the arrangement locally.",
    }
    run_path.write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")
    return {"run": run, "source": str(source_path), "audio": str(output_path), "trace": str(trace_path), "run_record": str(run_path), "lyrics": str(lyrics_path)}
