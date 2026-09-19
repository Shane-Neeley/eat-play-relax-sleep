import json
import io
from contextlib import redirect_stdout
from pathlib import Path
import shutil
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
import wave

from eprs.cli import parser, _run_main
from eprs.library import add, database, run, scan, search, show
from eprs.system import new_song, sha256


@unittest.skipUnless(shutil.which('ffprobe'), 'ffprobe required')
class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.song = new_song(self.root / 'songs', 'First Song')
        self.audio = self.root / 'tap.wav'
        with wave.open(str(self.audio), 'wb') as output:
            output.setparams((1, 2, 8000, 0, 'NONE', 'not compressed'))
            output.writeframes(b'\x10\x00' * 800)

    def command(self, *args):
        return run(parser().parse_args(['library', '--root', str(self.root), *args]))

    def test_progressive_intake_dedup_and_references(self):
        original = self.audio.read_bytes()
        first = add(self.root, self.audio, title='Stone tap', tags=['Stone'],
                    provenance={'license_code': 'cc0'}, song=self.song, goal='gentle percussion')
        duplicate = self.root / 'renamed.wav'
        duplicate.write_bytes(original)
        second = add(self.root, duplicate, title='Another name', tags=['DRY'],
                     provenance={'license_code': None, 'note': 'uncertain other source'},
                     song=self.song, role='rim candidate')
        self.assertEqual(first['id'], second['id'])
        self.assertEqual(second['title'], 'Stone tap')
        self.assertEqual(second['tags'], ['dry', 'stone'])
        self.assertEqual(len(second['provenance']), 2)
        self.assertEqual(len(second['links']), 2)
        self.assertFalse(second['source_use_eligible'])
        self.assertEqual(len(search(self.root, 'gentle')), 1)
        self.assertEqual(len(search(self.root, tag='DRY', song=self.song)), 1)
        self.assertEqual(search(self.root, "' OR 1=1 --"), [])
        self.assertEqual(self.audio.read_bytes(), original)
        self.assertEqual(Path(second['file']).read_bytes(), original)

    def test_needs_link_tag_and_export(self):
        need = self.command('need', 'rain on a roof', '--song', str(self.song), '--goal', 'sleep record')['need']
        sound = add(self.root, self.audio, need=need)
        self.assertEqual(self.command('needs'), [])
        self.assertEqual(self.command('needs', '--all')[0]['sound_id'], sound['id'])
        self.command('link', sound['id'], '--song', str(self.song), '--role', 'rain stand-in')
        self.command('tag', sound['id'], 'Texture')
        self.assertEqual(len(self.command('search', 'rain stand-in')), 1)
        exported = self.command('export')
        self.assertEqual(exported['sounds'][0]['tags'], ['texture'])
        self.assertNotIn('file', exported['sounds'][0])
        self.assertFalse(Path(exported['sounds'][0]['path']).is_absolute())
        with self.assertRaises(ValueError):
            self.command('fulfill', '99999', sound['id'])
        with self.assertRaises(ValueError):
            add(self.root, self.audio, need=99999)
        self.assertEqual(self.command('check')['errors'], [])

    def test_incremental_sidecars_hash_check_and_bad_records(self):
        folder = self.song / 'references/external-audio/roof'
        folder.mkdir(parents=True)
        media = folder / 'rain.wav'
        shutil.copyfile(self.audio, media)
        sidecar = media.with_suffix('.wav.json')
        sidecar.write_text(json.dumps({'schema': 'eprs.external-audio/v1',
            'role': 'rain texture', 'sound': {'id': 'x', 'license_code': 'cc-by'},
            'output': {'path': str(media.relative_to(self.song)), 'sha256': sha256(media)}}))
        first = scan(self.root)
        second = scan(self.root)
        self.assertEqual(first, second)
        self.assertEqual(first['distinct_sounds'], 1)
        self.assertEqual(len(self.command('export')['sounds']), 1)
        media.write_bytes(b'changed')
        broken = scan(self.root)
        self.assertEqual(len(broken['errors']), 1)
        self.assertEqual(self.command('check')['errors'], [])
        sidecar.write_text('[]')
        self.assertEqual(len(scan(self.root)['errors']), 1)
        sidecar.write_text(json.dumps({'schema':'eprs.external-audio/v1','output':{'path':'../../tap.wav','sha256':sha256(self.audio)}}))
        self.assertEqual(len(scan(self.root)['errors']), 1)

    def test_library_corruption_is_visible_and_not_overwritten(self):
        sound = add(self.root, self.audio)
        target = Path(sound['file'])
        target.write_bytes(b'changed')
        with self.assertRaises(ValueError):
            add(self.root, self.audio)
        self.assertEqual(target.read_bytes(), b'changed')
        self.assertEqual(len(self.command('check')['errors']), 1)

    def test_concurrent_add_is_one_object_and_accumulates_tags(self):
        def intake(index):
            return add(self.root, self.audio, tags=[str(index)])['id']
        with ThreadPoolExecutor(max_workers=4) as pool:
            ids = list(pool.map(intake, range(4)))
        self.assertEqual(len(set(ids)), 1)
        self.assertEqual(show(self.root, ids[0])['tags'], ['0','1','2','3'])
        with database(self.root) as (db, _):
            self.assertEqual(db.execute('SELECT count(*) FROM sounds').fetchone()[0], 1)

    def test_invalid_audio_and_changed_source_never_register(self):
        with patch('eprs.library.probe', return_value={'streams': []}):
            with self.assertRaises(ValueError):
                add(self.root, self.audio)
        with self.assertRaises(ValueError):
            add(self.root, self.audio, expected_sha256='0'*64)
        self.assertEqual(self.command('search'), [])
        with self.assertRaises(ValueError):
            search(self.root, limit=0)

    def test_inaturalist_optional_intake_hook_registers_frozen_source(self):
        record = {'source': {'url': 'https://www.inaturalist.org/observations/1'},
                  'sound': {'id': 2, 'license_code': 'cc0'},
                  'rights': {'publication_status': 'commercial-compatible-subject-to-attribution'},
                  'output': {'sha256': sha256(self.audio)}}
        with patch('eprs.cli.download_inaturalist_sound', return_value=(self.audio, self.root/'sidecar.json', record)):
            with redirect_stdout(io.StringIO()):
                result = _run_main(['inaturalist', 'sound', '1', '--song', str(self.song),
                                    '--role', 'forest call', '--library-root', str(self.root)])
        self.assertEqual(result, 0)
        self.assertEqual(len(search(self.root, 'forest call')), 1)
        self.assertEqual(show(self.root, sha256(self.audio))['provenance'], [record])


if __name__ == '__main__':
    unittest.main()
