import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from eprs.animal_presence import declaration, verify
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
            'license':'fixture','license_url':'https://example.org/rights','raw_window_seconds':[0,2]}))
        self.value = {'required':True,'sources':[{'source':self.item(self.source),'review':self.item(self.review),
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
