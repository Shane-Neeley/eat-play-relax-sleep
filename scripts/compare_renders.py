#!/usr/bin/env python3
"""Find the closest recent renders by sound and picture, entirely offline.

Pass explicit local safetensors directories. No playback, downloads, or remote
code. Compare like formats. Similar subjects can score highly even with different
art direction. Use the result to choose what to audition side by side.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def sample_times(seconds: float) -> tuple[list[float], list[float]]:
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("Expected a finite, positive media duration")
    frames = [min(0.5, seconds / 10), seconds * .25, seconds * .5, seconds * .85]
    windows = [0.0]
    if seconds >= 20:
        windows.append(seconds * .5)
    return frames, windows


def decode(path: Path, start: float, *options: str) -> bytes:
    return subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-ss", str(start),
         "-protocol_whitelist", "file", "-i", str(path.resolve()), *options, "pipe:1"],
        check=True, stdout=subprocess.PIPE, timeout=45,
    ).stdout


def nearest(features):
    """Return nearest other render per input, keeping the two modalities separate."""
    import numpy as np

    data = np.asarray(features, dtype=np.float64)
    if data.ndim != 2 or len(data) < 2 or not np.isfinite(data).all():
        raise ValueError("Need at least two finite feature vectors")
    norms = np.linalg.norm(data, axis=1, keepdims=True)
    if (norms == 0).any():
        raise ValueError("Empty feature vector")
    unit = data / norms
    matrix = unit @ unit.T
    np.fill_diagonal(matrix, -np.inf)
    return [{"index": int(j), "cosine": round(float(matrix[i, j]), 5)}
            for i, j in enumerate(matrix.argmax(axis=1))]


def compare(paths: list[Path], vision: Path | None, audio: Path | None) -> dict:
    import numpy as np
    import torch
    from transformers import ASTFeatureExtractor, ASTModel, Dinov2Model

    torch.set_num_threads(min(4, torch.get_num_threads()))
    if not all(path.is_file() for path in paths):
        raise ValueError("Pass local media files only")
    models = {}
    if vision:
        models["vision"] = digest(vision / "model.safetensors")
        encoder = Dinov2Model.from_pretrained(vision, local_files_only=True, use_safetensors=True).eval()
    if audio:
        models["audio"] = digest(audio / "model.safetensors")
        listener = ASTModel.from_pretrained(audio, local_files_only=True, use_safetensors=True).eval()
        extractor = ASTFeatureExtractor.from_pretrained(audio, local_files_only=True)

    rows, images, sounds = [], [], []
    with torch.inference_mode():
        for path in paths:
            seconds = float(subprocess.check_output([
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "csv=p=0", "-protocol_whitelist", "file", str(path.resolve()),
            ], timeout=20))
            frames, windows = sample_times(seconds)
            row = {"index": len(rows), "sha256": digest(path)}
            if vision:
                pixels = [decode(path, t, "-map", "0:v:0", "-frames:v", "1", "-vf",
                                 "scale=224:224:flags=bicubic", "-pix_fmt", "rgb24",
                                 "-f", "rawvideo") for t in frames]
                # Retain the whole title and credit area instead of cropping portraits.
                batch = np.frombuffer(b"".join(pixels), dtype=np.uint8).reshape(len(frames), 224, 224, 3)
                rgb = torch.tensor(batch, dtype=torch.float32) / 255
                rgb = (rgb - torch.tensor([.485, .456, .406])) / torch.tensor([.229, .224, .225])
                image = encoder(rgb.permute(0, 3, 1, 2)).pooler_output
                images.append(image.mean(dim=0).numpy())
                row["frame_seconds"] = frames
            if audio:
                samples = [np.frombuffer(decode(path, t, "-map", "0:a:0", "-t", "10", "-ac", "1",
                                                "-ar", "16000", "-f", "f32le"), dtype="<f4").copy()
                           for t in windows]
                if any(not wave.size or not np.any(wave) for wave in samples):
                    raise ValueError(f"Empty or silent sample in input {len(rows)}")
                features = extractor(samples, sampling_rate=16000, return_tensors="pt")
                sounds.append(listener(**features).pooler_output.mean(dim=0).numpy())
                row["audio_start_seconds"] = windows
            rows.append(row)
    return {
        "schema": "eprs.render-neighbors/v1",
        "models_sha256": models, "inputs": rows,
        "picture": nearest(images) if vision else None,
        "sound": nearest(sounds) if audio else None,
        "boundary": "Sample similarity only. Inspect each pair. No listening or release decision.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vision", type=Path, help="local facebook/dinov2-small directory")
    parser.add_argument("--audio", type=Path, help="local MIT/ast-finetuned-audioset-10-10-0.4593 directory")
    parser.add_argument("renders", nargs="+", type=Path)
    args = parser.parse_args()
    if not (args.vision or args.audio) or len(args.renders) < 2:
        parser.error("Choose --vision or --audio or both, and supply at least two renders")
    for item in [*args.renders, args.vision, args.audio]:
        if item is not None and not item.exists():
            parser.error(f"Missing local input {item}")
    print(json.dumps(compare(args.renders, args.vision, args.audio), indent=2))


if __name__ == "__main__":
    main()
