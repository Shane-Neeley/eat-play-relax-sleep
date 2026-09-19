#!/usr/bin/env python3
"""Create a private, portable listening desk from selected library sound IDs."""
import argparse
import json
import math
import shutil
import tempfile
from pathlib import Path

from eprs.library import show
from eprs.system import sha256

PAGE = '''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>EPRS sound review</title>
<style>body{font:17px system-ui;max-width:900px;margin:32px auto;padding:0 20px;background:#f5f2ea;color:#222}article{background:white;padding:24px;margin:20px 0;border:1px solid #bbb;border-radius:8px}label{display:block;margin:12px 0}input,textarea,select,button{font:inherit;padding:8px;max-width:100%;box-sizing:border-box}textarea,audio{width:100%}button{margin:4px}small{overflow-wrap:anywhere}#status{font-weight:bold}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style>
<h1>Listen for the gesture</h1>
<p>Play the original at normal gain. Record what you actually hear, including uncertainty and background sounds. Taxon names are source metadata, not listening findings.</p>
<p>Mark a raw window, then describe its timing, contour and possible musical role. This desk saves draft observations only; it does not approve source use or release. Keep this bundle private: it contains audio and provenance.</p>
<label>Reviewer <input id="reviewer" autocomplete="name"></label>
<p>Drafts live in this page until you download them. Export before closing; browser playback support depends on the original format.</p>
<div id="sounds"></div><button id="save">Download review notes</button><p id="status" role="status"></p>
<script id="data" type="application/json">__DATA__</script>
<script>
const data=JSON.parse(document.getElementById('data').textContent);
const cards=[];
function element(tag,text,parent){const e=document.createElement(tag);if(text)e.textContent=text;if(parent)parent.append(e);return e;}
function field(parent,label,tag='input'){const l=element('label',label,parent);return element(tag,'',l);}
for(const sound of data.sounds){
 const card=element('article','',document.getElementById('sounds'));
 element('h2',sound.title,card);element('small','SHA-256: '+sound.id,card);
 const player=element('audio','',card);player.controls=true;player.preload='metadata';player.src=sound.audio;
 const state=field(card,'Listening decision','select');
 for(const s of ['unreviewed','candidate','uncertain','reject']){const option=element('option',s,state);option.value=s;}
 const start=field(card,'Start seconds');const end=field(card,'End seconds');
 for(const f of [start,end]){f.type='number';f.min='0';f.max=String(sound.duration_seconds);f.step='0.001';}
 for(const [label,f] of [['Mark start',start],['Mark end',end]]){const b=element('button',label,card);b.onclick=()=>{f.value=player.currentTime.toFixed(3);};}
 const play=element('button','Play marked window',card);let stop=null;
 play.onclick=()=>{const a=Number(start.value),b=Number(end.value);if(!start.value||!end.value||!(a>=0&&b>a&&b<=sound.duration_seconds)){alert('Mark a valid window first.');return;}player.currentTime=a;stop=b;player.play().catch(()=>alert('This browser cannot play the original. Open the bundled audio in your audio editor.'));};
 player.addEventListener('timeupdate',()=>{if(stop!==null&&player.currentTime>=stop){player.pause();stop=null;}});
 const heard=field(card,'What was heard / uncertainty','textarea');
 const structure=field(card,'Timing, contour, repetitions and background (observations)','textarea');
 const idea=field(card,'Musical response (your composition idea)','textarea');
 const details=element('details','',card);element('summary','Source provenance',details);element('pre',JSON.stringify(sound.provenance,null,2),details);
 cards.push({sound,state,start,end,heard,structure,idea});
}
document.getElementById('save').onclick=()=>{
 const reviewer=document.getElementById('reviewer').value.trim();const records=[];
 for(const c of cards){
  if(c.state.value==='unreviewed'&&[c.start,c.end,c.heard,c.structure,c.idea].some(f=>f.value.trim())){alert('Choose a listening decision for '+c.sound.title+' before exporting edited notes.');return;}
  const a=c.start.value===''?null:Number(c.start.value),b=c.end.value===''?null:Number(c.end.value);
  if(c.state.value!=='unreviewed'&&(!reviewer||!c.heard.value.trim())){alert('A reviewed decision needs your name and what was heard.');return;}
  if((a!==null||b!==null||c.state.value==='candidate')&&!(a!==null&&b!==null&&Number.isFinite(a)&&Number.isFinite(b)&&a>=0&&b>a&&b<=c.sound.duration_seconds)){alert('Invalid or missing raw window for '+c.sound.title);return;}
  records.push({source_sha256:c.sound.id,decision:c.state.value,reviewer:c.state.value==='unreviewed'?null:reviewer,review_method:c.state.value==='unreviewed'?null:'reviewer-entered listening notes',window:a===null?null:{start_seconds:a,end_seconds:b},what_was_heard:c.heard.value.trim(),structural_observations:c.structure.value.trim(),composition_idea:c.idea.value.trim(),source_use_eligible:false});
 }
 const report={schema:'eprs.sound-review-draft/v1',created_at:new Date().toISOString(),boundary:'Draft notes; not source verification or release approval.',records};
 const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)+'\\n'],{type:'application/json'}));
 const link=element('a');link.href=url;link.download='sound-review-'+Date.now()+'.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
 document.getElementById('status').textContent='Download requested. Keep the JSON with your project notes.';
};
</script></html>'''


def build(root: Path, identities: list[str], out: Path) -> Path:
    root = root.resolve()
    out = out.resolve()
    if out.exists():
        raise FileExistsError(out)
    if not identities:
        raise ValueError('Select at least one sound ID')
    # Read and validate every object before creating an output directory.
    sounds = []
    library = root / '.eprs-local/library'
    for identity in dict.fromkeys(identities):
        sound = show(root, identity)
        source = Path(sound['file']).resolve()
        if not source.is_relative_to((library / 'objects').resolve()) or sha256(source) != identity:
            raise ValueError('Library object escaped its directory or failed integrity check')
        duration = float(sound['probe']['format']['duration'])
        if not math.isfinite(duration) or duration <= 0:
            raise ValueError('Source needs a finite positive duration')
        sounds.append((source, {'id': identity, 'title': sound['title'],
                               'audio': 'audio/' + source.name,
                               'duration_seconds': duration,
                               'provenance': sound['provenance']}))
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.sound-review-', dir=out.parent) as staging:
        stage = Path(staging) / 'bundle'
        (stage / 'audio').mkdir(parents=True)
        for source, sound in sounds:
            destination = stage / sound['audio']
            shutil.copyfile(source, destination)
            if sha256(destination) != sound['id']:
                raise ValueError('Source changed while copying')
        data = {'schema': 'eprs.sound-review-bundle/v1', 'sounds': [s for _, s in sounds]}
        (stage / 'manifest.json').write_text(json.dumps(data, indent=2) + '\n')
        # JSON inside script tags must not allow provider text to close the tag.
        embedded = json.dumps(data).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
        (stage / 'index.html').write_text(PAGE.replace('__DATA__', embedded))
        # Exclusive destination creation keeps existing work untouched.
        out.mkdir()
        for child in stage.iterdir():
            shutil.move(str(child), out / child.name)
    return out / 'index.html'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path.cwd())
    parser.add_argument('--id', action='append', required=True, dest='identities')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    print(build(args.root, args.identities, args.out))


if __name__ == '__main__':
    main()
