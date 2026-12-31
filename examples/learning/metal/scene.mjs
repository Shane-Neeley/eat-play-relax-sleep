// A tabletop slice of pasture. Distances, field lines and waveforms are schematic.
export function create(T, renderer, plan) {
  const scene = new T.Scene();
  const camera = new T.OrthographicCamera(-5, 5, 80/9, -80/9, .1, 80);
  scene.add(camera);
  const pi = Math.PI, {sin, cos} = Math;
  const ease = (p,a,b) => T.MathUtils.smoothstep(p,a,b);
  let seed = 23;
  const random = () => (seed = 16807 * seed % 2147483647) / 2147483647;
  const ink = 0x1b273a, cream = 0xfff3d7, steel = 0xbfcfdb, orange = 0xff6530;
  const mint = 0x57fff1, yellow = 0xffcd34;
  function put(parent, obj, x=0, y=0, z=0) {
    obj.position.set(x,y,z);
    parent.add(obj);
    return obj;
  }
  const group = (...args) => put(args[0],new T.Group(),...args.slice(1));
  const cube = new T.BoxGeometry();
  const rock = new T.DodecahedronGeometry();
  const materials = new Map();
  function mesh(root, geo, c, x,y,z) {
    if (!materials.has(c)) materials.set(c, [mint, yellow, 0xff6787].includes(c)
      ? new T.MeshBasicMaterial({color:c})
      : new T.MeshStandardMaterial({color:c, roughness:.44, metalness:c === steel ? .13 : .08}));
    return put(root, new T.Mesh(geo,materials.get(c)), x,y,z);
  }
  function box(root,c,x,y,z,w,h,d,geo=cube) {
    const m=mesh(root,geo,c,x,y,z);
    m.scale.set(w,h,d);
    return m;
  }
  function rod(root,c,x,y,z,r,h,rz=0,tip=r) {
    const m=mesh(root,new T.CylinderGeometry(r,tip,h,16),c,x,y,z);
    m.rotation.z=rz;
    return m;
  }
  function hoop(root,c,x,y,z,r,t,angle=pi/2,arc=pi*2) {
    const m=mesh(root,new T.TorusGeometry(r,t,9,48,arc),c,x,y,z);
    m.rotation.x=angle;
    return m;
  }
  function line(root,c,points,r) {
    const curve = new T.CatmullRomCurve3(points.map(v=>new T.Vector3(...v)));
    return mesh(root,new T.TubeGeometry(curve,48,r,6,false),c,0,0,0);
  }
  function texture(w,h,paint) {
    const canvas=document.createElement('canvas');
    canvas.width=w; canvas.height=h;
    paint(canvas.getContext('2d'),w,h);
    const t=new T.CanvasTexture(canvas);
    t.colorSpace=T.SRGBColorSpace;
    return t;
  }
  const sky=texture(8,256,(ctx,w,h)=>{
    const g=ctx.createLinearGradient(0,0,0,h);
    g.addColorStop(0,'#07192d');g.addColorStop(.47,'#255368');g.addColorStop(.75,'#0b1c32');
    ctx.fillStyle=g;ctx.fillRect(0,0,w,h);
  });
  scene.background=sky;
  scene.add(new T.HemisphereLight(0xfff8ed,0xddbeb2,1.65));
  put(scene,new T.DirectionalLight(0xffe3b8,2.65),-4,8,4);
  put(scene,new T.DirectionalLight(0xa7edff,2.6),4,4,-4);

  const labels=[
    'A lost ring','The probe','The magnet','Induction balance','The search coil',
    'Mixed signals','Multiple frequencies','Gold or aluminum?','NASA EMIT','What did we find?', 'Iron meteorite'
  ].map((title,i)=>{
    const map=texture(1080,230,(ctx,w)=>{
      ctx.textAlign='center';ctx.fillStyle='#8de2d1';ctx.font='bold 39px monospace';
      ctx.fillText(i===3?'B E L L   /   1 8 8 1':i===8?'I S S   /   S U R F A C E':i>8?'I M A G I N E':'M E T A L   /   '+String(i+1).padStart(2,'0'),w/2,61);
      ctx.fillStyle='#fff2d0';ctx.font='bold 88px Georgia, serif';
      ctx.fillText(title,w/2,168,914);
    });
    return put(camera,new T.Mesh(new T.PlaneGeometry(10,230/108),
      new T.MeshBasicMaterial({map,transparent:true,depthTest:false})),0,6.86,-2);
  });

  const land=group(scene);
  for(const [c,y,h] of [[0x75ae54,-.12,.24],[0x724136,-.72,.96],[0x97543f,-1.66,.92],
    [0xb76a47,-2.41,.58],[ink,-2.84,.28],[0xc18549,-3.02,.08]]) {
    box(land,c,0,y,0,7.4,h,3.2);
  }
  // Strata, rootlets, gravel and low-poly tufts on the cut face.
  for(let i=0;i<85;i++){
    const x=random()*7.2-3.6, y=-.29-random()*2.3;
    box(land,[0x693635,0xc17e52,0x8d4937][i%3],x,y,1.59,
      .045+random()*.14,.04+random()*.07,.04,rock).rotation.z=random();
  }
  for(let i=0;i<12;i++){
    const x=random()*6.9-3.45;
    line(land,0xd2965b,[[x,-.14,1.62],[x+.09,-.38,1.63],[x-.03,-.52-random()*.2,1.63]],.015);
    for(let j=0;j<4;j++)
      rod(land,[0x619346,0xabce55][j%2],x,.13,random()*1.6-1.4,0,.28+random()*.5,random()-.5,.09);
  }
  for (const x of [-3.1,2.95]) {
    for(let i=0;i<4;i++){
      box(land,0x65887f,x+random()-.5,.08,-.7+random(),.3,.16+random()*.28,.27,rock);
    }
  }
  const ring=group(land,1,-1.32,1.86);
  hoop(ring,0xffa800,0,0,0,.465,.114,0);
  hoop(ring,yellow,0,0,.096,.47,.027,0);
  box(ring,0xffb427,0,.49,0,.41,.14,.31);
  mesh(ring,new T.OctahedronGeometry(.228),0xaffbff,0,.66,0);
  const glint=group(ring,.08,.72,.16);
  for (let j=0;j<2;j++) box(glint,cream,0,0,0,.054,.74,.04,rock).rotation.z=j*pi/2;
  const probe=group(land);
  rod(probe,steel,0,1.8,0,.072,3.6);
  rod(probe,steel,0,-.12,0,.072,.24,0,0);
  rod(probe,0xbc5a2e,0,3.72,0,.18,1.68,pi/2);
  rod(probe,ink,0,3.47,0,.139,.42);
  const nail=group(land);
  nail.scale.set(1.47,1.04,1.47);
  rod(nail,steel,0,0,0,.083,.94);
  rod(nail,steel,0,.49,0,.21,.088);
  rod(nail,steel,0,-.6,0,.083,.28,0,0);
  const magnet=group(land);
  hoop(magnet,0xeb3139,0,1.52,0,.78,.308,0,pi);
  for (const x of [-.78,.78]) {
    rod(magnet,0xeb3139,x,.95,0,.307,1.15);
    rod(magnet,steel,x,.2,0,.308,.4);
  }
  const balance=group(land,0,.6,.69);
  box(balance,0xac5124,0,.55,0,5.8,.21,1.47);
  for (const x of [-1.33,1.33]) {
    rod(balance,0x743720,x,.25,0,1.23,.49);
    for(let k=0;k<6;k++) hoop(balance,0xe28945,x,.066*k,0,1.24,.035);
    rod(balance,0xdca449,x,.78,0,.144,.27);
  }
  line(balance,ink,[[-1.3,.9,0],[-1.85,2,0],[-.5,2.72,0],[.48,1.87,0]],.055);
  line(balance,ink,[[1.3,.9,0],[2.1,1.4,0],[1.76,2.7,0],[.48,2.1,0]],.055);
  const receiver=group(balance,.38,2.38,.09);
  receiver.rotation.z=-.67;
  rod(receiver,ink,0,0,0,.28,1.65);
  rod(receiver,0xca8738,0,.59,0,.54,.55,0,.28);
  rod(receiver,ink,0,.92,0,.61,.19);
  const buzz=[.77,1.01,1.25].map(r=>hoop(receiver,yellow,0,.86,0,r,.04,0,pi*.58));
  buzz.forEach(m=>m.rotation.z=.66);

  const detector=group(land);
  hoop(detector,ink,0,0,0,1.46,.155);
  hoop(detector,orange,0,.114,0,1.46,.065);
  hoop(detector,ink,0,0,0,.71,.1);
  for(let i=0;i<3;i++) box(detector,ink,0,0,0,2.84,.15,.14).rotation.y=i*pi/3;
  const handle=group(detector);
  handle.scale.setScalar(.91);
  handle.rotation.z=.53;
  rod(handle,steel,0,2,0,.1,4);
  rod(handle,ink,0,1,0,.14,2);
  rod(handle,ink,0,4.11,0,.2,1.45);
  for(const y of [.36,1.92,3.55]) rod(handle,orange,0,y,0,.17,.2);
  box(handle,orange,0,3.39,.21,1.32,.91,.45);
  box(handle,ink,0,3.39,.455,1.1,.68,.06);
  const bars=Array.from({length:7},(_,i)=>box(handle,mint,(i-3)*.137,3.4,.51,.085,.44,.04));

  const fields=[mint,yellow,0xff6787].map((c,k)=>{
    const pulse=group(detector);
    for(const side of [-1,1]){
      const loop=hoop(pulse,c,side*(1.03+.2*k),-.65,1.56,1,.024,0);
      loop.scale.set(1+.18*k,1.36+.24*k,1);
      loop.rotation.z=side*-.23;
    }
    return pulse;
  });
  const echoes=[0,1,2].map(i=>hoop(land,[yellow,mint,0xff6787][i],0,0,2.19,.5,.032,0));
  const ore=group(land);
  for(let i=0;i<13;i++)
    box(ore,0x49394a,-2.75+random(),-1.82+.68*random(),1.67,.28,.17,.19,rock).rotation.z=i;
  const tab=group(land,-1.37,-1.27,1.95);
  for(const y of [-.29,.29]) hoop(tab,steel,0,y,0,.326,.1,0);
  box(tab,steel,0,0,0,.81,.23,.14);
  tab.rotation.z=-.41;
  const hole=rod(land,0x381f23,-1.32,.01,.77,.81,.045);

  // Flatten the front of an irregular iron, exposing a polished face.
  const iron=group(land);
  const lump=new T.IcosahedronGeometry(1,11);
  const vertices=lump.attributes.position;
  for (let i=0;i<vertices.count;i++){
    const x=vertices.getX(i),y=vertices.getY(i),z=vertices.getZ(i);
    const r=1+.09*sin(x*6+y)*cos(z*3)+.066*sin(y*6+z)*sin(x*2)+.036*cos(x*14-z*11)*sin(13*y);
    vertices.setXYZ(i,x*r*1.13,y*r*.85,Math.min(z*r,.61));
  }
  lump.computeVertexNormals();
  const dark=new T.MeshStandardMaterial({color:0x37313b,roughness:.61,metalness:.26,flatShading:true});
  const gleam=new T.MeshStandardMaterial({color:0xd1e3ed,roughness:.3,metalness:.12});
  for(let i=0;i<vertices.count;i+=3){
    const polished=[0,1,2].every(j=>vertices.getZ(i+j)>.609);
    const previous=lump.groups.at(-1);
    if(previous && previous.materialIndex===Number(polished)) previous.count+=3;
    else lump.addGroup(i,3,Number(polished));
  }
  iron.add(new T.Mesh(lump,[dark,gleam]));
  for(let j=0;j<22;j++){
    const a=j*2.4;
    const s=rod(iron,0x1c2029,.93*cos(a),.7*sin(a),.48,.048+random()*.065,.03);
    s.rotation.x=pi/2;
    s.scale.z=.62;
  }
  // A simplified etched cross-hatch on the exposed metal.
  for (let j=0;j<16;j++){
    const x=.8*random()-.4,y=.6*random()-.3;
    box(iron,0x8497a2,x,y,.617,.3+random()*.47,.02,.009).rotation.z=[.58,-.57,1.63][j%3];
  }

  const space=group(scene,0,.03,0);
  const stars=[];
  for(let j=0;j<200;j++)stars.push(9*random()-4.5,8.7*random()-4.3,-5);
  const dust=new T.BufferGeometry();
  dust.setAttribute("position",new T.Float32BufferAttribute(stars,3));
  space.add(new T.Points(dust,new T.PointsMaterial({size:2,color:0xbbddff})));
  const earth=group(space,0,-1,0);
  const geo=new T.IcosahedronGeometry(3.25,14);
  const pos=geo.attributes.position,colors=[];
  for(let i=0;i<pos.count;i+=3){
    const x=pos.getX(i),y=pos.getY(i),z=pos.getZ(i);
    const h=sin(x*2.3)+cos(y*2+z*.8)+sin(2*z+x)+.31*sin(7*x-5*y);
    const c=new T.Color(Math.abs(y)>3?cream:h>.97?0xaf9e4e:h>.07?0x56896a:0x176197);
    for(let j=0;j<3;j++) colors.push(c.r,c.g,c.b);
  }
  geo.setAttribute('color',new T.Float32BufferAttribute(colors,3));
  earth.add(new T.Mesh(geo,new T.MeshStandardMaterial({vertexColors:true,flatShading:true})));
  const sat=group(space,0,3.54,0);
  box(sat,cream,0,0,0,1.11,.81,.71);
  rod(sat,0xe59d3e,0,-.55,0,.31,.42);
  for(const s of [-1,1]){
    rod(sat,steel,1.71*s,0,0,.11,2.66,pi/2);
    for(const x of [1.4,2.37]){
      box(sat,0xe0ae61,s*x,0,0,.79,1.71,.1);
      for(let j=0;j<6;j++)box(sat,0x264289,s*x,-.68+.27*j,.08,.71,.21,.05);
    }
    rod(sat,cream,s*.76,0,0,.24,1.15);
    rod(sat,steel,s*.76,.46,0,.25,.11);
  }
  const scan=put(space,new T.Mesh(new T.ConeGeometry(1,1.6,28,1,true),
    new T.MeshBasicMaterial({color:mint,transparent:true,opacity:.28,side:T.DoubleSide})),0,2.44,0);
  return function draw(step,p,t) {
    const orbit=step===8;
    labels.forEach((m,i)=>m.visible=i===(step===9 && p>.29?10:step));
    land.visible=!orbit;
    space.visible=orbit;
    camera.position.set(0,-1.46,23);
    camera.lookAt(0,-1.46,0);
    land.rotation.set(.26+.052*cos(.53*t),-.25+.22*sin(.57*t),0);
    const intro=step===0?1-ease(p,.16,.72):0;
    const departure=step===7?ease(p,.89,1):0;
    const reentry=step===9?1-ease(p,0,.12):0;
    land.scale.setScalar(1-.83*(departure+reentry));
    space.scale.setScalar(.17+.83*ease(p,0,.12)*(1-ease(p,.9,1)));
    probe.visible=step===1;
    probe.position.set(-2.5+1.19*(ease(p,.26,.38)+ease(p,.59,.71)),1.09-2.94*sin(3*pi*p)**2,1.79);
    magnet.visible=step===2;
    const lift=ease(p,.32,.61);
    magnet.position.set(-1.18+2.06*ease(p,.58,.93),.21+1.45*lift,1.48);
    nail.visible=[2,5,6].includes(step);
    nail.position.set(step===2?magnet.position.x-.78:-1.44,-.86+2*lift*(step===2),1.81);
    nail.rotation.z=.72*(step===2?1-lift:1);
    balance.visible=step===3;
    balance.position.x=.63*sin(t*1.4);
    buzz.forEach((m,i)=>m.visible=p>.41 && sin(10*t-i)>-.83);
    detector.visible=step>=4 && step<=7;
    // Play the very same tone over the ring and the pull tab, in that order.
    const comparison=1-2.37*ease(p,.25,.48);
    detector.position.set(step===7?comparison:.07+1.34*sin(1.85*t),.45+.06*cos(2*t),.45);
    fields.forEach((m,i)=>{
      m.visible=!i||step===6;
      m.scale.setScalar(.86+.11*sin(t*(5+3*i)));
    });
    bars.forEach((m,i)=>m.scale.y=.58+.42*sin(9*t+i));
    ore.visible=step===5||step===6;
    tab.visible=step===7;
    echoes.forEach((m,i)=>{
      m.visible=step>=3 && step<=7 && (i===0||step>4&&i===1||step===5&&i===2);
      if(step===7) m.visible=(i===0 && p<.26)||(i===1 && p>.47);
      m.position.set([1,-1.4,-2.22][i],[-1.32,-1.19,-1.61][i],2.19);
      m.scale.setScalar(.86+.57*((t*1.75+i*.17)%1));
    });
    earth.rotation.y=t*.28;
    sat.rotation.z=.06*sin(t);
    scan.scale.x=.92+.24*sin(t*4);
    hole.visible=step===9;
    const rise=step===9?ease(p,.19,.65):0;
    iron.visible=step===9;
    iron.position.set(-1.32+1.1*rise,-1.22+3.68*rise,1.9);
    iron.scale.setScalar(.52+1.09*rise);
    iron.rotation.set(-.15,.42+2*pi*rise+.24*sin(t*2),-.43);
    ring.scale.setScalar(1+1.86*intro);
    ring.position.set(1-intro,-1.32+3.53*intro,1.86);
    ring.rotation.y=.29*sin(t*2)+intro*2*pi;
    glint.scale.setScalar(.53+.45*cos(t*5));
    glint.rotation.z=t;
    renderer.render(scene,camera);
  };
}
