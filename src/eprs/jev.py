"""Jev as a bounded, text-state musical conductor for EPRS.

Jev does not accept audio and does not generate prose. EPRS therefore turns a
small, inspectable musical state into three typed questions, then lets local
code translate the answers into BeatScript events. The renderer remains
deterministic once the decision record has been captured.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import random
import urllib.error
import urllib.request
from typing import Any

from .audio import render
from .beat import Beat, Track, dumps


API_ENDPOINT = "https://api.typesafe.ai/v1/systemone"
DEFAULT_MODEL = "jev-latest"
DEFAULT_DECISION_HZ = 1.0
DEFAULT_CONFIDENCE_FLOOR = 0.10
MIN_DECISION_HZ = 0.25
MAX_DECISION_HZ = 8.0
DECISION_MODES = ("preplanned", "mid-roll")
MID_ROLL_REASON_CODES = (
    "emergent-transition",
    "controlled-variation",
    "local-repair",
    "source-response",
    "exploration-speed",
)
DECISION_MODE_PROFILES = {
    "preplanned": {
        "label": "Pre-planned score",
        "controller": "authored-score",
        "summary": "Author the important form and events before rendering.",
        "best_when": [
            "the hook, lyric, large-form arc, or exact transition must be deliberate",
            "repeatability matters more than local variation",
            "a provider round-trip would add more latency than musical value",
        ],
        "tradeoffs": [
            "less room to respond to the immediately preceding event",
            "repairing one weak moment may require revising the wider score",
        ],
        "guardrails": [
            "keep the editable score and render evidence",
            "review the complete candidate before treating the arrangement as successful",
        ],
    },
    "mid-roll": {
        "label": "Mid-roll JEV conductor",
        "controller": "jev",
        "summary": "Ask for one bounded musical choice from the current text state, then continue the roll.",
        "best_when": [
            "the next transition is uncertain and contrast matters more than a fixed answer",
            "a repeated section needs controlled variation without abandoning its identity",
            "a local weak spot can be repaired with one anchor, pocket, lift, or texture",
            "a documented source gesture may or may not earn a place in the next moment",
            "fast sketching is more valuable than fully authoring every micro-event up front",
        ],
        "tradeoffs": [
            "JEV sees encoded text state, not audio, so it cannot claim to hear the mix",
            "network latency or provider failure can change the route to the local fallback",
            "a captured trace is still a candidate and does not replace listening or release review",
        ],
        "guardrails": [
            "batch typed questions at a bounded decision rate rather than audio rate",
            "route low-confidence or failed provider answers to the deterministic local fallback",
            "keep form, source rights, rendering, and publication decisions outside JEV",
            "write the state, response, usage, failures, and final BeatScript beside the render",
        ],
    },
}
ACTION_OPTIONS = {
    "anchor": "add a grounded downbeat or bass anchor",
    "pulse": "add a percussive rhythmic pulse",
    "noise": "add a short colored-noise or shaker texture",
    "call": "add a short call-like animal-sound gesture",
    "lift": "add a bright melodic or harmonic lift",
    "space": "remove density and leave a deliberate pocket",
    "rest": "hold the current idea with no new event",
}


def decision_mode_info(mode: str) -> dict[str, Any]:
    """Return a copy of the documented decision-mode contract."""

    if mode not in DECISION_MODES:
        raise ValueError(f"decision_mode must be one of {', '.join(DECISION_MODES)}")
    profile = DECISION_MODE_PROFILES[mode]
    return {
        "mode": mode,
        "label": profile["label"],
        "controller": profile["controller"],
        "summary": profile["summary"],
        "best_when": list(profile["best_when"]),
        "tradeoffs": list(profile["tradeoffs"]),
        "guardrails": list(profile["guardrails"]),
        "reason_codes": list(MID_ROLL_REASON_CODES) if mode == "mid-roll" else [],
    }


ENERGY_LEVELS = [
    "retreat: make the next moment quieter and sparser",
    "hold: keep roughly the current intensity",
    "lift: increase motion or brightness without a full drop",
    "surge: make the next moment the most active option",
]
QUESTIONS = {
    "next_move": {
        "type": "choice",
        "instructions": (
            "Given the current EPRS musical state, which single authored event "
            "should happen next? Choose the option that creates the most musical "
            "contrast while respecting the current phase and recent events."
        ),
        "criteria": ACTION_OPTIONS,
    },
    "energy_move": {
        "type": "score",
        "instructions": (
            "How should the next event change musical energy? Judge the transition, "
            "not whether the existing sound is good."
        ),
        "criteria": ENERGY_LEVELS,
    },
    "include_call": {
        "type": "noul",
        "instructions": (
            "Should the next event include a short call-like gesture from the "
            "documented animal recording, used as musical source material rather "
            "than as speech or a translation?"
        ),
        "criteria": {
            "true": "A call gesture would make the transition more distinct.",
            "false": "Leave the animal source out of this moment.",
        },
    },
}


class JevError(RuntimeError):
    """A user-actionable JEV integration failure."""


@dataclass(frozen=True)
class JevClient:
    """Small raw-HTTP client so the base EPRS install stays dependency-free."""

    api_key: str
    model: str = DEFAULT_MODEL
    endpoint: str = API_ENDPOINT
    timeout: float = 30.0

    def system_one(self, state: dict[str, Any], questions: dict[str, Any]) -> dict[str, Any]:
        if not self.api_key.strip():
            raise JevError("JEV API key is empty")
        payload = {"state": state, "model": self.model, "questions": questions}
        request = urllib.request.Request(
            self.endpoint,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "User-Agent": "eprs-jev/0.1",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:500]
            raise JevError(f"JEV HTTP {exc.code}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise JevError(f"JEV request failed: {exc}") from exc
        try:
            result = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise JevError("JEV returned invalid JSON") from exc
        if not isinstance(result, dict) or not isinstance(result.get("answers"), dict):
            raise JevError("JEV response is missing an answers object")
        return result


def load_api_key(path: str | Path | None = None) -> tuple[str, str]:
    """Load a key without ever writing it into an EPRS artifact.

    Environment wins for CI and shells. The optional file path is intentionally
    explicit; EPRS never scans a home directory for credentials.
    """

    value = os.environ.get("TYPESAFE_API_KEY", "").strip()
    if value:
        return value, "TYPESAFE_API_KEY environment variable"
    if path is None:
        raise JevError("Set TYPESAFE_API_KEY or pass --key-file")
    key_path = Path(path).expanduser().resolve()
    if not key_path.is_file():
        raise FileNotFoundError(key_path)
    value = key_path.read_text(encoding="utf-8").strip()
    if not value:
        raise JevError(f"JEV key file is empty: {key_path}")
    return value, str(key_path)


def phase_for(progress: float) -> str:
    """Map the EPRS arc to four musical phases."""

    progress = max(0.0, min(1.0, progress))
    if progress < 0.22:
        return "eat"
    if progress < 0.58:
        return "play"
    if progress < 0.82:
        return "relax"
    return "sleep"


def musical_state(
    *,
    tick: int,
    elapsed_seconds: float,
    duration_seconds: float,
    tempo: float,
    decision_hz: float,
    energy: float,
    recent_actions: list[str],
    animal_label: str,
    decision_mode: str = "mid-roll",
) -> dict[str, Any]:
    mode_info = decision_mode_info(decision_mode)
    progress = elapsed_seconds / max(duration_seconds, 0.001)
    bar = int(elapsed_seconds / (60.0 / tempo * 4.0)) + 1
    beat = int(elapsed_seconds / (60.0 / tempo)) % 4 + 1
    return {
        "clock": {
            "tick": tick,
            "elapsed_seconds": round(elapsed_seconds, 3),
            "duration_seconds": round(duration_seconds, 3),
            "decision_hz": decision_hz,
            "tempo_bpm": tempo,
            "bar": bar,
            "beat": beat,
        },
        "eprs_phase": phase_for(progress),
        "decision": {
            "mode": decision_mode,
            "controller": mode_info["controller"],
            "reason_codes": mode_info["reason_codes"],
            "boundary": "JEV receives encoded state; it does not receive or listen to audio.",
        },
        "musical_state": {
            "energy": round(max(0.0, min(1.0, energy)), 3),
            "recent_actions": recent_actions[-6:],
            "density_hint": "leave space around short events; avoid a flat loop",
        },
        "source": {
            "animal_gesture": animal_label,
            "source_boundary": (
                "The recording is a musical source gesture. It is not animal speech, "
                "a translation, or evidence of intent."
            ),
        },
    }


def _answer(response: dict[str, Any], key: str) -> dict[str, Any]:
    value = response.get("answers", {}).get(key, {})
    return value if isinstance(value, dict) else {}


def _fallback_action(phase: str, tick: int, rng: random.Random) -> str:
    choices = {
        "eat": ("anchor", "pulse", "space"),
        "play": ("pulse", "noise", "lift", "call"),
        "relax": ("space", "noise", "call", "rest"),
        "sleep": ("space", "rest", "anchor"),
    }
    return choices[phase][tick % len(choices[phase])] if tick % 2 else rng.choice(choices[phase])


def resolve_decision(
    response: dict[str, Any],
    *,
    state: dict[str, Any],
    tick: int,
    rng: random.Random,
    confidence_floor: float = DEFAULT_CONFIDENCE_FLOOR,
) -> dict[str, Any]:
    """Convert typed JEV answers into a bounded local event decision."""

    phase = str(state["eprs_phase"])
    action_answer = _answer(response, "next_move")
    action = action_answer.get("choice")
    confidence = action_answer.get("confidence")
    if action not in ACTION_OPTIONS or not isinstance(confidence, (int, float)) or confidence < confidence_floor:
        action = _fallback_action(phase, tick, rng)
        action_source = "local-fallback"
    else:
        action_source = "jev-choice"

    energy_answer = _answer(response, "energy_move")
    score = energy_answer.get("score")
    if not isinstance(score, (int, float)):
        score = 1.0 if phase in {"relax", "sleep"} else 2.0
        energy_source = "local-fallback"
    else:
        energy_source = "jev-score"
    include_call = _answer(response, "include_call").get("noul")
    if not isinstance(include_call, (int, float)):
        include_call = 0.0
    include_call = max(0.0, min(1.0, float(include_call)))
    return {
        "tick": tick,
        "elapsed_seconds": state["clock"]["elapsed_seconds"],
        "phase": phase,
        "action": action,
        "action_source": action_source,
        "action_confidence": confidence,
        "energy_score": float(score),
        "energy_source": energy_source,
        "include_call_probability": include_call,
        "call": action == "call" or include_call >= 0.68,
        "model": response.get("model"),
        "usage": response.get("usage", {}),
    }


def conduct(
    *,
    duration_seconds: float,
    tempo: float,
    decision_hz: float,
    seed: int,
    animal_label: str,
    client: JevClient | None = None,
    decision_mode: str = "mid-roll",
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Run the sequential decision clock and return decisions plus evidence.

    Each tick sees the state and decisions immediately before it. The offline
    renderer later captures that trace into a deterministic BeatScript; this is
    intentionally different from authoring the complete micro-arrangement in
    advance, even though the final WAV is rendered after the trace is captured.
    """

    mode_info = decision_mode_info(decision_mode)
    if duration_seconds <= 0:
        raise ValueError("duration_seconds must be positive")
    if not MIN_DECISION_HZ <= decision_hz <= MAX_DECISION_HZ:
        raise ValueError(f"decision_hz must be between {MIN_DECISION_HZ} and {MAX_DECISION_HZ}")
    if tempo <= 0:
        raise ValueError("tempo must be positive")
    tick_count = max(1, int(duration_seconds * decision_hz))
    rng = random.Random(seed)
    decisions: list[dict[str, Any]] = []
    recent: list[str] = []
    energy = 0.42
    failures: list[str] = []
    provider_enabled = client is not None
    provider_failed = False
    for tick in range(tick_count):
        elapsed = tick / decision_hz
        state = musical_state(
            tick=tick,
            elapsed_seconds=elapsed,
            duration_seconds=duration_seconds,
            tempo=tempo,
            decision_hz=decision_hz,
            energy=energy,
            recent_actions=recent,
            animal_label=animal_label,
            decision_mode=decision_mode,
        )
        response: dict[str, Any] = {"model": "local-fallback", "answers": {}}
        if client is not None and not provider_failed:
            try:
                response = client.system_one(state, QUESTIONS)
            except JevError as exc:
                provider_failed = True
                failures.append(str(exc))
        decision = resolve_decision(response, state=state, tick=tick, rng=rng)
        decision["state"] = state
        decision["response"] = response
        decisions.append(decision)
        recent.append(str(decision["action"]))
        energy += (float(decision["energy_score"]) - 1.4) * 0.075
        energy = max(0.12, min(0.92, energy))
    evidence = {
        "provider": "TypeSafe Jev" if provider_enabled else "local-fallback",
        "model": client.model if client is not None else "local-fallback",
        "endpoint": client.endpoint if client is not None else None,
        "decision_hz": decision_hz,
        "decision_mode": decision_mode,
        "decision_controller": mode_info["controller"],
        "decision_reason_codes": mode_info["reason_codes"],
        "choice_confidence_floor": DEFAULT_CONFIDENCE_FLOOR,
        "requests_attempted": sum(1 for item in decisions if item["response"].get("model") != "local-fallback"),
        "fallback_used": any(item["action_source"] == "local-fallback" for item in decisions),
        "provider_failed_after_first_error": provider_failed,
        "failures": failures,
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
    animal_sample: str | None,
) -> Beat:
    """Turn the JEV decision trace into an inspectable BeatScript arrangement."""

    if bars < 1:
        raise ValueError("bars must be positive")
    steps_per_bar = 16
    total_steps = bars * steps_per_bar
    beat = Beat(
        title=title,
        tempo=tempo,
        meter=(4, 4),
        resolution=16,
        bars=bars,
        swing=0.52,
        seed=seed,
        source=source,
    )
    kick = _empty_steps(total_steps)
    snare = _empty_steps(total_steps)
    hat = _empty_steps(total_steps)
    bass = _empty_steps(total_steps)
    noise = _empty_steps(total_steps)
    lift = _empty_steps(total_steps)
    calls = _empty_steps(total_steps)
    base_notes = ("A2", "C3", "E3", "G2")
    seconds_per_step = beat.seconds_per_step

    for bar in range(bars):
        start = bar * steps_per_bar
        _put(kick, start, "X")
        _put(kick, start + 8, "x")
        if bar % 2 == 1:
            _put(snare, start + 4, "x")
        _put(snare, start + 12, "x")
        for step in range(2, steps_per_bar, 2):
            _put(hat, start + step, "x" if step % 4 else "g")
        for offset, note in zip((0, 6, 8, 14), base_notes):
            _put(bass, start + offset, note)

    for index, decision in enumerate(decisions):
        step = round(float(decision["elapsed_seconds"]) / seconds_per_step)
        action = decision["action"]
        if action == "anchor":
            _put(kick, step, "X")
            _put(bass, step, base_notes[index % len(base_notes)])
        elif action == "pulse":
            _put(kick, step, "x")
            if step + 2 < total_steps:
                _put(snare, step + 2, "g")
        elif action == "noise":
            _put(noise, step, "X")
            if step + 2 < total_steps:
                _put(noise, step + 2, "g")
        elif action == "lift":
            _put(lift, step, ("E4", "G4", "A4", "C5")[index % 4])
            if step + 2 < total_steps:
                _put(lift, step + 2, ("G4", "A4", "C5", "E5")[index % 4])
        elif action == "space":
            if 0 <= step < total_steps:
                hat[step] = "."
                snare[step] = "."
        if animal_sample and decision.get("call"):
            _put(calls, step, "X")

    beat.tracks = [
        Track("kick", "kick", kick, {"gain": "0.68", "humanize_ms": "4"}),
        Track("snare", "snare", snare, {"gain": "0.42", "humanize_ms": "7"}),
        Track("air", "hat", hat, {"gain": "0.21", "humanize_ms": "4"}),
        Track("bass", "notes", bass, {"voice": "bass", "length": "1.4", "gain": "0.38"}),
        Track("jev-noise", "shaker", noise, {"gain": "0.28", "humanize_ms": "11"}),
        Track("jev-lift", "notes", lift, {"voice": "pluck", "length": "0.7", "gain": "0.22", "pan": "0.18"}),
    ]
    if animal_sample:
        beat.tracks.append(Track(
            "jev-animal-gesture",
            "animal-call",
            calls,
            {"sample": animal_sample, "gain": "0.47", "pan": "-0.16", "sample_level": "rms", "sample_target_rms": "0.12"},
        ))
    return beat


def render_jev_song(
    song: str | Path,
    *,
    key_file: str | Path | None = None,
    animal_sample: str | Path | None = None,
    title: str = "Jev Chooses the Wild Pulse",
    tempo: float = 108.0,
    bars: int = 24,
    decision_hz: float = DEFAULT_DECISION_HZ,
    seed: int = 24045,
    offline: bool = False,
    model: str = DEFAULT_MODEL,
    decision_mode: str = "mid-roll",
) -> dict[str, Any]:
    """Capture a JEV-directed candidate and render a local WAV plus evidence."""

    song_path = Path(song).expanduser().resolve()
    manifest_path = song_path / "song.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"EPRS song manifest not found: {manifest_path}")
    if bars < 1:
        raise ValueError("bars must be positive")
    duration = bars * 4 * 60.0 / tempo
    sample_reference: str | None = None
    if animal_sample is not None:
        raw_sample_path = Path(animal_sample).expanduser()
        if raw_sample_path.is_absolute():
            sample_path = raw_sample_path.resolve()
        else:
            # Relative sample paths are song-relative so the CLI remains
            # reproducible when invoked from the repository root.
            song_relative = (song_path / raw_sample_path).resolve()
            cwd_relative = raw_sample_path.resolve()
            sample_path = song_relative if song_relative.is_file() else cwd_relative
        if not sample_path.is_file():
            raise FileNotFoundError(sample_path)
        if not sample_path.is_relative_to(song_path):
            raise ValueError("animal sample must live inside the song workspace")
        sample_reference = os.path.relpath(sample_path, song_path / "code")
    client: JevClient | None = None
    key_source = "offline local fallback"
    if not offline:
        api_key, key_source = load_api_key(key_file)
        client = JevClient(api_key=api_key, model=model)
    decisions, provider_evidence = conduct(
        duration_seconds=duration,
        tempo=tempo,
        decision_hz=decision_hz,
        seed=seed,
        animal_label=(
            "documented animal recording used as a short musical gesture"
            if animal_sample else "no animal recording supplied"
        ),
        client=client,
        decision_mode=decision_mode,
    )
    code_dir = song_path / "code"
    notes_dir = song_path / "notes" / "jev"
    beats_dir = song_path / "beats"
    code_dir.mkdir(parents=True, exist_ok=True)
    notes_dir.mkdir(parents=True, exist_ok=True)
    beats_dir.mkdir(parents=True, exist_ok=True)
    source_path = code_dir / "jev-conductor.beat"
    output_path = beats_dir / "jev-conductor-live.wav"
    trace_path = notes_dir / "decision-trace.json"
    run_path = notes_dir / "run.json"
    for path in (source_path, output_path, trace_path, run_path):
        if path.exists():
            raise FileExistsError(f"Refusing to overwrite existing JEV artifact: {path}")
    beat = build_beat(
        title=title,
        tempo=tempo,
        bars=bars,
        seed=seed,
        decisions=decisions,
        source=source_path,
        animal_sample=sample_reference,
    )
    source_path.write_text(dumps(beat), encoding="utf-8")
    render(beat, output_path)
    trace_path.write_text(json.dumps({"schema": "eprs.jev-decision-trace/v1", "decisions": decisions}, indent=2) + "\n", encoding="utf-8")
    run = {
        "schema": "eprs.jev-run/v1",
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
        "animal_sample": str(Path(sample_reference)) if sample_reference else None,
        "provider": provider_evidence,
        "source": str(source_path.relative_to(song_path)),
        "audio": str(output_path.relative_to(song_path)),
        "decision_trace": str(trace_path.relative_to(song_path)),
        "boundary": "Jev selected typed musical actions; EPRS rendered and bounded them locally.",
    }
    run_path.write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")
    return {"run": run, "source": str(source_path), "audio": str(output_path), "trace": str(trace_path), "run_record": str(run_path)}
