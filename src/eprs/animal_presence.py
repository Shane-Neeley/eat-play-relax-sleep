"""Verify a documented natural animal passage is present in a release master.

This checks audio correspondence, not species identity or perceptual quality.
Human or audio-model listening can strengthen the record, but an unattended
agent must not turn the absence of that reviewer into a publication veto.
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
                                   '-t', str(duration), '-ac', '1', '-ar', '24000', '-f', 'f32le', '-'], timeout=30)
    values = array('f')
    values.frombytes(data)
    if sys.byteorder != 'little':
        values.byteswap()
    if len(values) < round(duration * 24000) - 2 or not all(math.isfinite(v) for v in values):
        raise ValueError('Animal presence window exceeds audio or contains invalid samples')
    return values


def _model_evidence(song, review, audio, start, duration):
    """Bind model output to the same audio and covered interval as the claim."""
    if review['method'] != 'audio-model':
        return
    evidence = json.loads(_file(song, review.get('evidence')).read_text())
    if evidence.get('source', {}).get('sha256') != sha256(audio):
        raise ValueError('Audio-model evidence refers to different audio')
    windows = evidence.get('windows', [])
    if not isinstance(windows, list) or not any(
        isinstance(window, dict)
        and type(window.get('start_seconds')) in (int, float)
        and type(window.get('end_seconds')) in (int, float)
        and 0 <= window['start_seconds'] <= start
        and start + duration <= window['end_seconds']
        for window in windows
    ):
        raise ValueError('Audio-model evidence does not cover the declared passage')


def _normalize_source_audit(review, source, start, duration):
    """Accept the existing iNaturalist audit shape without inventing listening."""
    if review.get('schema') != 'eprs.inaturalist-source-audit/v1':
        return review
    source_record = review.get('source', {})
    inaturalist = source_record.get('iNaturalist', {})
    if source_record.get('sha256') != sha256(source) or inaturalist.get('sha256') != sha256(source):
        return review
    provenance_url = inaturalist.get('observation_url')
    license_code = inaturalist.get('license_code')
    if not isinstance(provenance_url, str) or not isinstance(license_code, str):
        return review
    license_urls = {
        'cc-by': 'https://creativecommons.org/licenses/by/4.0/',
        'cc0': 'https://creativecommons.org/publicdomain/zero/1.0/',
    }
    normalized = dict(review)
    normalized.update({
        'source_kind': 'real-animal-recording',
        'reviewer': review.get('reviewer') or 'EPRS automated iNaturalist source audit',
        'method': 'iNaturalist source-document inspection plus generic acoustic audit; no perceptual listening',
        'identity_basis': 'iNaturalist observation taxon metadata; acoustic heuristics do not identify the species or call',
        'source_url': provenance_url,
        'license': inaturalist.get('attribution', license_code),
        'license_url': license_urls.get(license_code, f'https://creativecommons.org/licenses/{license_code}/'),
    })
    if not isinstance(normalized.get('raw_window_seconds'), list):
        for region in review.get('candidate_regions', []):
            if not isinstance(region, dict):
                continue
            region_start = region.get('start_seconds')
            region_end = region.get('end_seconds')
            if (type(region_start) in (int, float) and type(region_end) in (int, float)
                    and region_start <= start and start + duration <= region_end):
                normalized['raw_window_seconds'] = [region_start, region_end]
                break
    return normalized


def _audibility_review(song, review, *, source, master, start, duration, kind):
    """Return an attributed listening status without making it a package gate.

    Older/current unattended runs may have only provenance and signal
    correspondence.  Preserve that limitation as a warning.  When a review is
    supplied, validate it before calling it attested; malformed or stale review
    text is also a warning rather than evidence we did not actually obtain.
    """
    warnings = []
    if not isinstance(review, dict):
        warnings.append(f'{kind} audibility was not perceptually attested')
        return {'status': 'not-attested', 'method': None}, warnings

    method = review.get('method')
    description = review.get('description')
    current = kind == 'call' or review.get('master_sha256') == sha256(master)
    if current and (review.get('animal_audible') is False or review.get('decision') == 'reject'):
        raise ValueError(f'{kind} review rejected animal audibility. Replace or re-review the passage.')
    valid = (
        review.get('animal_audible') is True
        and method in {'human-listening', 'audio-model'}
        and isinstance(description, str)
        and len(description.strip()) >= 12
    )
    if not current or not valid:
        warnings.append(f'{kind} audibility review is absent, incomplete, or not bound to the reviewed audio')
        return {'status': 'not-attested', 'method': method if isinstance(method, str) else None}, warnings

    if method == 'audio-model':
        _file(song, review.get('evidence'))
        if not isinstance(review.get('model'), str) or not review['model'].strip():
            raise ValueError(f'{kind} audio-model review requires model identity')
        _model_evidence(
            song,
            review,
            source if kind == 'call' else master,
            start,
            duration,
        )
    return {'status': 'attested', 'method': method}, warnings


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
        # A pending legacy audit is uncertain. An explicit rejection is negative evidence.
        if review.get('decision') == 'reject':
            raise ValueError('Animal source review rejected this recording. Replace or re-review it.')
        review = _normalize_source_audit(review, source, item.get('presence', {}).get('source_start', -1),
                                         item.get('presence', {}).get('duration', -1))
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
        component_rms = correlation * math.sqrt(yy / n)
        component_dbfs = 20 * math.log10(max(component_rms, 1e-12))
        if component_dbfs < -42:
            raise ValueError('Animal passage is too quiet: correlated component below -42 dBFS; raise it or expose it')
        call_status, call_warnings = _audibility_review(
            song,
            review.get('call_review'),
            source=source,
            master=master,
            start=a,
            duration=duration,
            kind='call',
        )
        mix_status, mix_warnings = _audibility_review(
            song,
            review.get('mix_review'),
            source=source,
            master=master,
            start=b,
            duration=duration,
            kind='mix',
        )
        selection_warnings = []
        if review.get('source_use_eligible') is not True:
            selection_warnings.append(
                'source window was not independently verified as the audible animal; '
                'signal correspondence cannot substitute for source listening'
            )
        results.append({'source_sha256':sha256(source), 'presence':proof,
                        'correlated_component_dbfs': component_dbfs,
                        'correlation':correlation, 'rms_ratio':gain,
                        'audibility': {'call': call_status, 'mix': mix_status},
                        'release_warnings': [*selection_warnings, *call_warnings, *mix_warnings],
                        'boundary':'Correspondence and level are checked. Listening status is preserved separately; species remains a distinct claim.'})
    return results
