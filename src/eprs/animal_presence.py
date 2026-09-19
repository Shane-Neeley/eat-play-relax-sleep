"""Verify a documented natural animal passage is present in a release master.

This checks audio correspondence, not species identity or perceptual quality.
"""
from array import array
import json
import math
from pathlib import Path
import subprocess
import sys

from .system import sha256


def declaration(value):
    if not isinstance(value, dict) or type(value.get('required')) is not bool:
        raise ValueError('Declare animal_audio.required true for animal songs, false otherwise')
    return value


def _file(song, item):
    if not isinstance(item, dict) or not isinstance(item.get('path'), str):
        raise ValueError('Animal evidence requires a path and SHA-256')
    path = (song / item['path']).resolve()
    if not path.is_relative_to(song.resolve()) or not path.is_file() or sha256(path) != item.get('sha256'):
        raise ValueError('Animal evidence missing, outside song, or changed')
    return path


def _audio(path, start, duration):
    data = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(path), '-ss', str(start),
                                   '-t', str(duration), '-ac', '1', '-ar', '8000', '-f', 'f32le', '-'], timeout=30)
    values = array('f')
    values.frombytes(data)
    if sys.byteorder != 'little':
        values.byteswap()
    if len(values) < round(duration * 8000) - 2 or not all(math.isfinite(v) for v in values):
        raise ValueError('Animal presence window exceeds audio or contains invalid samples')
    return values


def verify(song: Path, value, master: Path):
    # Old run records retain their historical contract; all new claims declare it.
    if value is None:
        return []
    value = declaration(value)
    if not value['required']:
        return []
    sources = value.get('sources')
    if not isinstance(sources, list) or not sources:
        raise ValueError('Animal songs require real documented animal recordings in the master')
    results = []
    for item in sources:
        if not isinstance(item, dict):
            raise ValueError('Animal source entry must be an object')
        source = _file(song, item.get('source'))
        review = json.loads(_file(song, item.get('review')).read_text())
        if review.get('source_kind') != 'real-animal-recording' or review.get('source', {}).get('sha256') != sha256(source):
            raise ValueError('Animal review must bind the real recording; synthesis is not a substitute')
        for field in ('reviewer', 'method', 'identity_basis', 'source_url', 'license', 'license_url'):
            if not isinstance(review.get(field), str) or not review[field].strip():
                raise ValueError(f'Animal review requires {field}')
        proof = item.get('presence', {})
        if not isinstance(proof, dict):
            raise ValueError('Animal presence must be an object')
        a, b, duration = (proof.get(k) for k in ('source_start', 'master_start', 'duration'))
        if not all(type(x) in (int, float) and math.isfinite(x) for x in (a, b, duration)) or min(a, b) < 0 or not .25 <= duration <= 10:
            raise ValueError('Animal presence requires finite starts and 0.25–10 seconds of comparison')
        raw = review.get('raw_window_seconds', [])
        if (not isinstance(raw, list) or len(raw) != 2
                or not all(type(v) in (int, float) and math.isfinite(v) for v in raw)
                or not raw[0] <= a < a + duration <= raw[1]):
            raise ValueError('Animal proof must stay inside the reviewed raw window')
        x, y = _audio(source, a, duration), _audio(master, b, duration)
        n = min(len(x), len(y))
        x, y = x[:n], y[:n]
        mx, my = sum(x)/n, sum(y)/n
        xx = sum((v-mx)**2 for v in x)
        yy = sum((v-my)**2 for v in y)
        if min(xx, yy) < 1e-10:
            raise ValueError('Animal presence cannot be established from silence')
        correlation = sum((u-mx)*(v-my) for u, v in zip(x, y)) / math.sqrt(xx*yy)
        gain = math.sqrt(yy/xx)
        if correlation < .85 or not .01 <= gain <= 100:
            raise ValueError('Animal recording is absent, mismatched, or obscured in the declared master passage')
        results.append({'source_sha256':sha256(source), 'presence':proof,
                        'correlation':correlation, 'rms_ratio':gain,
                        'boundary':'Signal correspondence only; species and rights come from source evidence.'})
    return results
