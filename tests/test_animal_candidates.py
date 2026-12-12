import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from eprs.animal_candidates import _discover_sounds, candidate_sounds, prepare_candidates
from eprs.system import new_song


def observation(identifier, sounds):
    return {'id': identifier, 'sounds': [
        {'id': number, 'license_code': license, 'attribution': 'Recorder',
         'file_url': f'https://example.org/{number}.wav', 'file_content_type': 'audio/wav'}
        for number, license in sounds]}


class CandidateTests(unittest.TestCase):
    def test_diverse_recordings_and_sound_level_rights(self):
        records = [observation(1, [(11, 'cc-by'), (12, 'cc0'), (13, 'cc-by-nc')]),
                   observation(2, [(21, 'cc-by')])]
        self.assertEqual(candidate_sounds(records, 3), [(1, 11), (2, 21), (1, 12)])

    def test_seed_reaches_beyond_newest_without_losing_observation_diversity(self):
        records = [observation(i, [(10*i, 'cc-by'), (10*i+1, 'cc0'), (10*i+2, 'cc-by-nc')])
                   for i in range(1, 21)]
        first = candidate_sounds(records, 4, seed=17)
        self.assertEqual(first, candidate_sounds(records, 4, seed=17))
        samples = [candidate_sounds(records, 4, seed=n) for n in range(40)]
        self.assertEqual({obs for sample in samples for obs, _ in sample}, set(range(1, 21)))
        for sample in samples:
            self.assertEqual(len({obs for obs, _ in sample}), 4)
            self.assertTrue(all(sound % 10 in (0, 1) for _, sound in sample))

    def test_unknown_hidden_duplicate_and_unattributed_are_excluded(self):
        record = observation(1, [(11, 'cc-by'), (12, 'cc0'), (13, None)])
        record['sounds'][0].pop('attribution')
        record['sounds'][1]['hidden'] = True
        self.assertEqual(candidate_sounds([record, record], 4), [])


class AgentDiscoveryTests(unittest.TestCase):
    def response(self, results):
        payload = {'results': results, 'total_unit': 'candidate_observations', 'total_results': len(results),
                   'retrieved_at': '2026-06-01T12:00:00Z', 'source_url': 'https://api.inaturalist.org/v2/observations'}
        return subprocess.CompletedProcess([], 0, json.dumps(payload), '')

    def card(self):
        media = {'type': 'sound', 'id': 17, 'url': 'https://static.inaturalist.org/sounds/17.wav',
                 'content_type': 'audio/wav', 'license_code': 'cc-by', 'attribution': 'Ada Recorder'}
        return {'id': 32, 'url': 'https://www.inaturalist.org/observations/32', 'taxon': {'scientific_name': 'Test frog'},
                'quality_grade': 'needs_id', 'observer': 'different-account', 'observed_on': '2026-05-30',
                'media': [media, {**media, 'id': 18, 'attribution': 'Sound licensed CC-BY'},
                          {**media, 'id': 19, 'license_code': 'cc-by-nc'}]}

    @patch('eprs.animal_candidates.which', return_value='/bin/inat-agent')
    @patch('eprs.animal_candidates.subprocess.run')
    def test_media_query_keeps_asset_credit_separate_and_retains_scope(self, run, _which):
        run.return_value = self.response([self.card()])
        choices, args, discovery = _discover_sounds(100, 2)
        self.assertEqual(choices, [(32, 17)])
        exe, tool, raw = run.call_args.args[0]
        self.assertEqual((exe, tool, json.loads(raw)), ('/bin/inat-agent', 'find_media', args))
        self.assertEqual(args['taxon_id'], 100)
        selected, = discovery['selected']
        self.assertEqual((selected['observer'], selected['attribution'], selected['quality_grade']),
                         ('different-account', 'Ada Recorder', 'needs_id'))
        self.assertEqual(discovery['total_unit'], 'candidate_observations')

    @patch('eprs.animal_candidates.which', return_value='/bin/inat-agent')
    @patch('eprs.animal_candidates._sound_request')
    @patch('eprs.animal_candidates.subprocess.run')
    def test_page_seed_and_agent_receipt(self, run, legacy, _which):
        card = self.card()
        card['sensitive'] = True
        run.return_value = self.response([card])
        with tempfile.TemporaryDirectory() as folder:
            song = new_song(Path(folder), 'auditions')
            with patch('eprs.animal_candidates.download_inaturalist_sound', side_effect=RuntimeError('offline')):
                report = prepare_candidates(100, song, 'notes/check', page=3, seed=712)
            self.assertEqual(report['seed'], 712)
            self.assertEqual(json.loads(run.call_args.args[0][2])['page'], 3)
            selected, = report['discovery']['selected']
            self.assertIsNone(selected['observed_on'])
            self.assertIsNone(selected['observer'])
            self.assertEqual(selected['sound_url'], card['media'][0]['url'])
            self.assertEqual(selected['review_url'], card['url'])
            self.assertEqual(selected['attribution'], 'Ada Recorder')
            self.assertFalse(report['source_use_eligible'])
            self.assertEqual(json.loads((song / 'notes/check/auditions.json').read_text()), report)
        legacy.assert_not_called()

    @patch('eprs.animal_candidates.which', return_value='/bin/inat-agent')
    @patch('eprs.animal_candidates._sound_request')
    @patch('eprs.animal_candidates.subprocess.run')
    def test_bad_page_fails_before_network(self, run, legacy, _which):
        for page in (0, -1, 51, True):
            with self.assertRaisesRegex(ValueError, 'page'):
                _discover_sounds(100, 2, page=page)
        run.assert_not_called()
        legacy.assert_not_called()

    @patch('eprs.animal_candidates.which', return_value='/bin/inat-agent')
    @patch('eprs.animal_candidates._sound_request')
    @patch('eprs.animal_candidates.subprocess.run')
    def test_empty_and_failed_agent_queries_are_distinct(self, run, legacy, _which):
        run.return_value = self.response([])
        self.assertEqual(_discover_sounds(100, 2)[0], [])
        run.side_effect = subprocess.CalledProcessError(1, ['inat-agent'], stderr='429; wait')
        with self.assertRaisesRegex(RuntimeError, '429'):
            _discover_sounds(100, 2)
        legacy.assert_not_called()

    @patch('eprs.animal_candidates.which', return_value=None)
    @patch('eprs.animal_candidates._sound_request')
    def test_standalone_install_retains_direct_lookup(self, request, _which):
        request.return_value = json.dumps({'results': [observation(20, [(21, 'cc0')])]}).encode()
        choices, _, discovery = _discover_sounds(20, 2, page=2, seed=3)
        self.assertIn('page=2&', request.call_args.args[0])
        self.assertEqual(discovery['query_url'], request.call_args.args[0])
        self.assertEqual(choices, [(20, 21)])
        self.assertEqual(discovery['provider'], 'iNaturalist API v1')

    @patch('eprs.animal_candidates.audit_inaturalist_sound')
    @patch('eprs.animal_candidates.download_inaturalist_sound')
    @patch('eprs.animal_candidates._discover_sounds')
    def test_changed_rights_at_freeze_prevent_audition(self, discover, freeze, audit):
        discover.return_value = ([(32, 17)], {}, {'provider': 'inat-agent'})
        freeze.return_value = (Path('unused'), None, {'sound': {'license_code': 'cc-by-nc'}})
        with tempfile.TemporaryDirectory() as d:
            song = new_song(Path(d), 'test')
            report = prepare_candidates(100, song, 'notes/check', limit=2)
        self.assertEqual(report['candidates'], [])
        self.assertEqual(report['failures'][0]['sound_id'], 17)
        audit.assert_not_called()
