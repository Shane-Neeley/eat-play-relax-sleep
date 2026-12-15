"""A small shared front door for daily and on-demand agent production.

This coordinates creative work; it does not impersonate a music model, listener,
or publisher. Native sessions and the existing EPRS artifact contracts survive.
"""

from __future__ import annotations

from array import array
from contextlib import contextmanager

from .soul import producer_context
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import uuid

from .system import sha256
from .animal_presence import declaration as animal_declaration, verify as verify_animal_presence
from .exploration import FORMATS, explore
from .voice_cast import REGISTERS, ROLES, TONES, TREATMENTS, cast
from .jev import DECISION_MODES, decision_mode_info


AXES = ("engine", "composition", "groove", "sound_world", "form", "visual")
MUSICAL_AXES = ("composition", "groove", "sound_world", "form")
TERMINAL = {"complete", "hold"}
STAGES = ("sketch", "arrange", "mix", "picture", "package", "complete")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read(path: Path) -> dict:
    value = json.loads(path.read_text())
    if not isinstance(value, dict):
        raise ValueError(f"Expected an object: {path.name}")
    return value


def _write(path: Path, record: dict) -> None:
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    temporary.write_text(json.dumps(record, indent=2) + "\n")
    temporary.replace(path)


def _package_concept(song: Path, concept: dict) -> dict:
    """Use the final song concept when planning started before source intake.

    Daily runs intentionally start animal songs with an empty source list, then
    bind the selected recording during production.  Packaging must consume that
    final, song-local declaration rather than treating the planning snapshot as
    an empty-source release.
    """
    final_path = song / "code" / "concept-final.json"
    if not final_path.is_file():
        return concept
    try:
        final = _read(final_path)
    except (OSError, ValueError):
        return concept
    animal_audio = final.get("animal_audio")
    merged = dict(concept)
    if isinstance(animal_audio, dict) and animal_audio.get("required") is True:
        merged["animal_audio"] = animal_audio
    choices = final.get("music_choices")
    if isinstance(choices, dict) and all(isinstance(v, str) for v in choices.values()):
        merged["music_choices"] = choices
    return merged


def _inside(root: Path, value: str) -> Path:
    path = (root / value).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("Path escapes the production root")
    return path


def catalog(root: str | Path) -> dict:
    """Discover actual favorites, including nested album handoffs, read-only."""
    root = Path(root).resolve()
    songs = {p.parent.name: p.parent for p in (root / "songs").glob("*/song.json")}
    favorites = []
    warnings = []
    for album in sorted((root / "albums").glob("*/album.json")):
        album_root = album.parent
        try:
            index = _read(album)
        except (ValueError, OSError) as exc:
            warnings.append(str(exc))
            continue
        indexed = {t.get("slug") for t in index.get("tracks", []) if isinstance(t, dict)}
        for folder in sorted(p for p in album_root.iterdir() if p.is_dir()):
            if not folder.resolve().is_relative_to(root):
                warnings.append(f"Skipped external favorite: {folder.name}")
                continue
            metadata = next(iter(sorted(folder.glob("metadata.json"))), None)
            metadata = metadata or next(iter(sorted(folder.glob("*/metadata.json"))), None)
            try:
                detail = _read(metadata) if metadata else {}
            except (ValueError, OSError) as exc:
                warnings.append(str(exc))
                detail = {}
            favorites.append({
                "slug": folder.name, "title": detail.get("title", folder.name),
                "album": index.get("title", album_root.name),
                "path": str(folder.relative_to(root)),
                "song": str(songs[folder.name].relative_to(root)) if folder.name in songs else None,
                "indexed": folder.name in indexed,
                "metadata": str(metadata.relative_to(root)) if metadata else None,
            })
    return {"schema": "eprs.producer-catalog/v1", "song_count": len(songs),
            "favorites": favorites, "warnings": warnings,
            "boundary": "Folder inclusion expresses preference, never rights or publication approval."}


def history(root: str | Path) -> list[dict]:
    directory = Path(root).resolve() / ".eprs-local" / "producer" / "runs"
    return sorted((_read(p) for p in directory.glob("*.json")), key=lambda r: r["created_at"])


def compare(candidate: dict, previous: list[dict]) -> dict:
    """Compare real production axes; titles, palettes and taxa cannot buy novelty."""
    for axis in AXES:
        if not isinstance(candidate.get(axis), str) or not candidate[axis].strip():
            raise ValueError(f"Concept requires {axis}")
    recent = [r["concept"] for r in previous if r.get("stage") == "complete"][-7:]
    normalized = {k: candidate[k].strip().casefold() for k in AXES}
    distances = [sum(normalized[k] != r[k].strip().casefold() for k in AXES) for r in recent]
    changed = [k for k in AXES if not recent or normalized[k] != recent[-1][k].strip().casefold()]
    musical_changes = [k for k in changed if k in MUSICAL_AXES]
    triple = ("engine", "composition", "groove")
    collisions = sum(all(normalized[k] == r[k].strip().casefold() for k in triple) for r in recent)
    return {"history_size": len(recent), "changed_axes": changed,
            "nearest_distance": min(distances) if distances else None,
            "method_collisions": collisions, "changed_musical_axes": musical_changes,
            "decision": "rework" if recent and (len(musical_changes) < 3 or collisions) else "explore",
            "boundary": "Declared differences need audible evidence; this is not a taste score."}


def decision_route(concept: dict) -> dict:
    """Resolve the authored timing contract for musical decisions.

    The producer still owns the arrangement and review gates. A mid-roll
    concept only selects JEV for bounded local choices; it does not authorize
    JEV to choose form, rights, publication, or an unreviewed final master.
    """

    mode = concept.get("decision_mode", "preplanned")
    if not isinstance(mode, str) or mode not in DECISION_MODES:
        raise ValueError(
            f"decision_mode must be one of {', '.join(DECISION_MODES)}"
        )
    profile = decision_mode_info(mode)
    route = {
        "mode": mode,
        "controller": profile["controller"],
        "summary": profile["summary"],
        "best_when": profile["best_when"],
        "tradeoffs": profile["tradeoffs"],
        "guardrails": profile["guardrails"],
        "reason_codes": profile["reason_codes"],
    }
    if mode == "mid-roll":
        route["command"] = "./scripts/eprs jev render <song> --decision-mode mid-roll --offline"
    return route


def _lane_for_mode(lane: dict, mode: str) -> dict:
    result = dict(lane)
    lane_mode = result.get("decision_mode", "preplanned")
    if lane_mode not in DECISION_MODES:
        raise ValueError(f"producer lane {result.get('id', '<unknown>')} has an invalid decision_mode")
    result["decision_mode"] = lane_mode
    result["decision_modes"] = [lane_mode]
    if mode != "auto":
        result["selected_for_mode"] = lane_mode == mode
    return result


def _summary(run: dict) -> dict:
    return {key: run[key] for key in ("key", "song", "owner", "stage", "created_at") if key in run}


def brief(root: str | Path, key: str, decision_mode: str = "auto", *,
          target: str = "song", seed: int | None = None, voice: dict | None = None) -> dict:
    root = Path(root).resolve()
    if decision_mode != "auto" and decision_mode not in DECISION_MODES:
        raise ValueError(
            f"decision_mode must be auto or one of {', '.join(DECISION_MODES)}"
        )
    policy = _read(root / "config" / "producer.json")
    prior = history(root)
    lanes = [_lane_for_mode(lane, decision_mode) for lane in policy["lanes"]]
    candidates, exploration = explore(policy, lanes, prior, target=target, seed=seed)
    if voice is not None:
        exploration["voice"] = cast(root, prior, exploration["seed"], **voice)
    # Never send run tokens, repeated SOUL snapshots or entire evidence trees in a brief.
    recent = [{**_summary(run), "concept": {axis: run["concept"].get(axis) for axis in AXES}}
              for run in prior[-7:]]
    decision_routes = {
        mode: decision_route({"decision_mode": mode})
        for mode in DECISION_MODES
    }
    return {"schema": "eprs.producer-brief/v1", "key": key,
            "producer_context": producer_context(root=root),
            "catalog": catalog(root), "candidate_lanes": candidates,
            "exploration": exploration,
            "available_lanes": policy["lanes"],
            "decision_mode": decision_mode,
            "decision_routes": decision_routes,
            "capability_routes": {"inventory": "config/toolchain.json", "health": "eprs doctor",
                                  "alternatives": "docs/OPTIONAL_MUSIC_LANES.md",
                                  "research": "docs/RESEARCH_RECORDS.md",
                                  "animals": "docs/ANIMAL_SOUND_AI_2026.md",
                                  "vocals": "docs/VOCALS.md",
                                  "voice_cast": "produce brief --voice-role lead (docs/VOICE_REFERENCE.md)",
                                  "review": "docs/PRODUCER.md"},
            "recent_runs": recent, "quality": policy["quality"],
            "instruction": "Keep the requested direction. Record the seed. Use sketch.music as options. "
                           "Save only adopted IDs by axis in concept.music_choices. "
                           "Render two contrasting hooks and bass parts to files without speaker playback. "
                           "Try a band arrangement. Compare the phrasing and bass against recent audio. "
                           "Choose by musical effect and preserve both. Check recent manifests for missing evidence."}


@contextmanager
def _lock(root: Path):
    import fcntl

    directory = root / ".eprs-local" / "producer"
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "state.lock").open("a+") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield directory
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def start(root: str | Path, key: str, owner: str, song: str, concept: dict) -> dict:
    root = Path(root).resolve()
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,95}", key):
        raise ValueError("Use a short alphanumeric run key with hyphens/underscores")
    if not owner.strip():
        raise ValueError("Run owner is required")
    destination = _inside(root, song)
    if not (destination / "song.json").is_file():
        raise ValueError("Create the EPRS song workspace before claiming production")
    animal_declaration(concept.get("animal_audio"))
    headspace = producer_context(destination, root=root)
    with _lock(root) as directory:
        runs = directory / "runs"
        runs.mkdir(exist_ok=True)
        if (runs / f"{key}.json").exists():
            raise ValueError("Run key already exists; resume it instead of producing a duplicate")
        prior = history(root)
        active = [r for r in prior if r["stage"] not in TERMINAL]
        if active:
            raise ValueError(f'Production already owned by {active[0]["owner"]}: {active[0]["key"]}. Resume or explicitly hold it; leases never expire silently.')
        novelty = compare(concept, prior)
        route = decision_route(concept)
        record = {"schema": "eprs.producer-run/v1", "key": key, "owner": owner,
                  "token": uuid.uuid4().hex, "song": str(destination.relative_to(root)),
                  "created_at": _now(), "stage": "sketch", "concept": concept,
                  "producer_context": headspace,
                  "review_contract": "eprs.musical-review/v1",
                  "decision_route": route,
                  "diversity": novelty, "events": []}
        _write(runs / f"{key}.json", record)
        return record


def advance(root: str | Path, key: str, token: str, stage: str, note: str,
            artifacts: list[str]) -> dict:
    root = Path(root).resolve()
    if stage not in {*STAGES, "hold"} or len(note.strip()) < 20:
        raise ValueError("A known stage and specific decision note are required")
    with _lock(root) as directory:
        path = _inside(directory / "runs", f"{key}.json")
        record = _read(path)
        if record["token"] != token:
            raise ValueError("Run token does not match its owner")
        current = record["stage"]
        if current in TERMINAL:
            raise ValueError("Terminal run is immutable; start a new named revision")
        if stage != "hold" and STAGES.index(stage) != STAGES.index(current) + 1:
            raise ValueError("Advance exactly one stage; do not skip production evidence")
        song = _inside(root, record["song"])
        if stage == "package":
            validate_vocals(song, record["concept"].get("vocals", {"mode": "instrumental"}))
        evidence = []
        for item in artifacts:
            file = _inside(song, item)
            if not file.is_file() or not file.stat().st_size:
                raise ValueError(f"Missing or empty stage evidence: {item}")
            evidence.append({"path": str(file.relative_to(song)), "sha256": sha256(file)})
        if stage != "hold" and not evidence:
            raise ValueError("Stage transition requires actual artifact evidence")
        # Existing evidence cannot drift unnoticed between production stages.
        for event in record["events"]:
            for item in event["artifacts"]:
                file = _inside(song, item["path"])
                if not file.is_file() or sha256(file) != item["sha256"]:
                    if stage != "hold":
                        raise ValueError("Prior stage evidence changed; preserve a new revision")
        record["events"].append({"at": _now(), "from": current, "to": stage,
                                 "note": note, "artifacts": evidence})
        record["stage"] = stage
        _write(path, record)
        return record


def validate_vocals(song: Path, vocals: dict) -> None:
    """Refuse the common silent fallback from singing to untreated speech.

    The review remains an attributed assessment, not a machine proof of taste.
    Source/output/context checksums make forgotten or stale processing visible.
    """
    mode = vocals.get("mode")
    if mode == "instrumental":
        return
    if mode not in {"human-performance", "synthetic-singing", "processed-synthetic", "spoken-requested"}:
        raise ValueError("Untreated TTS is not a vocal delivery mode; sing/process it or use an instrumental")
    if mode == "spoken-requested":
        request = _inside(song, vocals.get("request_evidence", ""))
        if not request.is_file() or not request.read_text().strip():
            raise ValueError("Spoken delivery requires preserved explicit user request evidence")
    review_path = _inside(song, vocals.get("review", ""))
    if not review_path.is_file():
        raise ValueError("Vocal delivery requires an in-context review")
    review = _read(review_path)
    if review.get("decision") != "keep" or not all(review.get(k) for k in ("reviewer", "method", "delivery_note")):
        raise ValueError("Vocal review must name the reviewer, method, delivery assessment and keep decision")
    for key in ("vocal", "context"):
        item = review.get(key, {})
        path = _inside(song, item.get("path", ""))
        if not path.is_file() or item.get("sha256") != sha256(path):
            raise ValueError(f"Vocal review {key} evidence is missing or changed")
    if mode == "processed-synthetic":
        provenance = _read(_inside(song, vocals.get("processing", "")))
        if provenance.get("schema") != "eprs.autotune-render/v1":
            raise ValueError("Processed synthetic speech requires actual autotune render provenance")
        for key in ("source", "output"):
            item = provenance.get(key, {})
            path = _inside(song, item.get("path", ""))
            if not path.is_file() or item.get("sha256") != sha256(path):
                raise ValueError("Vocal processing source/output is missing or changed")
        if provenance["source"]["sha256"] == provenance["output"]["sha256"]:
            raise ValueError("Vocal processing cannot point at unchanged raw speech")
        if provenance["output"]["sha256"] != review["vocal"]["sha256"]:
            raise ValueError("Review must cover the processed vocal, not the raw TTS")


def validate_musical_review(song: Path, assessment: dict) -> list[str]:
    """Require inspectable creative decisions, never a numerical taste score.

    Method, genre and tools stay open. Checks bind alternatives and a revision
    to bytes; they cannot establish that an assessment is perceptually correct.
    """
    review = assessment.get("musical_review")
    if not isinstance(review, dict) or review.get("schema") != "eprs.musical-review/v1":
        raise ValueError("New production requires eprs.musical-review/v1")
    for field in ("intent", "identity", "development", "source_role", "delivery",
                  "weakest_moment", "revision_result", "assessment_basis"):
        if not isinstance(review.get(field), str) or not review[field].strip():
            raise ValueError(f"Musical review requires {field}")
    # Uncertainty is recorded and surfaced, but it is not a packaging veto.
    # Keep reading the legacy field so older reviews remain verifiable; new
    # reviews should use the clearer release_warnings name.
    warnings = review.get("release_warnings")
    if warnings is None:
        warnings = review.get("unresolved_release_blockers", [])
    if not isinstance(warnings, list) or any(
        not isinstance(item, str) or not item.strip() for item in warnings
    ):
        raise ValueError("Musical review release_warnings must be a list of non-empty strings")
    candidates = review.get("candidates")
    if not isinstance(candidates, list) or len(candidates) < 2:
        raise ValueError("Musical review requires at least two rendered candidates")
    revisions = review.get("revision")
    if not isinstance(revisions, dict) or not all(k in revisions for k in ("before", "after")):
        raise ValueError("Musical review requires before/after revision evidence")
    hashes = []
    for item in [*candidates, revisions["before"], revisions["after"]]:
        if not isinstance(item, dict) or not isinstance(item.get("note"), str) or not item["note"].strip():
            raise ValueError("Musical evidence requires a specific comparison note")
        file = _inside(song, item.get("path", ""))
        if not file.is_file() or item.get("sha256") != sha256(file):
            raise ValueError("Musical review evidence is missing or changed")
        if file.suffix.lower() not in {".wav", ".flac", ".aiff", ".aif", ".mp3", ".m4a", ".ogg"}:
            raise ValueError("Musical comparison evidence must be rendered audio")
        result = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-show_streams", "-of", "json", str(file)
        ], timeout=20))
        if not any(stream.get("codec_type") == "audio" for stream in result.get("streams", [])):
            raise ValueError("Musical comparison evidence has no audio stream")
        hashes.append(item["sha256"])
    if len(set(hashes[:len(candidates)])) < 2:
        raise ValueError("Musical candidates must contain distinct audio bytes")
    if hashes[-2] == hashes[-1]:
        raise ValueError("Musical revision must preserve changed audio bytes")
    if hashes[-1] != assessment.get("master", {}).get("sha256"):
        raise ValueError("Musical revision after must be the reviewed final master")
    return [item.strip() for item in warnings]


def package(root: str | Path, key: str, token: str, review: str) -> Path:
    """Freeze honestly attributed agent/human review without fabricating old approvals.

    This prepares a local package only. Publication still requires the current
    user's authorization and a separate, verified platform receipt.
    """
    root = Path(root).resolve()
    with _lock(root) as directory:
        run_path = _inside(directory / "runs", f"{key}.json")
        record = _read(run_path)
        if record["key"] != key or record["token"] != token or record["stage"] not in {"package", "hold", "complete"}:
            raise ValueError("Package requires the owner token and package, recoverable hold, or complete stage")
        song = _inside(root, record["song"])
        concept = _package_concept(song, record["concept"])
        record["concept"] = concept
        for event in record["events"]:
            for item in event["artifacts"]:
                file = _inside(song, item["path"])
                if not file.is_file() or sha256(file) != item["sha256"]:
                    raise ValueError("Prior stage evidence changed before packaging")
        review_path = _inside(song, review)
        review_digest = sha256(review_path)
        assessment = _read(review_path)
        if assessment.get("schema") != "eprs.producer-review/v1":
            raise ValueError("Expected eprs.producer-review/v1")
        if assessment.get("reviewer_type") not in {"agent", "human", "model-assisted"}:
            raise ValueError("Name the actual reviewer type")
        for field in ("reviewer", "method", "decision_note", "rights_note", "limitations"):
            if not isinstance(assessment.get(field), str) or not assessment[field].strip():
                raise ValueError(f"Review requires {field}")
        if assessment.get("decision") != "keep":
            raise ValueError("Review has not kept this production")
        validate_vocals(song, record["concept"].get("vocals", {"mode": "instrumental"}))
        musical_warnings = []
        if record.get("review_contract") == "eprs.musical-review/v1":
            musical_warnings = validate_musical_review(song, assessment)
            vocals = record["concept"].get("vocals", {"mode": "instrumental"})
            if vocals.get("mode") != "instrumental":
                vocal_review = _read(_inside(song, vocals["review"]))
                if vocal_review["context"]["sha256"] != assessment.get("master", {}).get("sha256"):
                    raise ValueError("Vocal context review must cover the final master")
        media: dict[str, dict] = {}
        for role in ("master", "video"):
            item = assessment.get(role, {})
            file = _inside(song, item.get("path", ""))
            if not file.is_file() or sha256(file) != item.get("sha256"):
                raise ValueError(f"Reviewed {role} is missing or changed")
            subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(file),
                            "-f", "null", "-"], check=True, capture_output=True, timeout=180)
            probe = json.loads(subprocess.check_output([
                "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(file)
            ], timeout=20))
            if role == "master" and not any(s.get("codec_name") == "pcm_s24le" for s in probe["streams"]):
                raise ValueError("Package requires a 24-bit PCM WAV master")
            if role == "video" and not {"audio", "video"}.issubset({s["codec_type"] for s in probe["streams"]}):
                raise ValueError("Package video must contain both picture and audio")
            media[role] = {"file": file, "probe": probe, "sha256": item["sha256"]}
        animal_presence = verify_animal_presence(song, concept.get("animal_audio"), media["master"]["file"])
        durations = [float(item["probe"]["format"]["duration"]) for item in media.values()]
        if abs(durations[0] - durations[1]) > 0.15:
            raise ValueError("Master/video durations do not match")
        correlation = soundtrack_correlation(media["master"]["file"], media["video"]["file"])
        if correlation < 0.97:
            raise ValueError("Video soundtrack does not match the reviewed master at time zero")
        final = song / "FINAL" / key
        if final.parent.is_symlink() or final.is_symlink():
            raise FileExistsError(final)
        outputs = {
            role: {"path": name, "sha256": media[role]["sha256"], "probe": media[role]["probe"]}
            for role, name in (("master", "master.wav"), ("video", "video.mp4"))
        }
        release = {
            "animal_presence": animal_presence,
            "schema": "eprs.producer-package/v1",
            "key": key, "concept": concept, "outputs": outputs,
            "soundtrack_correlation": correlation,
            "review": {"path": "review.json", "sha256": review_digest,
                       "reviewer_type": assessment["reviewer_type"], "method": assessment["method"],
                       "release_warnings": musical_warnings},
            "publication": {"performed": False, "authorization_inferred": False},
        }
        if final.exists():
            # A crash can leave the package installed before its run receipt was saved.
            # Reconcile only a fully verified match. Never rewrite an existing package.
            if not (final / "release.json").is_file():
                raise FileExistsError(final)
            existing = verify_package(final)
            if not existing.pop("created_at", None) or existing != release:
                raise FileExistsError(f"Existing package differs from this review: {final}")
            if record["stage"] == "complete":
                return final
        else:
            final.parent.mkdir(exist_ok=True)
            with tempfile.TemporaryDirectory(prefix=".package-", dir=final.parent) as folder:
                temporary = Path(folder)
                for role, output in outputs.items():
                    shutil.copy2(media[role]["file"], temporary / output["path"])
                shutil.copy2(review_path, temporary / "review.json")
                _write(temporary / "release.json", {**release, "created_at": _now()})
                verify_package(temporary)
                temporary.rename(final)
        record["events"].append({
            "at": _now(),
            "from": record["stage"],
            "to": "complete",
            "note": "Package verified and finalized; publish the resulting package when the current user has authorized public release.",
            "artifacts": [
                {"path": "FINAL/" + key + "/release.json", "sha256": sha256(final / "release.json")},
            ],
        })
        record["stage"] = "complete"
        _write(run_path, record)
        return final


def soundtrack_correlation(master: Path, video: Path) -> float:
    """Compare a bounded low-band decode; catch wrong masters and sync offsets."""
    signals = []
    for path in (master, video):
        data = subprocess.check_output([
            "ffmpeg", "-v", "error", "-i", str(path), "-t", "600", "-vn",
            "-af", "lowpass=f=3000", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"
        ], timeout=60)
        signal = array("h")
        signal.frombytes(data)
        import sys
        if sys.byteorder != "little":
            signal.byteswap()
        signals.append(signal)
    size = min(map(len, signals))
    if not size:
        return 0.0
    x, y = (signal[:size] for signal in signals)
    mx, my = sum(x) / size, sum(y) / size
    xx = sum((v - mx) ** 2 for v in x)
    yy = sum((v - my) ** 2 for v in y)
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / math.sqrt(xx * yy) if xx and yy else 0.0


def verify_package(directory: Path, *, verify: bool = True) -> dict:
    directory = directory.resolve()
    record = _read(directory / "release.json")
    if record.get("schema") != "eprs.producer-package/v1":
        raise ValueError("Unsupported producer package")
    for role in ("master", "video"):
        item = record.get("outputs", {}).get(role, {})
        file = _inside(directory, item.get("path", ""))
        if not file.is_file() or (verify and sha256(file) != item.get("sha256")):
            raise ValueError(f"Producer package {role} is missing or changed")
    item = record.get("review", {})
    path = _inside(directory, item.get("path", ""))
    if not path.is_file() or (verify and sha256(path) != item.get("sha256")):
        raise ValueError("Producer package review is missing or changed")
    assessment = _read(path)
    if assessment.get("decision") != "keep" or assessment.get("reviewer_type") != item.get("reviewer_type"):
        raise ValueError("Producer package review identity changed")
    for role in ("master", "video"):
        if assessment.get(role, {}).get("sha256") != record["outputs"][role]["sha256"]:
            raise ValueError("Producer package review does not bind its output")
    return record


def publication_summary(song: Path, *, verify: bool = True) -> dict:
    """Read the new producer's receipt without altering legacy publication state."""
    receipt = song / "notes" / "publication-receipt.json"
    result = {"receipts": 0, "public": 0, "url": None, "error": None}
    if not receipt.is_file():
        return result
    try:
        data = _read(receipt)
        if data.get("schema") != "eprs.producer-publication/v1":
            return result
        file = _inside(song / "FINAL", str(Path(data["release"]["path"]).relative_to("FINAL")))
        if verify and sha256(file) != data["release"]["sha256"]:
            raise ValueError("Producer publication package changed")
        record = verify_package(file.parent, verify=verify)
        if data.get("video_sha256") != record["outputs"]["video"]["sha256"]:
            raise ValueError("Producer publication video changed")
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}", data.get("video_id", "")):
            raise ValueError("Invalid platform video id")
        if data.get("url") != "https://youtu.be/" + data["video_id"]:
            raise ValueError("Platform URL does not match its video id")
        result.update(receipts=1, public=int(data.get("visibility") == "public"), url=data["url"])
    except (ValueError, KeyError, OSError) as exc:
        result["error"] = str(exc)
    return result


def add_parser(commands) -> None:
    parser = commands.add_parser("produce", help="Coordinate daily or on-demand music production")
    parser.add_argument("action", choices=["catalog", "brief", "status", "start", "advance", "package"])
    parser.add_argument("--root", default=".")
    parser.add_argument("--key")
    parser.add_argument("--owner")
    parser.add_argument("--song")
    parser.add_argument("--concept", help="JSON file with six authored method axes")
    parser.add_argument("--summary", action="store_true", help="Status without tokens or evidence trees")
    parser.add_argument("--seed", type=int, help="Replay brief choices with unchanged history, policy and tools")
    parser.add_argument("--format", choices=FORMATS, help="Brief direction (default song)")
    parser.add_argument(
        "--decision-mode", choices=("auto", *DECISION_MODES), default="auto",
        help="Brief ranking or start override: preplanned or mid-roll",
    )
    parser.add_argument("--voice-role", choices=ROLES, help="Explore local singing references for this part")
    parser.add_argument("--voice-reference", help="Pin a private roster alias")
    parser.add_argument("--voice-register", choices=REGISTERS)
    parser.add_argument("--voice-treatment", choices=TREATMENTS)
    parser.add_argument("--voice-tone", choices=TONES)
    parser.add_argument("--voice-score", type=Path, help="Match median pitch without rewriting the melody")
    parser.add_argument("--token")
    parser.add_argument("--stage", choices=[*STAGES, "hold"])
    parser.add_argument("--note")
    parser.add_argument("--review", help="Song-relative eprs.producer-review/v1 file")
    parser.add_argument("--artifact", action="append", default=[], help="Song-relative evidence path")


def run(args) -> dict | list:
    voice = {k.removeprefix("voice_"): v for k, v in vars(args).items()
             if k.startswith("voice_") and v is not None}
    if voice and args.action != "brief":
        raise ValueError("Voice choices apply to produce brief only")
    if args.action != "brief" and (args.seed is not None or args.format is not None):
        raise ValueError("--seed and --format apply to produce brief only")
    if args.summary and args.action != "status":
        raise ValueError("--summary applies to produce status only")
    if args.action == "catalog":
        return catalog(args.root)
    if args.action == "status":
        records = history(args.root)
        return [_summary(row) for row in records] if args.summary else records
    if not args.key:
        raise ValueError("--key is required")
    if args.action == "brief":
        return brief(args.root, args.key, args.decision_mode, target=args.format or "song", seed=args.seed, voice=voice or None)
    if args.action == "start":
        if not all((args.owner, args.song, args.concept)):
            raise ValueError("start requires --owner, --song and --concept")
        concept = _read(Path(args.concept))
        if args.decision_mode != "auto":
            concept["decision_mode"] = args.decision_mode
        return start(args.root, args.key, args.owner, args.song, concept)
    if args.action == "package":
        if not args.token or not args.review:
            raise ValueError("package requires --token and --review")
        return {"package": str(package(args.root, args.key, args.token, args.review))}
    if not all((args.token, args.stage, args.note)):
        raise ValueError("advance requires --token, --stage and --note")
    return advance(args.root, args.key, args.token, args.stage, args.note, args.artifact)
