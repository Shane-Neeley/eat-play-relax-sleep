// No wall clock. Replaying the checked frame indices also replays the captions.
try {
  const T = await import('./three.module.js');
  const {create} = await import('./scene.mjs');
  const plan = await (await fetch('clock')).json();
  const renderer = new T.WebGLRenderer({antialias:true, preserveDrawingBuffer:true});
  renderer.setSize(1080,1920,false);
  const draw = create(T,renderer,plan);
  const canvas = document.createElement('canvas');
  canvas.width=1080;
  canvas.height=1920;
  const ctx=canvas.getContext('2d',{alpha:false});
  ctx.textAlign='center';
  ctx.lineJoin='round';
  ctx.strokeStyle='#080b18';
  ctx.fillStyle='white';
  let n=0, cue=0, sent=0;
  const only=plan.only && new Set(plan.only);
  for (const [step,frames] of plan.beat_frames.entries()) {
    for(let i=0;i<frames;i++,n++) {
      if(only && !only.has(n)) continue;
      draw(step,i/frames,n/30);
      if(renderer.getContext().isContextLost()) throw Error('Lost WebGL context');
      ctx.drawImage(renderer.domElement,0,0);
      while(plan.cues[cue].end<=n) cue++;
      ctx.font='900 88px Arial, sans-serif';
      ctx.lineWidth=15;
      ctx.strokeText(plan.cues[cue].text,515,1515,890);
      ctx.fillText(plan.cues[cue].text,515,1515,890);
      ctx.font='bold 32px Arial, sans-serif';
      ctx.lineWidth=7;
      const source=plan.beats[step].source;
      const credit='Animation   ·   '+(plan.sources.find(s=>s.id===source).label || source);
      ctx.strokeText(credit,515,1605,850);
      ctx.fillText(credit,515,1605,850);
      const body=await new Promise(resolve=>canvas.toBlob(resolve,'image/jpeg',.97));
      if(!(await fetch(String(sent++),{method:'POST',body})).ok) throw Error('Frame rejected');
    }
  }
} catch (e) {
  await fetch('error',{method:'POST',body:String(e)+' '+e.stack});
}
