import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest
import wave

from eprs.library import add

spec = importlib.util.spec_from_file_location('sound_review', Path(__file__).parents[1] / 'scripts/build_sound_review.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


@unittest.skipUnless(shutil.which('ffprobe'), 'ffprobe required')
class SoundReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / 'tap.wav'
        with wave.open(str(self.source), 'wb') as f:
            f.setparams((1, 2, 8000, 0, 'NONE', 'not compressed'))
            f.writeframes(b'\x01\x00' * 800)
        self.sound = add(self.root, self.source, title='</script><script>alert(1)</script>',
                         provenance={'license_code': 'cc0'})

    def test_portable_hash_bound_bundle_and_html_escape(self):
        out = self.root / 'review'
        page = module.build(self.root, [self.sound['id'], self.sound['id']], out)
        manifest = json.loads((out / 'manifest.json').read_text())
        self.assertEqual(len(manifest['sounds']), 1)
        item = manifest['sounds'][0]
        self.assertEqual((out / item['audio']).read_bytes(), self.source.read_bytes())
        self.assertNotIn(str(self.root), page.read_text())
        self.assertNotIn('</script><script>alert(1)', page.read_text())
        self.assertIn('source_use_eligible:false', page.read_text())
        before = page.read_bytes()
        with self.assertRaises(FileExistsError):
            module.build(self.root, [self.sound['id']], out)
        self.assertEqual(before, page.read_bytes())

    def test_corrupt_source_and_missing_id_leave_no_bundle(self):
        out = self.root / 'review'
        with self.assertRaises(ValueError):
            module.build(self.root, [], out)
        Path(self.sound['file']).write_bytes(b'corrupt')
        with self.assertRaises(ValueError):
            module.build(self.root, [self.sound['id']], out)
        self.assertFalse(out.exists())

    @unittest.skipUnless(shutil.which('node'), 'node required')
    def test_review_validation_and_export_without_browser(self):
        import subprocess
        page = module.build(self.root, [self.sound['id']], self.root / 'review').read_text()
        # Exercise the page logic against a minimal DOM fixture, not a browser.
        harness = r'''
const vm=require('node:vm'),assert=require('node:assert/strict');
const html=require('node:fs').readFileSync(0,'utf8');
const embedded=html.match(/<script id="data" type="application\/json">([\s\S]*?)<\/script>/)[1];
const code=html.match(/<script>\n([\s\S]*?)<\/script>/)[1];
const alerts=[];let payload;
function el(tag){return {tag,value:'',children:[],append(x){this.children.push(x);if(tag==='select'&&this.children.length===1)this.value=x.textContent;},addEventListener(){},click(){},textContent:''};}
const nodes={data:{textContent:embedded},sounds:el('div'),reviewer:el('input'),save:el('button'),status:el('p')};
const context=vm.createContext({document:{createElement:el,getElementById:id=>nodes[id]},alert:x=>alerts.push(x),Blob:class{constructor(parts){payload=parts.join('');}},URL:{createObjectURL:()=>'',revokeObjectURL(){}},setTimeout:()=>{}});
vm.runInContext(code,context);
const save=()=>nodes.save.onclick();
save();assert.equal(JSON.parse(payload).records[0].decision,'unreviewed');
vm.runInContext("cards[0].state.value='candidate';cards[0].start.value='0';cards[0].end.value='0.05';cards[0].heard.value='TEST ONLY';",context);
save();assert.match(alerts.pop(),/name/);
nodes.reviewer.value='automated test fixture';
vm.runInContext("cards[0].end.value='99'",context);save();assert.match(alerts.pop(),/window/);
vm.runInContext("cards[0].end.value='0.05'",context);save();
const r=JSON.parse(payload).records[0];assert.equal(r.window.start_seconds,0);assert.equal(r.source_use_eligible,false);assert.equal(r.decision,'candidate');
vm.runInContext("cards[0].state.value='unreviewed'",context);save();assert.match(alerts.pop(),/decision/);
'''
        result = subprocess.run(['node', '-e', harness], input=page, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
