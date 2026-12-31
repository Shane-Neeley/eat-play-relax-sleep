// A chestnut on a turntable. The exposed rind is exaggerated for legibility.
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
  label('C H E S T N U T',37,370,true).position.y=7.52;

  const legs=[];
  for (let j=0;j<2;j++){
    const name=label(j?'skin':'shell',54,170,true);
    const here=j?[-2.78,4.61,7]:[2.6,4.55,7];
    name.position.set(...here);
    const a=j?pi:0,b=j?.52:.68;
    const p=hull(a,b,j?.872:.951);
    const endpoint=new T.Vector3(...p.slice(0,3));
    const bar=mesh(scene,new T.CylinderGeometry(.022,.022,1,8),cream);
    const pin=mesh(scene,new T.SphereGeometry(.078,12,8),cream);
    legs.push(on=>{
      name.visible=bar.visible=pin.visible=on;
      if(!on)return;
      pin.position.copy(nut.localToWorld(endpoint.clone()));
      pin.position.z=7;
      const end=new T.Vector3(here[0],here[1]-.36,7);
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
  const shards=Array.from({length:13},(_,i)=>mesh(nut,new T.DodecahedronGeometry(.23),i%3?rind:skin));
  return function draw(step,p,t){
    const second=p*plan.beats[step].seconds;
    const f=(a,b)=>ease(second,a,b);
    let title=0,open=0,angle=0,damp=0,burn=0,pressure=0,pop=0,cut=0,curl=0,first=0,next=0,blow=0;
    switch(step){
      case 0:
        first=next=1;
        curl=.25*f(2.25,3.5)*(1-f(3.64,4.49));
        angle=-.47+.75*p;
        break;
      case 1:
        title=second<2.3?1:2;
        first=next=1-f(.1,.76);
        open=f(1.29,2.81);
        damp=f(2.32,3.17);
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
        first=1;next=f(2.19,2.61);curl=.92*f(3.42,4.77);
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
    renderer.render(scene,camera);
  };
}
