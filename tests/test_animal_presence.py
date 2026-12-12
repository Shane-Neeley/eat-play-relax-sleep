import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from eprs.animal_presence import _normalize_source_audit, declaration, verify
from eprs.system import sha256


@unittest.skipUnless(shutil.which('ffmpeg'), 'ffmpeg required')
class AnimalPresenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.song = Path(self.temp.name)
        for name,frequency in [('source',440),('wrong',770)]:
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i',f'sine=frequency={frequency}:duration=2',str(self.song/f'{name}.wav')],check=True)
        self.source = self.song/'source.wav'
        self.review = self.song/'review.json'
        self.review.write_text(json.dumps({'source_kind':'real-animal-recording','source':self.item(self.source),
            'reviewer':'test fixture','method':'Synthetic test only, not a real animal claim',
            'identity_basis':'test fixture','source_url':'https://example.org/source',
            'license':'fixture','license_url':'https://example.org/rights','raw_window_seconds':[0,2],
            'call_review': {'animal_audible': True, 'method': 'human-listening', 'description': 'Synthetic test attestation only'},
            'mix_review': {'animal_audible': True, 'method': 'human-listening', 'description': 'Synthetic test attestation only', 'master_sha256': sha256(self.source)}}))
        self.value: dict = {'required':True,'sources':[{'source':self.item(self.source),'review':self.item(self.review),
            'presence':{'source_start':.1,'master_start':.1,'duration':1}}]}

    def item(self,path):
        return {'path':path.name,'sha256':sha256(path)}

    def test_missing_declaration_and_source_are_rejected(self):
        with self.assertRaises(ValueError):
            declaration(None)
        with self.assertRaises(ValueError):
            declaration({'required':'false'})
        with self.assertRaises(ValueError):
            verify(self.song,{'required':True},self.source)
        self.assertEqual(verify(self.song,{'required':False},self.source),[])

    def test_correspondence_missing_sound_and_changed_evidence(self):
        result=verify(self.song,self.value,self.source)
        self.assertGreater(result[0]['correlation'],.99)
        with self.assertRaisesRegex(ValueError,'absent'):
            verify(self.song,self.value,self.song/'wrong.wav')
        self.review.write_text('{}')
        with self.assertRaisesRegex(ValueError,'changed'):
            verify(self.song,self.value,self.source)

    def test_proof_cannot_exceed_reviewed_window(self):
        self.value['sources'][0]['presence']['duration']=3
        with self.assertRaisesRegex(ValueError,'reviewed'):
            verify(self.song,self.value,self.source)
        self.value['sources'][0]['presence']['duration']=float('nan')
        with self.assertRaisesRegex(ValueError,'finite'):
            verify(self.song,self.value,self.source)

    def test_metadata_only_review_is_a_warning_not_a_package_veto(self):
        record = json.loads(self.review.read_text())
        record.pop('call_review')
        self.review.write_text(json.dumps(record))
        self.value['sources'][0]['review'] = self.item(self.review)
        result = verify(self.song, self.value, self.source)
        self.assertEqual(result[0]['audibility']['call']['status'], 'not-attested')
        self.assertTrue(result[0]['release_warnings'])

    def test_unverified_source_window_is_disclosed_separately(self):
        result = verify(self.song, self.value, self.source)
        self.assertTrue(any(
            'source window was not independently verified' in warning
            for warning in result[0]['release_warnings']
        ))

    def test_audit_identity_and_pending_or_rejected_source(self):
        audit = {
            'schema': 'eprs.inaturalist-source-audit/v1',
            'decision': 'review-required', 'source_use_eligible': False,
            'source': {**self.item(self.source), 'iNaturalist': {
                'sha256': sha256(self.source), 'observation_url': 'https://example.org/test',
                'license_code': 'cc-by',
            }},
            'candidate_regions': [{'start_seconds': 0, 'end_seconds': 2}],
        }
        normalized = _normalize_source_audit(audit, self.source, .1, 1)
        self.assertIn('automated', normalized['reviewer'])
        audit['reviewer'] = 'test reviewer'
        self.assertEqual(_normalize_source_audit(audit, self.source, .1, 1)['reviewer'], 'test reviewer')
        self.review.write_text(json.dumps(audit))
        self.value['sources'][0]['review'] = self.item(self.review)
        pending = verify(self.song, self.value, self.source)[0]
        self.assertEqual(pending['audibility']['call']['status'], 'not-attested')
        self.assertTrue(pending['release_warnings'])
        audit['decision'] = 'reject'
        self.review.write_text(json.dumps(audit))
        self.value['sources'][0]['review'] = self.item(self.review)
        with self.assertRaisesRegex(ValueError, 'source review rejected'):
            verify(self.song, self.value, self.source)

    def test_explicit_inaudibility_cannot_be_promoted_by_correlation(self):
        initial = self.review.read_text()
        for kind in ('call', 'mix'):
            record = json.loads(initial)
            record[kind + '_review']['animal_audible'] = False
            self.review.write_text(json.dumps(record))
            self.value['sources'][0]['review'] = self.item(self.review)
            with self.assertRaisesRegex(ValueError, f'{kind} review rejected'):
                verify(self.song, self.value, self.source)

    def test_quiet_correlated_copy_fails_audibility(self):
        quiet = self.song / 'quiet.wav'
        subprocess.run(['ffmpeg', '-v', 'error', '-i', str(self.source), '-af', 'volume=0.02', str(quiet)], check=True)
        with self.assertRaisesRegex(ValueError, 'too quiet'):
            verify(self.song, self.value, quiet)

    def test_master_revision_records_stale_mix_review_as_warning(self):
        record = json.loads(self.review.read_text())
        record['mix_review']['master_sha256'] = 'old-master'
        self.review.write_text(json.dumps(record))
        self.value['sources'][0]['review'] = self.item(self.review)
        result = verify(self.song, self.value, self.source)
        self.assertEqual(result[0]['audibility']['mix']['status'], 'not-attested')
        self.assertTrue(any('mix audibility' in warning for warning in result[0]['release_warnings']))

    def test_model_output_must_match_audio_and_cover_window(self):
        record = json.loads(self.review.read_text())
        evidence = self.song / 'model.json'
        for source_hash, end, message in [(sha256(self.source), .5, 'does not cover'),
                                         ('wrong-hash', 2, 'different audio')]:
            evidence.write_text(json.dumps({'source': {'sha256': source_hash},
                                           'windows': [{'start_seconds': 0, 'end_seconds': end}]}))
            record['call_review'].update(method='audio-model', model='fixture', evidence=self.item(evidence))
            self.review.write_text(json.dumps(record))
            self.value['sources'][0]['review'] = self.item(self.review)
            with self.assertRaisesRegex(ValueError, message):
                verify(self.song, self.value, self.source)
