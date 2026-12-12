from copy import deepcopy
import unittest
from unittest.mock import patch

from eprs.wildlife_scout import rank_observations, scout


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
