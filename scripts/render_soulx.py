#!/usr/bin/env python3
"""Render validated scores with an installed SoulX runtime and consented voice.

Run in a prepared Torch/SoulX environment. References remain outside the public
repository; the receipt records hashes, never private reference paths or text.
"""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
import sys
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from eprs.singing_score import phrase_placements, validate_score
from eprs.voice_cache import PhraseCache, runtime_digest


def _stamp(path: Path):
    stat = path.stat()
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "runtime",
        "model",
        "config",
        "score",
        "output",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--reference", type=Path)
    source.add_argument("--voice-id", help="Verified local prompt alias from the singer roster")
    parser.add_argument("--reference-score", type=Path)
    parser.add_argument("--roster", type=Path, default=Path(".eprs-local/voice-cast.json"))
    parser.add_argument("--consent", action="store_true", required=True)
    parser.add_argument("--device", default="mps")
    parser.add_argument("--steps", type=int, default=32)
    parser.add_argument("--seed", type=int, default=20260905)
    parser.add_argument("--auto-shift", action="store_true", help="Allow SoulX automatic octave/key alignment to the reference.")
    parser.add_argument("--pitch-shift", type=int, default=0, help="Explicit semitone shift passed to SoulX (default: 0).")
    parser.add_argument("--phrase-cache", type=Path, help="Private local cache; verified WAVs only")
    args = parser.parse_args()
    if args.voice_id is not None:
        if args.reference_score is not None:
            parser.error("--voice-id already supplies the reference score")
        from eprs.voice_cast import load_reference
        try:
            ref = load_reference(args.roster, args.voice_id)
        except ValueError as exc:
            parser.error(str(exc))
        args.reference = ref.folder / "prompt.wav"
        args.reference_score = ref.folder / "prompt.json"
    elif args.reference_score is None:
        parser.error("--reference requires --reference-score")
    inputs = {name: getattr(args, name) for name in ("model", "config", "reference", "reference_score", "score")}
    before = {name: _stamp(path) for name, path in inputs.items()}
    score_hash = runtime_digest(args.score)
    score = json.loads(args.score.read_text())
    reference_score = json.loads(args.reference_score.read_text())
    validate_score(score)
    validate_score(reference_score)
    if len(reference_score) != 1 or reference_score[0]["time"][0] != 0:
        parser.error("Reference must be one aligned phrase starting at zero")
    if args.output.exists():
        parser.error("Output directory already exists; preserve prior takes")
    if not 1 <= args.steps <= 128:
        parser.error("Steps must be between 1 and 128")
    sys.path.insert(0, str(args.runtime.resolve()))
    import numpy as np
    import soundfile as sf
    import torch
    from cli.inference import build_model
    from soulxsinger.utils.data_processor import DataProcessor
    from soulxsinger.utils.file_utils import load_config

    config = load_config(args.config)
    rate = int(config.audio.sample_rate)
    reference_info = sf.info(args.reference)
    if (
        abs(
            reference_info.duration
            - sum(map(float, reference_score[0]["duration"].split()))
        )
        > 0.025
    ):
        parser.error("Reference audio duration must match aligned reference metadata")
    started = perf_counter()
    cache = PhraseCache(args.phrase_cache) if args.phrase_cache else None
    identity = {
        "model": runtime_digest(args.model), "config": runtime_digest(args.config),
        "reference": runtime_digest(args.reference),
        "reference_score": runtime_digest(args.reference_score),
        "runtime": runtime_digest(args.runtime), "runner": runtime_digest(Path(__file__)),
        "torch": torch.__version__, "device": args.device, "steps": args.steps,
        "auto_shift": args.auto_shift, "pitch_shift": args.pitch_shift,
    }
    model = None
    args.output.mkdir(parents=True)
    waves = []
    pending = []
    timings = []
    for i, segment in enumerate(score):
        phrase_started = perf_counter()
        key = PhraseCache.key(identity, segment, args.seed + i)
        wave = cache.read(key, rate) if cache else None
        hit = wave is not None
        if wave is not None:
            sf.write(args.output / f"phrase-{i:02}.wav", wave, rate, subtype="FLOAT")
            waves.append(wave)
            timings.append({"index": i, "cache_hit": True, "seconds": perf_counter()-phrase_started})
            print(f"Reused phrase {i + 1}/{len(score)}", flush=True)
            continue
        if model is None:
            processor = DataProcessor(
                config.audio.hop_size,
                rate,
                str(args.runtime / "soulxsinger/utils/phoneme/phone_set.json"),
                args.device,
            )
            reference = processor.process(copy.deepcopy(reference_score[0]), str(args.reference))
            model = build_model(str(args.model), config, args.device)
        torch.manual_seed(args.seed + i)
        data = {
            "prompt": reference,
            "target": processor.process(copy.deepcopy(segment)),
        }
        with torch.inference_mode():
            wave = (
                model.infer(
                    data,
                    control="score",
                    n_steps=args.steps,
                    cfg=config.infer.cfg,
                    auto_shift=args.auto_shift,
                    pitch_shift=args.pitch_shift,
                )
                .squeeze()
                .cpu()
                .numpy()
            )
        if wave.ndim != 1 or not len(wave) or not np.isfinite(wave).all():
            raise ValueError("Model returned invalid audio")
        sf.write(args.output / f"phrase-{i:02}.wav", wave, rate, subtype="FLOAT")
        if cache:
            pending.append((key, wave))
        waves.append(wave)
        timings.append({"index": i, "cache_hit": hit, "seconds": perf_counter()-phrase_started})
        print(f"Saved phrase {i + 1}/{len(score)}", flush=True)
    starts, total = phrase_placements(score, [len(w) for w in waves], rate)
    merged = np.zeros(total, dtype=np.float32)
    for start, wave in zip(starts, waves):
        merged[start : start + len(wave)] += wave
    sf.write(args.output / "vocal.wav", merged, rate, subtype="FLOAT")

    # Reuse the exact input hashes bound to cache keys. Avoid reading a multi-GB
    # checkpoint again and reject an input replaced during a render.
    if any(_stamp(path) != before[name] for name, path in inputs.items()):
        raise RuntimeError("Input changed during singing render. Keep this take unverified.")
    if cache:
        for key, wave in pending:
            cache.write(key, wave, rate)
    receipt = {
        "schema": "eprs.soulx-render/v2",
        "model": "Soul-AILab/SoulX-Singer",
        "model_sha256": identity["model"],
        "reference_sha256": identity["reference"],
        "reference_score_sha256": identity["reference_score"],
        "score_sha256": score_hash,
        "config_sha256": identity["config"],
        "output_sha256": runtime_digest(args.output / "vocal.wav"),
        "steps": args.steps,
        "seed": args.seed,
        "device": args.device,
        "control": "score",
        "auto_shift": args.auto_shift,
        "pitch_shift": args.pitch_shift,
        "sample_rate": rate,
        "consent": True,
        "assembly": "additive; all generated samples retained",
        "phrase_lengths": [len(w) for w in waves],
        "timing": {"total_seconds": perf_counter()-started, "phrases": timings},
        "runtime_sha256": identity["runtime"],
    }
    (args.output / "manifest.json").write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    main()
