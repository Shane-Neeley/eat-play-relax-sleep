// A chestnut on a turntable. The exposed rind is exaggerated for legibility.
import {person, POSES, blend, doubleTake, follow, framing} from './stage.mjs';

// The action was blocked to one read, in seconds. Any other read is mapped onto
// these words, so a new narrator doesn't leave the burst behind.
// score.py keeps the same table for the sound effects.
const BLOCKING=[
  [4.5,[['peeling',0,2.96]]],
  [5.7667,[['whole',0,1.52],["it's",0,2.22],['where',0,3.62]]],
  [7.3,[['steam',0,2.713],['pressure',0,3.613],['burst',0,5.833,.52]]],
  [8.1,[['rewind',0,.753],['before',0,1.873],['cut',0,3.453],['thin',0,5.333]]],
  [5.3,[['same',0,.533],['follow',0,1.673],['now',0,2.573]]],
  [5.3,[['one',0,.433],['second',0,2.273],['easier',0,3.533]]],
];
export function create(T, renderer, plan) {
  const {sin,cos,PI:pi} = Math;
  const ease=(f,a,b)=>T.MathUtils.smoothstep(f,a,b);
  const scene=new T.Scene();
  const camera=new T.OrthographicCamera(-5,5,80/9,-80/9,.1,80);
  camera.position.z=24;
  let seed=1941;
  const rand=()=> (seed=seed*16807%2147483647)/2147483647;
  function add(parent,item,x=0,y=0,z=0){
    item.position.set(x,y,z);
    parent.add(item);
    return item;
  }
  const group=(parent,...xyz)=>add(parent,new T.Group(),...xyz);
  function paint(w,h,draw){
    const canvas=document.createElement('canvas');
    canvas.width=w;canvas.height=h;
    draw(canvas.getContext('2d'),w,h);
    const tx=new T.CanvasTexture(canvas);
    tx.colorSpace=T.SRGBColorSpace;
    return tx;
  }
  const surface=(color,props={})=>new T.MeshStandardMaterial({color,side:T.DoubleSide,...props});
  const flat=(color)=>new T.MeshBasicMaterial({color,side:T.DoubleSide});
  const mesh=(parent,geo,mat,...xyz)=>add(parent,new T.Mesh(geo,mat),...xyz);
  const aqua=flat(0x79f9fb),cream=flat(0xffefc0),heat=flat(0xff6a43);
  scene.background=paint(540,960,(c,w,h)=>{
    const g=c.createRadialGradient(w/2,397,5,w/2,399,405);
    g.addColorStop(0,'#28655f');g.addColorStop(.62,'#173e43');g.addColorStop(1,'#0c202d');
    c.fillStyle=g;c.fillRect(0,0,w,h);
    c.fillStyle='#fffee613';
    for(let i=0;i<17000;i++)c.fillRect(rand()*w,rand()*h,1,1);
  });
  scene.add(new T.HemisphereLight(0xfff2dd,0xffcbad,1.34));
  add(scene,new T.DirectionalLight(0xffead3,2.06),-5,7,5);
  add(scene,new T.DirectionalLight(0xffbd76,3.4),3,5,-5);
  add(scene,new T.PointLight(0xbafaff,39),-4,3,7);
  const nut=group(scene,0,1.09);
  const left=group(nut), right=group(nut), whole=group(nut);
  const shellMap=paint(2048,768,(c,w,h)=>{
    const g=c.createLinearGradient(0,0,0,h);
    for(const [stop,color] of [[0,'#d98942'],[.27,'#ab4d21'],[.54,'#813417'],[.79,'#4d1f19'],[1,'#2a0e0a']])
      g.addColorStop(stop,color);
    c.fillStyle=g;c.fillRect(0,0,w,h);
    for(let i=0;i<2100;i++){
      const x=rand()*w,y=rand()*h*.8,d=rand()*h*.8;
      c.strokeStyle=['#ffd2783b','#ffa75d36','#330d0930'][i%3];
      c.lineWidth=rand()*3.6;c.beginPath();c.moveTo(x,y);
      c.quadraticCurveTo(x+7*rand(),y+d*.55,x+12*rand()-5,y+d);c.stroke();
    }
    c.fillStyle='#c58a50';c.fillRect(0,h*.79,w,h*.21);
    for(let i=0;i<9800;i++){
      c.fillStyle=i%2?'#f5cf836c':'#583c3066';c.fillRect(rand()*w,h*(.79+.21*rand()),3+rand()*5,3);
    }
  });
  const shell=surface(0xffffff,{map:shellMap,roughness:.29,bumpMap:shellMap,bumpScale:.08});
  const rind=surface(0x6b3018),skin=surface(0xf48638),edge=surface(0xffcf79);
  const flesh=surface(0xffffff,{map:paint(768,768,(c,w,h)=>{
    c.fillStyle='#fbc75b';c.fillRect(0,0,w,h);
    for(let i=0;i<13000;i++){
      c.fillStyle=i%2?'#ab67252e':'#fffce544';c.fillRect(rand()*w,rand()*h,2+rand()*4,3);
    }
    c.lineCap='round';
    for(const [stroke,width] of [['#ffe28f',34],['#b36931',14]]){
      c.strokeStyle=stroke;c.lineWidth=width;c.beginPath();c.moveTo(381,-10);
      c.bezierCurveTo(280,142,462,187,365,330);c.moveTo(410,780);
      c.bezierCurveTo(342,576,535,620,411,439);c.stroke();
    }
  })});

  // Parametric surface with independent texture coordinates, also used for the
  // section planes and curling triangular flaps. Retain buffers between frames.
  function patch(parent,material,n,m,sample){
    const geo=new T.PlaneGeometry(1,1,n,m);
    const item=mesh(parent,geo,material);
    item.frustumCulled=false;
    const {position,uv}=geo.attributes;
    function update(amount){
      let i=0;
      for(let j=0;j<=m;j++)for(let k=0;k<=n;k++){
        const s=k/n,t=j/m;
        const [x,y,z,u=s,v=t]=sample(s,t,amount);
        position.setXYZ(i,x,y,z);uv.setXY(i,u,v);i++;
      }
      position.needsUpdate=uv.needsUpdate=true;
      geo.computeVertexNormals();
    }
    update(0);
    return update;
  }
  // Zero longitude runs from the tip down the centre of the X.
  const center=.14, span=.435;
  function hull(a,b,r=1){
    const v=sin(b);
    const w=3.84*cos(b)*(1-.23*v-.12*ease(v,.25,1))*(1+.018*cos(5*a));
    const y=3.24*v+.48*ease(v,.86,1)-.21;
    return [r*w*sin(a),r*y,r*w*cos(a)*.87,.5+a/(2*pi),.5+b/pi];
  }
  const plug=[group(nut),group(nut)];
  function outside(parent,lo,hi,min=-pi/2,max=pi/2){
    patch(parent,shell,Math.ceil(Math.abs(hi-lo)*21),Math.ceil((max-min)*21),
      (s,t)=>hull(lo+s*(hi-lo),min+t*(max-min)));
  }
  // Both hemispheres are closed on the cut plane. The two plugs interrupt
  // just the shell and the inner skin, leaving the kernel intact.
  for(const side of [-1,1]){
    const half=side<0?left:right;
    outside(half,side*span,side*pi);
    outside(half,0,side*span,-pi/2,center-span);
    outside(half,0,side*span,center+span,pi/2);
    if(side<0)outside(half,0,-span,center-span,center+span);
    else {
      outside(half,0,span,center-span,center-.081);
      outside(half,0,span,center+.081,center+span);
      outside(plug[0],0,span,center-.081,center+.081);
    }
    for(const [index,mat,inner,outer] of [[0,rind,.899,1],[1,skin,.846,.899]]){
      const band=(parent,a,b)=>patch(parent,mat,1,Math.ceil((b-a)*30),
        (s,t)=>hull(side===1?0:pi,a+t*(b-a),inner+(outer-inner)*s));
      if(side===1){
        band(right,-pi/2,center-.081);band(right,center+.081,pi/2);
        band(plug[index],center-.081,center+.081);
      } else band(right,-pi/2,pi/2);
    }
  }
  patch(right,flesh,32,96,(s,t)=>{
    const b=(t-.5)*pi;
    const [,y,z]=hull(s<.5?pi:0,b,.846);
    return [.007,y,z*Math.abs(2*s-1),s,t];
  });
  for(let i=0;i<20;i++){
    const a=rand()*pi*2;
    const tuft=mesh(nut,new T.ConeGeometry(.033,.25+.29*rand(),6),
      i%2?rind:edge,.12*cos(a),3.62,.12*sin(a));
    tuft.rotation.z=.35*sin(a);
  }

  // The full exterior uses a separate gridded square of flaps. It shares the
  // hull and texture with the section halves and replaces them in front view.
  outside(whole,-pi,-span);
  outside(whole,span,pi);
  outside(whole,-span,span,-pi/2,center-span);
  outside(whole,-span,span,center+span,pi/2);
  patch(whole,flesh,36,36,(s,t)=>{
    const p=hull(1.4*s-.7,center+1.4*t-.7,.881);
    p[3]=.05+s*.38;
    return p;
  });
  const flaps=[];
  for(let i=0;i<4;i++){
    const a=i*pi/2;
    function fold(s,t,lift,back=0){
      const k=t*t*lift;
      const u=span*(1-t+1.57*k),v=span*(2*s-1)*(1-t);
      const p=hull(u*cos(a)-v*sin(a),center+u*sin(a)+v*cos(a));
      p[2]+=k*1.72-back*.075*cos(lift*t*pi);
      return p;
    }
    flaps.push(patch(whole,shell,24,24,fold));
    flaps.push(patch(whole,edge,24,24,(s,t,l)=>fold(s,t,l,1)));
    for(const side of [0,1])
      flaps.push(patch(whole,edge,1,24,(s,t,l)=>fold(side,t,l,s)));
  }
  function tube(parent,mat,path,r){
    const spline=new T.CatmullRomCurve3(path.map(p=>new T.Vector3(...p.slice(0,3))));
    return mesh(parent,new T.TubeGeometry(spline,32,r,8,false),mat);
  }
  const cuts=[-1,1].map(sign=>{
    const path=Array.from({length:27},(_,i)=>{
      const t=span*(i/13-1);return hull(sign*t,center+t,1.006);
    });
    return [tube(whole,rind,path,.133),tube(whole,cream,path.map(([x,y,z])=>[x,y,z+.076]),.085)];
  });
  function label(text,size=84,width=920,small=false) {
    const map=paint(width,124,(c,w)=>{
      c.font='bold '+size+(small?'px Arial,sans-serif':'px Georgia,serif');
      c.textAlign='center'; c.fillStyle=small?'#94ecdb':'#fff1c6';c.fillText(text,w/2,90,w-12);
    });
    return mesh(scene,new T.PlaneGeometry(width/108,124/108),
      new T.MeshBasicMaterial({map,transparent:true,depthTest:false}),0,6.37,9);
  }
  const titles=['Just for peeling?','Uncut','40–60% water','Trapped steam','Rewind','Through both layers',
    'Steam escapes','One slit','Two slits'].map(s=>label(s));
  const header=label('C H E S T N U T',37,370,true);

  const legs=[];
  for (let j=0;j<2;j++){
    const name=label(j?'skin':'shell',54,170,true);
    const here=j?[4.2,.3,7]:[2.6,4.55,7];
    name.position.set(...here);
    const a=0,b=j?-.12:.68;
    const p=hull(a,b,j?.872:.951);
    const endpoint=new T.Vector3(...p.slice(0,3));
    const bar=mesh(scene,new T.CylinderGeometry(.022,.022,1,8),cream);
    const pin=mesh(scene,new T.SphereGeometry(.078,12,8),cream);
    legs.push(on=>{
      name.visible=bar.visible=pin.visible=on;
      if(!on)return;
      pin.position.copy(nut.localToWorld(endpoint.clone()));
      pin.position.z=7;
      const end=new T.Vector3(here[0]-(j?.1:0),here[1]+(j?.5:-.36),7);
      const axis=end.clone().sub(pin.position);
      bar.scale.y=axis.length();
      bar.position.lerpVectors(pin.position,end,.5);
      bar.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),axis.normalize());
    });
  }
  const steam=group(nut);
  const beads=Array.from({length:36},(_,i)=>{
    const b=mesh(steam,new T.SphereGeometry(1,9,7),i%4?aqua:cream);
    return b;
  });
  const tendrils=Array.from({length:3},(_,j)=>{
    const tail=Array.from({length:24},(_,k)=>[.094*sin(k*.37),.091*cos(k*.37),k*.065]);
    return tube(steam,j?cream:aqua,tail,.035);
  });
  const drops=[];
  const blue=surface(0x159fd0,{roughness:.16});
  for(let i=0;i<9;i++){
    const drip=group(nut,-.15,(i%3-1)*1.12,1.25*(Math.floor(i/3)-1));
    mesh(drip,new T.SphereGeometry(.26,18,12),blue);
    mesh(drip,new T.ConeGeometry(.235,.49,18),blue,0,.28);
    mesh(drip,new T.SphereGeometry(.071,10,6),cream,-.21,.06,-.11);
    drops.push(drip);
  }
  const arrows=[];
  for(let i=0;i<7;i++){
    const a=i*2*pi/7;
    const arrow=group(nut,-.37,1.37*sin(a),1.48*cos(a));
    arrow.rotation.x=pi/2-a;
    mesh(arrow,new T.CylinderGeometry(.066,.066,.53,12),heat,0,.27);
    mesh(arrow,new T.ConeGeometry(.188,.33,12),heat,0,.68);
    arrows.push(arrow);
  }
  const radiants=[];
  for(let i=-4;i<=4;i++){
    const wave=tube(scene,i%2?heat:cream,Array.from({length:15},(_,k)=>[.068*sin(.53*k),k*.05,0]),.049);
    wave.position.set(i*.64,-3.52,3);
    radiants.push(wave);
  }
  const beats=plan.beats.map((beat,i)=>follow(beat,BLOCKING[i][1],BLOCKING[i][0]));
  const shards=Array.from({length:13},(_,i)=>mesh(nut,new T.DodecahedronGeometry(.23),i%3?rind:skin));
  // Sam stands on the screen plane, so the nut can grow without losing them.
  const SIZE=2.2, GROUND=-4.35, HIP=.42;
  const sam=person(T,{shirt:0xff6530});
  const figure=group(scene);
  figure.add(sam.root);
  const twine=new T.MeshBasicMaterial({color:0x7cc7ff});
  const string=mesh(scene,new T.CylinderGeometry(.04,.04,1,8),twine);
  const knot=mesh(scene,new T.SphereGeometry(.11,12,8),twine);
  const shadow=mesh(scene,new T.CircleGeometry(1,28),
    new T.MeshBasicMaterial({color:0x04121a,transparent:true,opacity:.6}));
  const chip=mesh(figure,new T.DodecahedronGeometry(.075),rind);
  const shots=[
    [[0,0,0,0,1]],
    [[0,0,0,0,1]],
    [[0,0,0,0,1],[3.6,.3,.35,0,1.14,2.1],[5.82,0,0,0,1,.16]],
    [[0,0,0,0,1],[3.0,1.3,.5,0,1.3,.8]],
    [[0,1.3,.5,0,1.3],[.05,0,0,0,1,.7],[1.62,1.3,.5,0,1.3,.8]],
    [[0,1.3,.5,0,1.3],[.05,-.2,.25,0,1.15,1]],
  ];
  const clamp=v=>Math.max(0,Math.min(1,v));
  // The lower flap tip in nut space. Sam pulls it twice: once with one slit,
  // which does nothing, and once with two.
  function flapTip(lift){
    const v=hull(0,center-span*1.57*lift);
    v[2]+=lift*1.72;
    return new T.Vector3(...v.slice(0,3));
  }
  const curlAt=s=>.92*ease(s,3.42,4.77);
  const LEAP=.93, GRAB=1.35;
  function tugAt(s){
    const first=ease(s,GRAB,GRAB+.1)*(1-ease(s,2.02,2.14))*(.55+.45*sin(27*(s-GRAB)));
    return first+.9*ease(s,3.24,3.4)*(1-ease(s,4.4,4.8));
  }
  // Body pose in stage units. Offsets are from Sam's usual spot.
  function acting(step,s){
    const {starts,seconds,caption}=plan.beats[step];
    const said=i=>beats[step](starts?starts[i]:seconds*i/caption.split(' ').length);
    const go=(i,d=.22,wait=0)=>ease(s,said(i)+wait,said(i)+wait+d);
    const up=[-.75,-.8], camera=[.1,-.02];
    const watch={...POSES.rest,turn:-.55,look:up,brow:.1,mouth:0};
    const wary={...watch,x:.42,lean:-.12,turn:-.6,brow:.5,mouth:-.35,left:[.07,.58,.17],right:[-.07,.55,.17]};
    if(step===0){
      const inspect={...POSES.think,turn:-.55,look:up};
      return blend(inspect,{...POSES.shrug,look:camera},go(9,.18));
    }
    if(step===1){
      const lean={...watch,lean:.2,look:[-.6,-.9],brow:.8,mouth:-.1,left:[.16,.42,.2],right:[-.16,.42,.2]};
      const puzzled={...POSES.think,turn:-.45,look:[-.6,-.7],tilt:-.13};
      const v=blend(blend(watch,lean,ease(s,1.35,1.8)),puzzled,go(8));
      return blend(v,{...puzzled,turn:0,look:camera,mouth:-.2},go(12,.18,.35));
    }
    if(step===2){
      const sway=.025*sin(s*9);
      const warm={turn:-1.05,look:[0,.25],mouth:1,brow:.3,left:[.1,.55+sway,.33],right:[-.1,.55-sway,.33]};
      const glance={...warm,look:[.15,-.85],mouth:.4};
      const alarm={...warm,lean:-.2,look:[.15,-.95],mouth:-.9,brow:1,left:[.24,.72,.16],right:[-.24,.72,.16],raise:.05};
      const v=blend(blend(watch,warm,ease(s,.6,1.3)),glance,ease(s,3.75,3.95)*(1-ease(s,4.35,4.55)));
      return blend(v,alarm,doubleTake(s,4.75));
    }
    if(step===3){
      const v=blend({...watch,brow:1,mouth:-.5},wary,ease(s,1.75,2.25));
      v.y=.05*Math.abs(sin(clamp((s-1.75)/.5)*2*pi));
      return v;
    }
    if(step===4){
      const duck={x:.42,turn:-.4,squat:1,look:[0,.9],brow:-1,mouth:-1,left:[.1,.72,.12],right:[-.1,.72,.12]};
      const peek={...duck,squat:.6,look:[-.6,-.75],brow:1,mouth:-.2,left:[.17,.7,.15]};
      const bask={x:.3,turn:-.25,lean:-.1,look:[-.35,-.75],brow:.6,mouth:1,left:[.15,.42,-.1],right:[-.15,.42,-.1],tilt:.05*sin(s*3)};
      return blend(blend(blend(wary,duck,ease(s,.55,.75)),peek,go(5)),bask,go(7,.4));
    }
    // A string from the flap to the ground, so nobody stands in front of the X.
    const ready={...watch,x:.1,mouth:.3,brow:.3};
    const tug=tugAt(s), sway=.03*sin(s*21)*tug;
    const hold={turn:-1.05,look:[0,-.45],brow:.2,mouth:0,left:[.05,.66,.33],right:[-.05,.6,.25],
      leftFoot:[.09,0,.1],rightFoot:[-.09,0,-.1]};
    const heave={...hold,x:.12,lean:-.34-.1*tug,look:[0,-.3],brow:-1,mouth:-1,squat:.35+sway,
      leftFoot:[.09,0,.3],rightFoot:[-.09,0,.08]};
    let on=blend(hold,heave,ease(s,GRAB,GRAB+.12));
    // Defeated look to camera, then a look up as the second slit arrives.
    on=blend(on,{...hold,turn:-.5,look:camera,mouth:-.25},ease(s,1.98,2.12));
    on=blend(on,{...hold,look:[.1,-.75],brow:1},ease(s,2.38,2.5));
    on=blend(on,heave,ease(s,3.2,3.35));
    on=blend(on,{...hold,turn:-.35,look:camera,mouth:1,brow:1},ease(s,4.25,4.45));
    return blend(ready,on,ease(s,LEAP,GRAB-.05));
  }
  function stage(step,s,t){
    const [cx,cy,,zoom]=framing(shots[step],s);
    camera.position.set(cx,cy,24);
    camera.zoom=zoom;
    camera.updateProjectionMatrix();
    for(const [m,y] of [...titles.map(m=>[m,6.37]),[header,7.52]]){
      m.position.set(cx,cy+y/zoom,9);
      m.scale.setScalar(1/zoom);
    }
    // Heat stays under the nut and above the captions at any zoom.
    radiants.forEach((m,i)=>{
      m.position.set(cx+(i-4)*.64/zoom,cy-(3.52+1.7*(zoom-1))/zoom,3);
      m.scale.x=1/zoom;m.scale.y/=zoom;
    });
    let v=acting(step,s);
    if(step)v=blend(acting(step-1,BLOCKING[step-1][0]),v,ease(s,0,.3));
    // One fall, played forward in the burst and backward in the rewind.
    const fall=step===2?clamp((s-5.88)/.72):step===3?1-clamp((s-.72)/.72):0;
    const plop=step===2?clamp((s-6.6)/.3):step===3?1-clamp((s-.42)/.3):0;
    if(fall>0){
      const kick=.035*sin(t*13)*ease(fall,.9,1);
      const flat={turn:-pi/2,look:[.95*ease(plop,.8,1),0],brow:1,mouth:-.4,
        left:[.33,.74,-.03],right:[-.33,.74,-.03],leftFoot:[.08,.62+kick,.36],rightFoot:[-.08,.44-kick,.42]};
      v=blend(v,flat,fall*3);
    }
    const {x,y}=v;
    sam.pose({...v,x:0,y:-HIP,z:0},t);
    const px=3.35+x-.28*fall;
    const hip=(HIP-.31*ease(fall,.55,1))*SIZE+y*SIZE+1.25*sin(pi*fall);
    const world=new T.Vector3(cx+px/zoom,cy+(GROUND+hip)/zoom,8);
    const size=SIZE/zoom, throwing=step===5?clamp((s-LEAP)/(GRAB-LEAP)):0;
    figure.position.copy(world);
    figure.scale.setScalar(size);
    figure.rotation.z=-2.5*pi*fall;
    // In the figure's frame, up is -x while Sam is flat on their back.
    chip.visible=plop>0&&fall>=1;
    chip.position.set(-(.17+1.6*(1-plop)**1.5),.2,0);
    chip.rotation.set(plop*5,1,plop*3);
    shadow.position.set(cx+(px+.35*fall)/zoom,cy+(GROUND+.02)/zoom,7);
    shadow.scale.set((.5+.45*fall)/zoom,.1/zoom,1);
    // The string flies up, catches the flap and stays tied to it.
    string.visible=throwing>0;
    if(throwing>0){
      nut.updateMatrixWorld(true);
      sam.root.updateWorldMatrix(true,true);
      const hand=sam.hand('left',new T.Vector3()), tip=nut.localToWorld(flapTip(curlAt(s)));
      const end=hand.clone().lerp(tip,throwing);
      end.y+=.9*sin(pi*throwing)*(1-throwing);
      const along=end.clone().sub(hand);
      string.position.copy(hand).addScaledVector(along,.5);
      string.scale.set(1,along.length(),1);
      string.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),along.normalize());
      knot.visible=true;knot.position.copy(end);
    } else knot.visible=false;
  }
  return function draw(step,p,t){
    const second=beats[step](p*plan.beats[step].seconds);
    const f=(a,b)=>ease(second,a,b);
    let title=0,open=0,angle=0,damp=0,burn=0,pressure=0,pop=0,cut=0,curl=0,first=0,next=0,blow=0;
    switch(step){
      case 0:
        first=next=1;
        curl=.25*f(2.25,3.5)*(1-f(3.64,4.49));
        angle=-.47+.75*p;
        break;
      case 1:
        title=second<.2?0:second<2.3?1:2;
        first=next=1-f(.02,.4);
        open=f(1.75,3.05);
        damp=f(2.62,3.3);
        angle=.28*(1-open);
        break;
      case 2:
        title=3;open=1;
        damp=1-f(1.27,2.68);
        burn=f(.47,1.69);
        pressure=f(2.81,5.69);
        pop=f(5.833,6.45);
        blow=pop;
        break;
      case 3:
        open=1;title=second<1.94?4:5;
        pop=1-f(.66,1.62);blow=pop;
        pressure=burn=1-f(.72,1.87);
        cut=f(3.22,4.79)+f(5.19,6.2);
        break;
      case 4:
        title=6;open=1;cut=2;
        burn=f(.54,1.2);blow=f(1.21,2.29);
        break;
      case 5:
        title=second<2.19?7:8;
        open=1-f(0,1.22);cut=2*open;
        first=1;next=f(2.19,2.61);curl=curlAt(second);
        angle=-.75*f(1.04,4.95);
        break;
    }
    titles.forEach((titleMesh,i)=>titleMesh.visible=i===title);
    const yaw=angle+open*(1.33+.17*sin(.61*t));
    nut.rotation.set(.11*(1-open),yaw,.32*open+.044*sin(1.2*t),'ZYX');
    nut.position.x=-.4*open+.036*pressure*sin(78*t);
    const zoom=step===3?f(1.84,5.8):step===4?1-f(.18,2.02):0;
    nut.scale.setScalar(1+.031*sin(.65*t)+.04*pressure+.105*zoom);
    // Separate along the cut plane and dolly the free half out of frame.
    const section=open>.002;
    whole.visible=!section;right.visible=section;
    left.visible=section&&open<1;
    left.position.set(-1.79*open,0,-10.8*open*open);
    plug.forEach((piece,i)=>{
      const removed=ease(cut,i,i+1);
      piece.visible=section&&removed<1&&pop<.98;
      piece.position.set(0,1.04*pop,5.38*pop);
      piece.scale.y=1-removed;
      piece.position.y+=.193*removed;
    });
    shards.forEach((piece,i)=>{
      piece.visible=pop>0;
      piece.position.set(-.2+.89*pop*sin(i),.17+pop*(1.26*sin(i*2.4)+.2),3+pop*(2+cos(i*11)));
      piece.scale.set(.47,1.1,.59);
      piece.rotation.set(i+pop*11,7*pop,i);
    });

    if(!section)flaps.forEach(update=>update(curl));
    cuts.forEach((pair,j)=>pair.forEach(m=>{
      m.visible=curl<.04;
      m.geometry.setDrawRange(0, Math.floor((j?next:first)*32)*48);
    }));
    legs.forEach((fn,i)=>fn(step===3&&second>(i?5.29:3.68)));
    drops.forEach((m,i)=>{
      m.visible=damp>.01;
      m.scale.setScalar(damp*(.88+.11*sin(3*t+i)));
    });
    radiants.forEach((m,i)=>{
      m.visible=burn>.01;
      m.scale.y=burn*(.91+.15*cos(i*3+t*6));
      m.rotation.y=5*t+i;
    });
    arrows.forEach((m,i)=>{
      m.visible=pressure>.1&&pop<.1;
      m.scale.setScalar(pressure*(1+.083*sin(t*7+i)));
    });
    steam.visible=burn>.1;
    beads.forEach((m,i)=>{
      const u=(i/36+.51*t)%1;
      const stream=i%3!==0&&blow>.07;
      const spread=1.05*(1-ease(u,.02,.74))+.31*ease(u,.7,1);
      const y=stream ? .18+spread*sin(t*4+i) : 1.22*sin(2.4*i+t)*sin(pi*u);
      const z=stream?-1.2+6.6*u:1.45*cos(i*4+3*t);
      m.position.set(-.23,y,z);
      m.scale.setScalar((.067+.05*sin(pi*u))*burn);
    });
    tendrils.forEach((tail,i)=>{
      tail.visible=blow>.01;
      tail.scale.z=blow;
      tail.position.set(-.24,.19+.23*(i-1),3.53);
      tail.rotation.z=t*4+i;
      tail.rotation.x=-.14*(i-1);
    });
    stage(step,second,t);
    renderer.render(scene,camera);
  };
}
