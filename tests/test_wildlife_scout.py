from copy import deepcopy
from datetime import date
import io
import json
import unittest
from unittest.mock import patch
from urllib.parse import parse_qsl, urlparse

from eprs.inaturalist_insights import hotspot_region
from eprs.wildlife_scout import rank_observations, scout
from scripts.wildlife_scout import main


def observation(identifier=10, taxon_id=20):
    return {'id': identifier, 'taxon': {'id': taxon_id, 'ancestor_ids': [1],
            'name': 'Test animal', 'observations_count': 12}, 'quality_grade': 'research',
            'observed_on': '2026-09-05', 'location': 'sensitive',
            'sounds': [{'id': 3, 'file_url': 'https://example.com/a.wav',
                        'license_code': 'cc-by', 'attribution': 'Recorder'}]}


class WildlifeScoutTests(unittest.TestCase):
    def test_licenses_sensitive_locations_tentative_and_dedup(self):
        first = observation()
        other = observation(11, 21)
        other['quality_grade'] = 'needs_id'
        other['sounds'][0]['license_code'] = 'cc-by-nc'
        selected = rank_observations([first, deepcopy(first), other])
        self.assertEqual(len(selected), 2)
        self.assertNotIn('location', selected[0])
        self.assertEqual(selected[1]['identification'], 'tentative')
        self.assertEqual(selected[1]['media'][0]['reuse'], 'reference-only')
        self.assertEqual(selected[0]['media'][0]['attribution'], 'Recorder')

    def test_plants_introduced_cooldown_and_overflow(self):
        plant = observation(12, 22)
        plant['taxon']['ancestor_ids'] = [47126]
        introduced = observation(13, 23)
        introduced.update(introduced=True, threatened=True, endemic=True)
        result = rank_observations([plant, introduced, observation()], limit=1)
        self.assertEqual(result[0]['taxon_id'], 20)
        self.assertEqual(rank_observations([observation()], seen=(20,)), [])
        introduced_only = rank_observations([introduced])[0]
        self.assertFalse(any('threatened' in x or 'global' in x for x in introduced_only['reasons']))

    def test_watchlist_overrides_recency_and_missing_attribution_is_not_cleared(self):
        old = observation(9, 99)
        old['sounds'][0]['attribution'] = None
        result = rank_observations([observation(), old], watchlist=(99,))
        self.assertEqual(result[0]['taxon_id'], 99)
        self.assertEqual(result[0]['media'][0]['reuse'], 'reference-only')

    def test_sensitive_audio_keeps_no_date_and_placeholder_credit_does_not_qualify(self):
        obs = observation()
        obs['coordinates_obscured'] = True
        obs['sounds'][0]['attribution'] = 'Sound licensed CC-BY'
        item, = rank_observations([obs])
        self.assertIsNone(item['observed_on'])
        self.assertEqual(item['media'][0]['reuse'], 'reference-only')

    def test_photos_require_credit_at_the_asset_level(self):
        obs = observation()
        obs['photos'] = [
            {'id': i, 'url': 'https://example.org/p.jpg', 'license_code': 'cc-by', 'attribution': credit}
            for i, credit in enumerate((' ', 'Photo licensed CC-BY', 'Photo by Ann'), 1)
        ]
        images = [m for m in rank_observations([obs])[0]['media'] if m['kind'] == 'image']
        self.assertEqual([m['reuse'] for m in images], ['reference-only', 'reference-only', 'candidate-subject-to-review'])

    def test_api_failure_is_not_zero_results(self):
        with patch('eprs.wildlife_scout._sound_request', return_value=b'{"error":"oops"}'):
            with self.assertRaises(ValueError):
                scout(place_id=10)

    @patch('eprs.wildlife_scout._sound_request')
    def test_place_and_hotspot_keep_the_same_window_ranking_and_media_rules(self, request):
        hidden = observation()
        hidden.update(geoprivacy='obscured', place_guess='private address')
        hidden['photos'] = [{'id': 9, 'url': 'https://example.org/p.jpg', 'license_code': 'cc-by-nc'}]
        records = [hidden, observation(11, 21)]
        request.return_value = json.dumps({'results': records})
        today = date(2026, 12, 12)
        with patch('eprs.wildlife_scout.date') as clock:
            clock.today.return_value = today
            local = scout(place_id=10, sounds=True, watchlist=(20,))
            sample = scout(hotspot_sample='daily', sounds=True, watchlist=(20,))
        self.assertEqual(request.call_count, 2)
        self.assertNotIn('region', local)
        self.assertEqual(local['query']['place_id'], 10)
        self.assertEqual(local['query']['d1'], '2026-12-05')
        region = hotspot_region('daily', today)
        self.assertEqual(sample['region'], region.to_dict())
        expected = {k: str(v) for k, v in local['query'].items() if k != 'place_id'}
        expected.update(region.query_params())
        self.assertEqual(dict(parse_qsl(urlparse(request.call_args.args[0]).query)), expected)
        self.assertEqual(sample['query']['sound_license'], 'cc0,cc-by')
        self.assertEqual(sample['candidates'], local['candidates'])
        first = sample['candidates'][0]
        self.assertIsNone(first['observed_on'])
        self.assertNotIn('location', first)
        self.assertNotIn('private address', json.dumps(sample))
        self.assertEqual([m['reuse'] for m in first['media']], ['candidate-subject-to-review', 'reference-only'])

    @patch('eprs.wildlife_scout._sound_request')
    def test_invalid_regions_fail_before_fetch(self, request):
        for args in ({}, {'place_id': 10, 'hotspot_sample': 1}, {'hotspot_sample': 0},
                     {'hotspot_sample': 50}, {'hotspot_sample': 'unknown'}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                scout(**args)
        for options in ([], ['--place-id', '10', '--hotspot-sample', 'daily'],
                        ['--hotspot-sample', '50'], ['--hotspot-sample', 'unknown']):
            with self.subTest(options=options):
                with (
                    patch('sys.stderr', new_callable=io.StringIO),
                    patch('sys.argv', ['scout', '--out', 'report.json', *options]),
                    self.assertRaises(SystemExit) as err,
                ):
                    main()
                self.assertEqual(err.exception.code, 2)
        request.assert_not_called()

    @patch('eprs.wildlife_scout._sound_request', return_value=b'{"results":[]}')
    def test_cli_selects_one_area_by_map_number(self, request):
        with (
            patch('sys.argv', ['scout', '--hotspot-sample', '49', '--out', 'report.json']),
            patch('sys.stdout', new_callable=io.StringIO),
            patch('scripts.wildlife_scout.save_report') as save,
        ):
            main()
        request.assert_called_once()
        report = save.call_args.args[0]
        self.assertEqual(report['region'], hotspot_region(49, date.today()).to_dict())
        self.assertNotIn('place_id', report['query'])
