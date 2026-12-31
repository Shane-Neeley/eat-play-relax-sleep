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
  const images = new Map();
  if (Array.isArray(plan.assets) && plan.assets.length) {
    await Promise.all(plan.assets.map(name => new Promise((resolve, reject) => {
      const img = new Image();
      img.onload = () => { images.set(name, img); resolve(); };
      img.onerror = () => reject(Error('Failed to load asset ' + name));
      img.src = 'assets/' + encodeURIComponent(name);
    })));
  }
  function arrow(from, end) {
    const a = Math.atan2(end[1]-from[1], end[0]-from[0]);
    for(const [style,w] of [['#14131c',20],['white',10]]) {
      ctx.strokeStyle=style;ctx.lineWidth=w;ctx.beginPath();
      ctx.moveTo(...from);ctx.lineTo(...end);
      for(const s of [-1,1]) {ctx.moveTo(...end);ctx.lineTo(end[0]-34*Math.cos(a+s*.55),end[1]-34*Math.sin(a+s*.55));}
      ctx.stroke();
    }
  }
  // Inked Polaroid / field-evidence photo card, drawn over the 3D scene when returned with {image,...}.
  function photoCard({image, x, y, w=430, h=430, rot=0, grow=1, label='', badge='', to, border=16, color='#fffdf7', fit='cover'}) {
    if(grow<=0) return;
    const img = images.get(image);
    if(!img) throw Error('Unknown photo asset: ' + image);
    const foot = label ? 58 : border;
    const cw = w + border*2, ch = h + border + foot;
    ctx.save();
    ctx.lineCap='round';
    if(to) {
      const from = [x, y + (to[1]>y ? ch/2 : -ch/2)];
      const end = [from[0]+(to[0]-from[0])*grow, from[1]+(to[1]-from[1])*grow];
      arrow(from, end);
    }
    ctx.translate(x, y); ctx.rotate(rot); ctx.scale(grow, grow);
    ctx.fillStyle='rgba(20,19,28,0.38)';
    ctx.beginPath(); ctx.roundRect(-cw/2+12, -ch/2+16, cw, ch, 22); ctx.fill();
    ctx.fillStyle=color; ctx.strokeStyle='#14131c'; ctx.lineWidth=11;
    ctx.beginPath(); ctx.roundRect(-cw/2, -ch/2, cw, ch, 20); ctx.fill(); ctx.stroke();
    const px = -w/2, py = -ch/2 + border;
    ctx.save();
    ctx.beginPath(); ctx.roundRect(px, py, w, h, 10); ctx.clip();
    const ir = img.naturalWidth / img.naturalHeight, br = w / h;
    let sx=0, sy=0, sw=img.naturalWidth, sh=img.naturalHeight;
    if(fit==='cover') {
      if(ir > br) { sw = img.naturalHeight * br; sx = (img.naturalWidth - sw)/2; }
      else { sh = img.naturalWidth / br; sy = (img.naturalHeight - sh)/2; }
      ctx.drawImage(img, sx, sy, sw, sh, px, py, w, h);
    } else {
      ctx.fillStyle='#14131c'; ctx.fillRect(px, py, w, h);
      const scale = Math.min(w/img.naturalWidth, h/img.naturalHeight);
      const dw = img.naturalWidth*scale, dh = img.naturalHeight*scale;
      ctx.drawImage(img, px+(w-dw)/2, py+(h-dh)/2, dw, dh);
    }
    ctx.restore();
    ctx.strokeStyle='#14131c'; ctx.lineWidth=6;
    ctx.beginPath(); ctx.roundRect(px, py, w, h, 10); ctx.stroke();
    if(label) {
      ctx.font='900 32px '+round; ctx.fillStyle='#14131c'; ctx.textAlign='center';
      ctx.fillText(label, 0, ch/2 - 18, cw - 30);
    }
    if(badge) {
      ctx.font='900 28px '+round;
      const bw = Math.min(cw - 24, ctx.measureText(badge).width + 36), bh = 46;
      ctx.fillStyle='#ffc21a'; ctx.strokeStyle='#14131c'; ctx.lineWidth=7;
      ctx.beginPath(); ctx.roundRect(-cw/2+16, -ch/2-22, bw, bh, 12); ctx.fill(); ctx.stroke();
      ctx.fillStyle='#14131c'; ctx.textAlign='center';
      ctx.fillText(badge, -cw/2+16+bw/2, -ch/2+11, bw-16);
    }
    ctx.restore();
  }
  // Big yellow part name with an arrow to the part. Scenes return these from draw.
  function tag(item) {
    if(item && item.image) return photoCard(item);
    const {text, x, y, to, size=112, grow=1, color='#ffc21a'} = item;
    if(grow<=0) return;
    ctx.save();
    ctx.lineCap='round';
    if(to) {
      const lines=text.split('\n').length, from=[x, y+(to[1]>y ? size*(lines-.45) : -size*1.05)];
      const end=[from[0]+(to[0]-from[0])*grow, from[1]+(to[1]-from[1])*grow];
      arrow(from, end);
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
