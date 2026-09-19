"""Opt-in local singing phrase cache; no serialized model objects or private text.

The caller supplies all inference dependencies. Absolute placement and labels
do not affect SoulX processing, but seed and every acoustic field do.
"""
import hashlib
import json
import os
from pathlib import Path
import tempfile


def runtime_digest(path: Path) -> str:
    digest = hashlib.sha256()
    files = sorted(path.rglob("*.py")) if path.is_dir() else [path]
    for file in files:
        if path.is_dir():
            digest.update(str(file.relative_to(path)).encode())
        with file.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
    # The phoneset is an inference dependency as well as Python code.
    if path.is_dir():
        phone = path / "soulxsinger/utils/phoneme/phone_set.json"
        if phone.exists():
            digest.update(phone.read_bytes())
    return digest.hexdigest()


class PhraseCache:
    def __init__(self, root: Path):
        self.root = root
        root.mkdir(parents=True, exist_ok=True, mode=0o700)

    @staticmethod
    def key(identity: dict, segment: dict, seed: int) -> str:
        acoustic = {k: v for k, v in segment.items() if k not in {"time", "index"}}
        data = {"schema": 1, "identity": identity, "segment": acoustic, "seed": seed}
        return hashlib.sha256(json.dumps(data, sort_keys=True, allow_nan=False).encode()).hexdigest()

    def read(self, key: str, rate: int):
        import numpy as np
        import soundfile as sf
        wav = self.root / f"{key}.wav"
        meta = self.root / f"{key}.json"
        try:
            record = json.loads(meta.read_text())
            if record["sha256"] != runtime_digest(wav):
                return None
            wave, actual_rate = sf.read(wav, dtype="float32")
            if actual_rate != rate or wave.ndim != 1 or not len(wave) or not np.isfinite(wave).all():
                return None
            return wave
        except (OSError, ValueError, KeyError, RuntimeError):
            return None

    def write(self, key: str, wave, rate: int):
        import soundfile as sf
        # Unique temporary files and atomic replacement keep interrupted writes
        # from being accepted. A concurrent mismatched pair is simply a miss.
        fd, temporary = tempfile.mkstemp(dir=self.root, suffix=".wav")
        os.close(fd)
        temp = Path(temporary)
        metadata = temp.with_suffix(".json")
        try:
            sf.write(temp, wave, rate, subtype="FLOAT")
            metadata.write_text(json.dumps({"sha256": runtime_digest(temp)}))
            os.chmod(metadata, 0o600)
            os.replace(temp, self.root / f"{key}.wav")
            os.replace(metadata, self.root / f"{key}.json")
        finally:
            temp.unlink(missing_ok=True)
            metadata.unlink(missing_ok=True)
