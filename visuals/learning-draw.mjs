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
  const story=plan.look==='story', round="'Arial Rounded MT Bold', 'Nunito', Arial, sans-serif";
  // Big yellow part name with an arrow to the part. Scenes return these from draw.
  function tag({text, x, y, to, size=112, grow=1, color='#ffc21a'}) {
    if(grow<=0) return;
    ctx.save();
    ctx.lineCap='round';
    if(to) {
      const lines=text.split('\n').length, from=[x, y+(to[1]>y ? size*(lines-.45) : -size*1.05)];
      const end=[from[0]+(to[0]-from[0])*grow, from[1]+(to[1]-from[1])*grow], a=Math.atan2(end[1]-from[1],end[0]-from[0]);
      for(const [style,w] of [['#14131c',20],['white',10]]) {
        ctx.strokeStyle=style;ctx.lineWidth=w;ctx.beginPath();
        ctx.moveTo(...from);ctx.lineTo(...end);
        for(const s of [-1,1]) {ctx.moveTo(...end);ctx.lineTo(end[0]-34*Math.cos(a+s*.55),end[1]-34*Math.sin(a+s*.55));}
        ctx.stroke();
      }
    }
    ctx.translate(x,y);ctx.scale(grow,grow);
    ctx.font='900 '+size+'px '+round;ctx.strokeStyle='#14131c';ctx.fillStyle=color;ctx.lineWidth=size*.2;
    text.split('\n').forEach((t,i)=>{ctx.strokeText(t,0,i*size*.98,980);ctx.fillText(t,0,i*size*.98,980);});
    ctx.restore();
  }
  let n=0, cue=0, sent=0;
  const only=plan.only && new Set(plan.only);
  for (const [step,frames] of plan.beat_frames.entries()) {
    for(let i=0;i<frames;i++,n++) {
      if(only && !only.has(n)) continue;
      const tags=draw(step,i/frames,n/30);
      if(renderer.getContext().isContextLost()) throw Error('Lost WebGL context');
      ctx.drawImage(renderer.domElement,0,0);
      while(plan.cues[cue].end<=n) cue++;
      if(Array.isArray(tags)) tags.forEach(tag);
      if(story) {
        // Sources belong in the description here. The picture keeps the whole page.
        ctx.font='900 78px '+round;ctx.lineWidth=17;ctx.strokeStyle='#14131c';ctx.fillStyle='white';
        ctx.strokeText(plan.cues[cue].text,540,1400,940);
        ctx.fillText(plan.cues[cue].text,540,1400,940);
      } else {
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
      }
      const body=await new Promise(resolve=>canvas.toBlob(resolve,'image/jpeg',.97));
      if(!(await fetch(String(sent++),{method:'POST',body})).ok) throw Error('Frame rejected');
    }
  }
} catch (e) {
  await fetch('error',{method:'POST',body:String(e)+' '+e.stack});
}
