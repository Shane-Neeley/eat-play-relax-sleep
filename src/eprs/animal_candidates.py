"""Compare multiple rights-compatible recordings before choosing an animal hook.

Network intake is bounded. Raw files retain their provenance; review previews
are untreated, at the native rate. Scores only order auditions, never approve.
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
from urllib.parse import urlencode

from .inaturalist_audio import (
    INATURALIST_API, _sound_request, _sound_record, download_inaturalist_sound,
)
from .source_audit import audit_inaturalist_sound, write_source_audit_report
from .system import load_song_manifest, sha256


def candidate_sounds(records: list[dict], limit: int) -> list[tuple[int, int]]:
    """Round robin across observations, not first-match or taxon deduplication."""
    groups = []
    seen = set()
    for observation in records:
        group = []
        for sound in observation.get('sounds') or []:
            try:
                obs, item = _sound_record(observation, sound.get('id'))
            except (ValueError, AttributeError):
                continue
            key = (obs['id'], item['id'])
            if key in seen or item['license_code'] not in {'cc0', 'cc-by'}:
                continue
            if item['license_code'] == 'cc-by' and not sound.get('attribution'):
                continue
            seen.add(key)
            group.append(key)
        if group:
            groups.append(group)
    return [group[index] for index in range(max(map(len, groups), default=0))
            for group in groups if index < len(group)][:limit]


def prepare_candidates(taxon_id: int, song: str | Path, out: str | Path,
                       *, limit: int = 4, profile: str = 'auto') -> dict:
    if type(taxon_id) is not int or taxon_id <= 0 or type(limit) is not int or not 2 <= limit <= 8:
        raise ValueError('positive taxon_id and limit between 2 and 8 required')
    if profile not in {'auto', 'bird', 'generic'}:
        raise ValueError('profile must be auto, bird, or generic')
    song = Path(song).resolve()
    load_song_manifest(song)
    out = (song / out).resolve()
    if not out.is_relative_to(song / 'notes'):
        raise ValueError('candidate output must be a new directory under song notes/')
    if out.exists():
        raise FileExistsError(out)
    parameters = {'taxon_id': taxon_id, 'sounds': 'true', 'sound_license': 'cc0,cc-by',
                  'per_page': 50, 'order_by': 'created_at', 'order': 'desc'}
    payload = json.loads(_sound_request(f'{INATURALIST_API}/observations?{urlencode(parameters)}',
                                       'EPRS-animal-auditions/1.0', 30))
    if not isinstance(payload, dict) or not isinstance(payload.get('results'), list):
        raise ValueError('invalid iNaturalist response')
    choices = candidate_sounds(payload['results'], limit)
    out.mkdir(parents=True)
    report = {'schema': 'eprs.animal-auditions/v1', 'query': parameters, 'candidates': [],
              'failures': [], 'source_use_eligible': False,
              'boundary': 'One bounded page; no species proof or automatic selection. Review raw previews before use.',
              'selection_boundary': 'A detector rank is a review aid, not a source selection. Only an explicit source-window verification may authorize use in a composition.',
              }
    for observation_id, sound_id in choices:
        # Do not retry network failures; report partial progress and stop intake.
        try:
            source, _, _ = download_inaturalist_sound(observation_id, song, 'animal-auditions', sound_id=sound_id)
        except RuntimeError as exc:
            report['failures'].append({'sound_id': sound_id, 'reason': str(exc)})
            break
        try:
            audit = audit_inaturalist_sound(source, song, max_candidates=3, profile=profile)
            audit_path = out / f'{sound_id}-audit.json'
            write_source_audit_report(audit, audit_path, protected_paths=[source])
            previews = []
            for region in audit['candidate_regions']:
                if not region['ranked_for_review']:
                    continue
                preview = out / f'{sound_id}-window-{region["rank"]}.wav'
                duration = float(audit['source']['probe']['format']['duration'])
                center = (region['start_seconds'] + region['end_seconds']) / 2
                start = max(0, min(center - 2.5, duration - 5))
                end = min(duration, max(start + 5, region['end_seconds']))
                start = min(start, region['start_seconds'])
                subprocess.run(['ffmpeg', '-v', 'error', '-n', '-i', str(source),
                                '-ss', str(start), '-t', str(end - start),
                                '-c:a', 'pcm_s24le', str(preview)], check=True, timeout=30)
                previews.append({'path': str(preview.relative_to(song)), 'sha256': sha256(preview),
                                 'raw_window_seconds': [start, end],
                                 'candidate_window_seconds': [region['start_seconds'], region['end_seconds']]})
            report['candidates'].append({'sound_id': sound_id, 'source': audit['source'],
                                         'decision': audit['decision'], 'score': audit['analysis']['maximum_score'],
                                         'audit': str(audit_path.relative_to(song)), 'previews': previews})
        except (ValueError, RuntimeError, subprocess.SubprocessError) as exc:
            report['failures'].append({'sound_id': sound_id, 'reason': str(exc)})
    report['candidates'].sort(key=lambda item: item['score'], reverse=True)
    report['decision'] = 'review-candidates' if any(c['previews'] for c in report['candidates']) else 'find-another-recording'
    (out / 'auditions.json').write_text(json.dumps(report, indent=2) + '\n')
    return report
