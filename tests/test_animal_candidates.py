import unittest
from eprs.animal_candidates import candidate_sounds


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

    def test_unknown_hidden_duplicate_and_unattributed_are_excluded(self):
        record = observation(1, [(11, 'cc-by'), (12, 'cc0'), (13, None)])
        record['sounds'][0].pop('attribution')
        record['sounds'][1]['hidden'] = True
        self.assertEqual(candidate_sounds([record, record], 4), [])
