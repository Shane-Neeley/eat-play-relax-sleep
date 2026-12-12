"""Choose a reference and performance for one consented singer, without rendering."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import json
from pathlib import Path
import random
import re
from statistics import median

from .autotune import PRESETS, sha256
from .singing_score import melody_events
from .vocal_prompt import OCTAVE_WARNING, validate_reference_prompt_score
from .vocal_tone import TONES

ROLES = ("lead", "reply", "double", "character", "duet")
REGISTERS = ("low", "mid", "high")
TREATMENTS = ("dry", *PRESETS)


@dataclass(frozen=True)
class Reference:
    folder: Path
    preferred: tuple[str, ...]
    registers: tuple[str, ...]
    tone: str
    warnings: tuple[str, ...]


def load_reference(roster: Path, ref: str) -> Reference:
    """Resolve one explicitly enrolled prompt. Never scan a user's audio folders."""
    try:
        if roster.is_symlink():
            raise ValueError
        data = json.loads(roster.read_text(encoding="utf-8"))
        if (
            data["schema"] != "eprs.voice-cast/v1"
            or data["single_performer_consent"] is not True
            or not re.fullmatch(r"[a-z][a-z0-9-]{0,39}", ref)
        ):
            raise ValueError
        row = data["references"][ref]
        if row["enabled"] is not True or Path(row["folder"]).is_absolute():
            raise ValueError
        base = roster.parent.resolve()
        folder = (base / row["folder"]).resolve()
        if not folder.is_relative_to(base):
            raise ValueError
        wav, score, receipt = (
            folder / name
            for name in ("prompt.wav", "prompt.json", "prompt-manifest.json")
        )
        if any(
            item.is_symlink() or not item.is_file() for item in (wav, score, receipt)
        ):
            raise ValueError
        meta = json.loads(receipt.read_text())
        if (
            meta["schema"] != "eprs.soulx-prompt/v1"
            or meta["consent"] is not True
            or sha256(wav) != meta["prompt_wav_sha256"]
            or sha256(score) != meta["prompt_json_sha256"]
        ):
            raise ValueError
        warnings = validate_reference_prompt_score(json.loads(score.read_text()))
        roles = row.get("preferred", [])
        registers = row["registers"]
        tone = row["tone"]
        if (
            not isinstance(roles, list)
            or not set(roles).issubset(ROLES)
            or not isinstance(registers, list)
            or not registers
            or not set(registers).issubset(REGISTERS)
            or tone not in TONES
        ):
            raise ValueError
        return Reference(folder, tuple(roles), tuple(registers), tone, tuple(warnings))
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        AttributeError,
        RuntimeError,
    ):
        # Validation errors can include words or source paths. Never echo those.
        raise ValueError(
            "Check voice ID, local enrollment, consent, files, hashes and prompt alignment"
        ) from None


def cast(
    root: Path,
    history: list[dict],
    seed: int,
    *,
    role: str = "lead",
    reference: str | None = None,
    register: str | None = None,
    treatment: str | None = None,
    tone: str | None = None,
    score: Path | None = None,
) -> dict:
    """Keep pinned axes fixed. Choose up to three distinct, reproducible auditions."""
    roster = root / ".eprs-local/voice-cast.json"
    try:
        if roster.is_symlink():
            raise ValueError
        data = json.loads(roster.read_text())
        bands = data["registers"]
        if set(bands) != set(REGISTERS) or any(
            not isinstance(pair, list)
            or len(pair) != 2
            or not all(type(n) is int for n in pair)
            or not 1 <= pair[0] <= pair[1] <= 127
            for pair in bands.values()
        ):
            raise ValueError
        ids = sorted(data["references"].keys())
    except (KeyError, ValueError, TypeError, AttributeError, OSError):
        raise ValueError(
            "Set up .eprs-local/voice-cast.json according to docs/VOICE_REFERENCE.md"
        ) from None

    for value, valid in (
        (role, ROLES),
        (register, REGISTERS),
        (treatment, TREATMENTS),
        (tone, TONES),
    ):
        if value is not None and value not in valid:
            raise ValueError("Unknown voice role, register, treatment or tone")
    pitch = None
    if score is not None:
        try:
            notes = melody_events(json.loads(score.read_text()))
        except (OSError, TypeError, KeyError, ValueError, AttributeError):
            raise ValueError("Check the authored voice score") from None
        pitch = median(n["midi"] for n in notes)
    recent = [
        (run.get("concept", {}).get("vocals") or {}).get("cast", {})
        for run in history
        if run.get("stage") == "complete"
    ][-12:]
    counts = Counter(
        (key, row[key])
        for row in recent
        if isinstance(row, dict)
        for key in ("reference", "treatment", "register")
        if isinstance(row.get(key), str)
    )
    rng = random.Random(f"eprs.voice-cast/v1:{seed}:{role}")
    candidates = []
    unavailable = 0
    for name in [reference] if reference is not None else ids:
        try:
            prompt = load_reference(roster, name)
        except ValueError:
            if reference is not None:
                raise
            unavailable += 1
            continue
        if reference is None and OCTAVE_WARNING in prompt.warnings:
            unavailable += 1
            continue
        for reg in REGISTERS:
            if reg not in prompt.registers or (register and register != reg):
                continue
            lo, hi = bands[reg]
            if pitch is not None and not lo <= pitch <= hi:
                continue
            for fx in TREATMENTS:
                if treatment and treatment != fx:
                    continue
                # Favor declared fit but leave room for a clean character or a hard-tuned lead.
                weight = 4 if role in prompt.preferred else 1
                if (role in ("lead", "duet") and fx in ("dry", "transparent")) or (
                    role == "character" and fx in ("hard-step", "gloopy")
                ):
                    weight *= 3
                axes = {"reference": name, "register": reg, "treatment": fx}
                for key, value in axes.items():
                    weight /= 1 + counts[key, value]
                choice = {
                    **axes,
                    "role": role,
                    "tone": tone or prompt.tone,
                    "median_midi_target": bands[reg],
                    "warnings": list(prompt.warnings),
                }
                candidates.append((rng.expovariate(weight), choice))
    if not candidates:
        raise ValueError(
            "No enrolled voice fits the requested register and score. Check the roster or revise the part."
        )
    # Present different references before repeats, then audition other treatments.
    ordered = [c for _, c in sorted(candidates, key=lambda pair: pair[0])]
    distinct = []
    for row in ordered:
        if all(row["reference"] != prev["reference"] for prev in distinct):
            distinct.append(row)
    options = (distinct + [row for row in ordered if row not in distinct])[:3]
    return {
        "schema": "eprs.voice-options/v1",
        "seed": seed,
        "options": options,
        "score_median_midi": pitch,
        "unavailable": unavailable,
        "boundary": "One singer. No audio rendered, permission granted or score transposed. "
        "Audition in context and store the selected option in concept.vocals.cast.",
    }
