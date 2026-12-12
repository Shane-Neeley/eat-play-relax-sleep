#!/usr/bin/env python3
"""Transcribe short local hook excerpts blind, without a lyric or title hint.

Use Qwen3-ASR in a prepared, isolated environment. Transcripts stay private.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from compare_renders import decode, digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True, help="Local Qwen3-ASR Transformers directory")
    parser.add_argument("--start", type=float, default=0.0)
    parser.add_argument("--seconds", type=float, default=20)
    parser.add_argument("clips", type=Path, nargs="+")
    args = parser.parse_args()
    if not math.isfinite(args.start) or args.start < 0 or not 0 < args.seconds <= 30:
        parser.error("Use a nonnegative start time and up to 30 seconds per clip")
    if not (args.model / "model.safetensors").is_file() or not all(f.is_file() for f in args.clips):
        parser.error("Provide local model weights and local media files")

    import numpy as np
    import torch
    from transformers import AutoModelForMultimodalLM, AutoProcessor

    torch.set_num_threads(min(4, torch.get_num_threads()))
    processor = AutoProcessor.from_pretrained(args.model, local_files_only=True)
    model = AutoModelForMultimodalLM.from_pretrained(
        args.model, local_files_only=True, use_safetensors=True, dtype=torch.float32,
    ).eval()
    rows = []
    with torch.inference_mode():
        for i, clip in enumerate(args.clips):
            pcm = decode(clip, args.start, "-map", "0:a:0", "-t", str(args.seconds),
                         "-ar", "16000", "-ac", "1", "-f", "f32le")
            audio = np.frombuffer(pcm, dtype="<f4").copy()
            if len(audio) < 4000 or not np.isfinite(audio).all() or not np.any(audio):
                parser.error(f"Select at least a quarter second of nonsilent audio for clip {i}")
            inputs = processor.apply_transcription_request(audio=audio)
            ids = model.generate(**inputs, max_new_tokens=192, do_sample=False)
            words = processor.decode(ids[:, inputs.input_ids.shape[1]:], return_format="transcription_only")
            rows.append({
                "index": i, "sha256": digest(clip), "start_seconds": args.start,
                "duration_seconds": len(audio) / 16000, "transcript": words[0],
            })
    print(json.dumps({
        "schema": "eprs.hook-words/v1", "windows": rows,
        "model_sha256": digest(args.model / "model.safetensors"),
        "boundary": "Machine transcript. Check mishearings against the recording with a listener.",
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
