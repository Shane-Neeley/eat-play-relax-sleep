"""Propose contrasting offline sketches. Never render, play, or grant permission."""

from __future__ import annotations

from collections import Counter
import random
import re
import secrets

from .patterns import catalog as rhythm_catalog
from .system import doctor, slugify
from .vgpu import MOTIF_IDS, WORLD_IDS


FORMATS = ("song", "short", "long", "album")
WINDOW = 12
MUSIC_FIELDS = {
    "melody": ("composition",),
    "phrasing": ("composition", "groove"),
    "harmony": ("composition",),
    "bass": ("groove", "sound_world"),
    "ensemble": ("sound_world", "groove"),
}


def _mentions(items: list[dict], concepts: list[dict], axis: str) -> dict[str, int]:
    """Count each declared family at most once per run, including hybrid descriptions."""
    texts = [f"-{slugify(c.get(axis, ''))}-" for c in concepts]
    counts = {}
    for item in items:
        names = [item["id"], item.get("engine"), *item.get("aliases", [])]
        markers = [f"-{slugify(name)}-" for name in names if name]
        counts[item["id"]] = sum(any(marker in text for marker in markers) for text in texts)
    return counts


def _rank(items: list[dict], counts: dict[str, int], rng: random.Random) -> list[dict]:
    # Independent exponential draws give weighted sampling without replacement.
    # A family with three recent mentions gets a quarter of an unmentioned one's weight.
    return sorted(items, key=lambda item: (
        not item.get("selected_for_mode", True),
        rng.expovariate(1 / (1 + counts[item["id"]])),
    ))


def explore(policy: dict, lanes: list[dict], prior: list[dict], *,
            target: str, seed: int | None) -> tuple[list[dict], dict]:
    if target not in FORMATS:
        raise ValueError(f"Unknown production format: {target}")
    seed = secrets.randbits(31) if seed is None else seed
    rng = random.Random(seed)
    recent = [row["concept"] for row in prior if row.get("stage") == "complete"][-WINDOW:]
    tools = {tool["id"] for tool in doctor(include_versions=False)["tools"] if tool["available"]}
    pictures = policy.get("pictures", [])
    rhythms = [{"id": rhythm["name"], **rhythm} for rhythm in rhythm_catalog()]
    counts = {
        "engine": _mentions(lanes, recent, "engine"),
        "visual": _mentions(pictures, recent, "visual"),
        "groove": _mentions(rhythms, recent, "groove"),
    }
    tempos = Counter(int(bpm) for concept in recent
                     for bpm in set(re.findall(r"\b(\d{2,3})\s*bpm\b", concept.get("groove", ""), re.I)))
    skipped = {}

    def eligible(item: dict) -> bool:
        missing = sorted(set(item.get("requires_tools", [])) - tools)
        if item.get("manual_only"):
            skipped[item["id"]] = "Manual performance"
        elif missing:
            skipped[item["id"]] = "Missing " + ", ".join(missing)
        else:
            return True
        return False

    candidates = _rank([dict(lane) for lane in lanes if eligible(lane)], counts["engine"], rng)[:3]
    visuals = _rank([p for p in pictures if eligible(p)], counts["visual"], rng)
    grooves = _rank(rhythms, counts["groove"], rng)
    forms = list(policy.get("forms", {}).get(target, []))
    rng.shuffle(forms)
    # Independent streams preserve the original engine, groove and picture draw.
    # Prefer what survived the session over ideas mentioned in planning prose.
    music = {}
    for axis, fields in MUSIC_FIELDS.items():
        options = policy.get("music", {}).get(axis, [])
        if not options:
            continue
        descriptions = []
        for concept in recent:
            choices = concept.get("music_choices")
            chosen = choices.get(axis) if isinstance(choices, dict) else None
            prose = " ".join(concept.get(field, "") for field in fields)
            descriptions.append({axis: chosen if isinstance(chosen, str) else prose})
        counts[axis] = _mentions(options, descriptions, axis)
        music[axis] = _rank(options, counts[axis], random.Random(f"music:{axis}:{seed}"))

    for i, candidate in enumerate(candidates):
        groove = grooves[i]
        # Keep the pocket's tempo neighborhood and favor less recently named tempi.
        bpm = range(groove["tempo"] - 8, groove["tempo"] + 9)
        tempo = rng.choices(bpm, weights=[1 / (1 + tempos[n]) for n in bpm])[0]
        idea = {"groove": {"pattern": groove["name"], "tempo": tempo, "feel": groove["description"]}}
        if music:
            idea["music"] = {
                axis: {"id": options[i]["id"], "idea": options[i]["idea"]}
                for axis, options in music.items() if i < len(options)
            }
        if i < len(forms):
            idea["form"] = forms[i]
        if i < len(visuals):
            picture = dict(visuals[i], orientation="portrait" if target == "short" else "landscape")
            if picture["id"] == "shader":
                picture.update(renderer="vgpu", world=rng.choice(list(WORLD_IDS)),
                               motif=rng.choice(list(MOTIF_IDS)), seed=rng.getrandbits(31))
            idea["visual"] = picture
        candidate["sketch"] = idea
    return candidates, {
        "seed": seed, "format": target, "completed_runs": len(recent),
        "recent_mentions": counts, "recent_bpm": dict(tempos), "skipped": skipped,
        "boundary": "Suggestions only. Mentions reflect concept text. Check actual tools, rights, "
                    "consent and source files before rendering. Keep explicit direction and render to files only.",
    }
