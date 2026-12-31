/** A studio turntable and a functional cutaway. Distances are diagram units.
 * The two rotors share an axle. The outer plumbing is spread to show flow.
 * Sam logs miles on that axle: footfalls come from the shaft's own angle.
 */
import {person, POSES, blend, framing} from './stage.mjs';
export function create(T, renderer, plan) {
  const scene = new T.Scene();
  const camera = new T.PerspectiveCamera(35.489, 9 / 16, .1, 100);
  camera.position.z = 30;
  const tau = 2 * Math.PI;
  const gold = 0xffcd49, hot = 0xff6625, cold = 0x33dfff;
  const smooth = x => (x = Math.max(0, Math.min(x,1)), x*x*(3-2*x));
  function put(parent,obj,x=0,y=0,z=0) {
    parent.add(obj);
    obj.position.set(x,y,z);
    return obj;
  }
  const group = (parent,...pos) => put(parent,new T.Group(),...pos);
  const metal = (color,m=.46,r=.27) => new T.MeshStandardMaterial({color,metalness:m,roughness:r});
  const glow = color => new T.MeshBasicMaterial({color});
  const mesh = (p,g,m,...pos) => put(p,new T.Mesh(g,m),...pos);
  const cube = new T.BoxGeometry();
  function box(p,m,x,y,z,w,h,d) {
    const a=mesh(p,cube,m,x,y,z);
    a.scale.set(w,h,d);
    return a;
  }
  function cylinder(p,m,x,y,z,r,h,axis="z",segments=36) {
    const a = mesh(p,new T.CylinderGeometry(r,r,h,segments),m,x,y,z);
    if(axis==="z") a.rotation.x = Math.PI/2;
    if(axis==="x") a.rotation.z = Math.PI/2;
    return a;
  }
  function ring(p,m,x,y,z,r,b) {
    return mesh(p,new T.TorusGeometry(r,b,8,52),m,x,y,z);
  }
  function card(p,x,y,z,w,h,paint) {
    const canvas=document.createElement('canvas');
    canvas.width=Math.round(w*150);
    canvas.height=Math.round(h*150);
    const ctx=canvas.getContext('2d');
    paint(ctx,canvas.width,canvas.height);
    const map=new T.CanvasTexture(canvas);
    map.colorSpace=T.SRGBColorSpace;
    const s = put(p,new T.Sprite(new T.SpriteMaterial({map,transparent:true,depthWrite:false})),x,y,z);
    s.scale.set(w,h,1);
    return s;
  }
  function text(p,x,y,z,w,h,title,color='#fff6d9') {
    const s=card(p,x,y,z,w,h,(c,a,b)=>{
      c.fillStyle=color;
      c.strokeStyle='#08112c';
      c.lineWidth=b*.11;
      c.lineJoin='round';
      c.font='900 '+Math.round(b*.81)+'px Arial, sans-serif';
      c.textAlign='center'; c.textBaseline='middle';
      c.strokeText(title,a/2,b*.52,a*.96);
      c.fillText(title,a/2,b*.52,a*.96);
    });
    s.renderOrder=20;
    s.material.depthTest=false;
    return s;
  }
  card(scene,0,0,-10,15,26,(c,w,h)=>{
    const bg=c.createRadialGradient(w*.55,h*.3,0,w*.5,h*.32,w*.93);
    bg.addColorStop(0,'#244c72'); bg.addColorStop(.55,'#0c1b3d'); bg.addColorStop(1,'#040915');
    c.fillStyle=bg;c.fillRect(0,0,w,h);
    c.fillStyle='#638bc848';
    for(let i=0;i<w;i+=75) for(let j=0;j<h;j+=75) c.fillRect(i,j,3,3);
  }).renderOrder=-5;
  scene.add(new T.HemisphereLight(0xffffff,0x8ca2dc,1.75));
  for (const [x,y,z,c,l] of [[-3,8,6,0xfff0cc,3],[5,3,-2,0x7beeff,4],[1,-3,3,0xaaaaff,1.2]]) {
    put(scene,new T.DirectionalLight(c,l),x,y,z);
  }
  const steel=metal(0xb3c9d7), dark=metal(0x151b2c,.1,.6), black=metal(0x080a0d,.04,.75);
  const paint=metal(0xe22134,.28,.18), ruby=metal(0x930f24), glass=metal(0x123353,.45,.13);
  const yellow=glow(gold), white=glow(0xfff4d8);
  const intro=group(scene);
  text(intro,0,7.6,0,8.7,.65,'1 9 9 4    /    S U B A R U','#ffd056');
  text(intro,0,6.1,0,9.4,2.08,'LEGACY');
  text(intro,0,4.86,0,7,.6,'S P O R T   S E D A N');
  text(intro,0,-2.4,0,9,.7,'2.2 L    /    TURBO    /    160 HP','#ffd056');

  // A four-door notchback with a scoop, raised rear wing and six-spoke alloys.
  const car=group(scene), body=group(car);
  cylinder(car,dark,0,-.14,0,4.55,.23,"y",72);
  ring(car,yellow,0,-.04,0,4.48,.026).rotation.x=Math.PI/2;
  cylinder(car,black,0,-.017,0,3.85,.026,"y",54).scale.z=.52;
  function profile(points,depth,z,mat,bevel=.035) {
    const shape=new T.Shape(points.map(([a,b])=>new T.Vector2(a,b)));
    const geo=new T.ExtrudeGeometry(shape,{depth,bevelSegments:2,bevelSize:bevel,bevelThickness:bevel});
    return mesh(body,geo,mat,0,0,z-depth/2);
  }
  profile([[-4,.49],[-4,1.44],[-2.9,1.52],[-1.62,2.32],[-1.2,2.43],
    [.28,2.43],[.72,2.32],[1.91,1.42],[3.74,1.22],[4,1.04],[4,.49]],2.77,0,paint,.085);
  box(body,dark,0,.8,0,8.14,.14,2.99);
  box(body,ruby,0,.49,0,8.09,.28,2.98);
  box(body,black,0,.34,0,8,.07,2.84);
  box(body,glass,1.39,1.99,0,1.43,.052,2.55).rotation.z=-.648;
  box(body,metal(0x497da0),1.392,1.989,-.72,1.42,.062,.19).rotation.z=-.648;
  box(body,metal(0x497da0),1.392,1.989,-.91,1.42,.062,.055).rotation.z=-.648;
  box(body,glass,-2.38,2.037,0,1.36,.045,2.53).rotation.z=.56;
  profile([[1.92,1.48],[2.34,1.57],[2.69,1.57],[2.69,1.33],[1.92,1.33]],1.12,0,paint);
  box(body,black,2.71,1.51,0,.045,.12,1.09);
  box(body,paint,-3.88,1.77,0,.39,.075,2.88);
  box(body,black,4.087,1,0,.04,.25,1.26);
  for (const y of [.93,1,1.07]) box(body,steel,4.115,y,0,.02,.018,1.19);
  const wheels=[];
  for(const side of [-1,1]) {
    const z=side*1.48;
    profile([[-2.55,1.52],[-1.47,2.29],[-.66,2.29],[-.62,1.52]],.03,z,glass);
    profile([[-.44,1.52],[-.49,2.29],[.54,2.29],[1.55,1.52]],.03,z,glass);
    box(body,black,-.54,1.9,z,.14,.82,.078);
    box(body,dark,1.35,1.49,z*1.11,.35,.17,.35);
    box(body,ruby,-3.88,1.65,z*.79,.18,.24,.11);
    box(body,white,4.08,1,z*.681,.06,.23,.72);
    box(body,yellow,4.055,1,z*.96,.12,.23,.15);
    box(body,glow(0xff2520),-4.088,1.18,z*.7,.04,.34,.75);
    for(const x of [-2.02,-.28]) box(body,dark,x,1.28,z,.29,.057,.064);
    for(const x of [-.52,1.48]) box(body,ruby,x,.98,z,.018,.94,.045);
    for(const x of [-2.53,2.53]) {
      cylinder(body,black,x,.65,z,.726,.095);
      const wheel=group(body,x,.65,z*1.026);
      wheels.push(wheel);
      cylinder(wheel,black,0,0,0,.645,.29);
      cylinder(wheel,dark,0,0,side*.161,.443,.033);
      ring(wheel,steel,0,0,side*.185,.432,.043);
      for(let k=0;k<3;k++) box(wheel,steel,0,0,side*.19,.83,.088,.048).rotation.z=k*tau/6;
      cylinder(wheel,steel,0,0,side*.214,.133,.066);
    }
  }
  // Instrument with a green target band and a red overboost sector.
  const gauge=group(scene,2.87,6.68,0);
  cylinder(gauge,dark,0,0,0,1.62,.32);
  ring(gauge,steel,0,0,.16,1.57,.094);
  const dial=b=> (210-b*240)*Math.PI/180;
  const green=glow(0x77ffa3),red=glow(0xff414e);
  for(let i=0;i<=34;i++) {
    const a=dial(i/34);
    box(gauge,i>23?red:i>17?green:white,1.26*Math.cos(a),1.26*Math.sin(a),.21,.23,.073,.06).rotation.z=a;
  }
  const needle=group(gauge,0,0,.29);
  box(needle,yellow,.5,0,0,1.56,.096,.05);
  cylinder(gauge,steel,0,0,.39,.18,.16);
  text(gauge,0,-.71,.4,2,.54,'BOOST');
  const cut=group(scene), bypass=group(cut), flow=[];
  const inlet=-1.57, outlet=2.1, axis=.67;
  function pipe(p,path,color,branch=false) {
    const curve=new T.CatmullRomCurve3(path.map(v=>new T.Vector3(...v)));
    const mat=metal(color,.1,.28);
    mat.transparent=true; mat.opacity=.34; mat.depthWrite=false;
    mesh(p,new T.TubeGeometry(curve,36,branch?.295:.345,16,false),mat);
    const arrow=new T.ConeGeometry(branch?.155:.19,.31,7);
    const m=glow(color);
    const count=Math.round(curve.getLength()/.64);
    for(let i=0;i<count;i++) flow.push({curve,obj:mesh(p,arrow,m),u:i/count,branch});
  }
  pipe(cut,[[inlet,4.2,0],[inlet,-2.72,0]],hot);
  pipe(cut,[[outlet,-2.72,0],[outlet,4.2,0]],cold);
  pipe(bypass,[[inlet,3.21,0],[-3.52,3.21,0],[-4,2.86,0],[-4,-1.55,0],[-3.54,-1.95,0],[inlet,-1.95,0]],gold,true);
  box(cut,steel,.15,4.35,0,5.32,.71,.84);
  box(cut,dark,.15,4.35,.43,5,.58,.035);
  // Depth-tested, so Sam can pass in front of the block.
  text(cut,.15,4.25,1.3,3,.55,'ENGINE').material.depthTest=true;
  text(cut,inlet,3.72,.46,2.6,.46,'EXHAUST','#ff966a');
  text(cut,outlet,3.72,.46,3.45,.46,'BOOSTED AIR','#8df2ff');
  const ends=[text(cut,inlet,-3.12,.5,2.9,.48,'TAILPIPE'),
    text(cut,outlet,-3.12,.5,2.9,.48,'FRESH AIR')];
  text(bypass,-3.36,2.56,.72,2.69,.44,'WASTEGATE','#ffde61');
  const valve=group(bypass,-4,axis,0);
  cylinder(valve,yellow,0,0,0,.38,.092,'y');
  ring(bypass,yellow,-4,axis,0,.5,.035);
  cylinder(bypass,steel,-4,axis,0,.075,.92);
  // The boost line that pushes the gate open. It runs behind the rotors.
  const hose=new T.CatmullRomCurve3([[outlet,2.5,-.3],[1.7,2.16,-1.3],[-1.2,2.12,-1.35],
    [-2.75,1.9,-.8],[-3.2,1.15,0],[-3.96,axis,.1]].map(v=>new T.Vector3(...v)));
  const signal=new T.MeshBasicMaterial({color:cold,transparent:true});
  mesh(bypass,new T.TubeGeometry(hose,60,.062,8,false),signal);
  const pulses=Array.from({length:9},(_,i)=>({u:i/9,obj:mesh(bypass,new T.SphereGeometry(.135,12,8),white)}));
  const spindle=group(cut,0,axis,0);
  cylinder(spindle,steel,.25,0,0,.183,4.9,"x");
  for(const x of [-.25,.73]) cylinder(spindle,yellow,x,0,0,.27,.12,"x");
  const labels=[text(cut,inlet,-.93,1,2.45,.46,'TURBINE','#ff966a'),
    text(cut,.25,.02,.5,1.9,.4,'SHAFT'),
    text(cut,outlet,-.93,1,3.68,.46,'COMPRESSOR','#8df2ff')];
  // Sweep a curved blade surface from the narrow hub to the tip of each impeller.
  for(const [x,side,color] of [[inlet,-1,hot],[outlet,1,cold]]) {
    const rotor=group(spindle,x,0,0);
    const fin=metal(color,.28,.24);
    fin.side=T.DoubleSide;
    const verts=[],faces=[];
    for(let i=0;i<=10;i++) for(let j=0;j<=7;j++) {
      const f=i/10, r=.21+.91*f, u=j/7, a=-side*(.36*u-.86*f);
      verts.push(side*(u*(1.35-.78*f*f)-.52),r*Math.cos(a),r*Math.sin(a));
      const k=i*8+j;
      if(i*j) faces.push(k-9,k-8,k,k-9,k,k-1);
    }
    const g=new T.BufferGeometry();
    g.setAttribute('position',new T.Float32BufferAttribute(verts,3));
    g.setIndex(faces); g.computeVertexNormals();
    for(let i=0;i<12;i++) mesh(rotor,g,fin).rotation.x=i*tau/12;
    cylinder(rotor,steel,-side*.54,0,0,1.11,.1,"x");
    cylinder(rotor,steel,0,0,0,.27,1.54,"x");
    cylinder(rotor,dark,side*.82,0,0,.25,.19,"x",6);
    for(const dx of [-.66,.2]) ring(cut,steel,x+side*dx,axis,0,1.22,.062).rotation.y=Math.PI/2;
  }
  const up=new T.Vector3(0,1,0);
  const actor=group(scene), sam=person(T,{shirt:0xff8a2b,trousers:0x35598c});
  actor.add(sam.root);
  actor.scale.setScalar(2.3);
  const words=plan.beats.map(({caption,starts,seconds})=>{
    const n=caption.split(' ').length;
    return i=>starts?starts[i]:seconds*i/n;
  });
  // Integrate the boost-driven speed analytically. The frame is independent
  // of the previous call, even when a renderer seeks or parallelizes shots.
  function ramp(u,start,width) {
    const x=Math.max(0,Math.min(1,(u-start)/width));
    return width*x*x*x*(1-x/2)+Math.max(0,u-start-width);
  }
  function shaftAngle(step,progress,time) {
    let spin=0;
    for(let i=0;i<=step;i++){
      const u=i===step?progress:1;
      const pressure=[.13*u,.13*u+.07*ramp(u,0,1),.2*u+.73*ramp(u,.3,.62),
        .93*u-.73*ramp(u,0,.27),.2*u+.52*ramp(u,.09,.36)-.12*ramp(u,.55,.25),.6*u][i];
      spin+=plan.beats[i].seconds*pressure;
    }
    return time*.5+spin*6;
  }
  const HIPS={left:[.15,.44,.05],right:[-.15,.44,.05]};
  // Everything Sam does on the axle. Panic follows the needle, cadence the shaft.
  function run(angle,boost) {
    const phase=angle*3.5, panic=smooth((boost-.52)/.3);
    const foot=q=>[Math.max(0,Math.sin(q))*(.05+.13*boost),.075*Math.cos(q)];
    const [ly,lz]=foot(phase), [ry,rz]=foot(phase+Math.PI);
    const swing=.13*Math.cos(phase);
    const jog={left:[.2,.55,.12-swing],right:[-.2,.55,.12+swing]};
    const mill=(side,q)=>[side*(.26+.05*Math.cos(q)),.74+.33*Math.cos(q),.05+.3*Math.sin(q)];
    const flail={left:mill(1,phase*.7),right:mill(-1,phase*.7+2.4)};
    return {...blend(jog,flail,panic),leftFoot:[.075,ly,lz],rightFoot:[-.075,ry,rz],
      raise:.012*Math.abs(Math.sin(phase)),lean:-.12*panic,tilt:.1*panic*Math.sin(phase*.35),
      brow:panic*1.1-.1,mouth:.25-1.1*panic};
  }
  function act(step,s,time,angle,boost) {
    const w=words[step], go=(at,d=.22)=>smooth((s-at)/d);
    const onShaft=cut.localToWorld(new T.Vector3(.25,axis+.19,.02));
    const spot=onShaft.clone();
    let v=run(angle,boost), roll=0;
    if(step===0) {
      // Waits by the car, shrugs at the question, then hops into the diagram.
      const leap=Math.max(0,Math.min(1,(s-4.85)/.7));
      const from=new T.Vector3(-3.1,-.56,2.75);
      const to=new T.Vector3(.25,axis+.19,.02);
      spot.lerpVectors(from,to,smooth(leap));
      spot.y+=2.1*Math.sin(Math.PI*leap);
      spot.z+=4*Math.sin(Math.PI*leap);
      const wait={...POSES.rest,look:[.75,-.12],turn:.35,raise:.006*Math.sin(time*3)};
      v=blend(wait,{...POSES.shrug,look:[0,0]},go(w(10)));
      const air=smooth(leap/.15)*(1-smooth((leap-.85)/.15));
      v=blend(v,{...POSES.cheer,mouth:.4,leftFoot:[.12,.16,.05],rightFoot:[-.12,.09,-.05]},air);
      v.squat=.55*go(4.62,.18)*(1-smooth(leap/.12));
    } else if(step===1) {
      // Hands on hips, shaking no. The feet are already busy.
      const hips=1-go(w(12)-.1,.4);
      v=blend(v,{...v,...HIPS,brow:-.8,mouth:-.5},hips);
      const no=go(w(0)-.1,.1)*(1-go(w(1),.2));
      const mine=go(w(7),.2)*(1-go(w(11)+.4,.3));
      v.look=[.75*no*Math.sin((s-w(0))*17),0];
      v.right=v.right.map((q,i)=>q+([-.02,.62,.17][i]-q)*mine);
      const left=go(w(12),.3)*(1-go(w(18),.35)), right=go(w(18)+.2,.35);
      v.look[0]+=-.9*left+.9*right*(1-go(w(26),.3));
      v.look[1]+=.3*(left+right*(1-go(w(26),.3)));
    } else if(step===2) {
      const at=w(13)+.1, f=Math.max(0,s-at);
      v.look=[.75*go(w(6)),-.5*go(w(6))];
      spot.y+=13*f+4*f*f;
      spot.z+=5*smooth(f/.2);
      roll=-9*f;
      if(f>0) v=blend(v,{...POSES.cheer,brow:1,mouth:-1,look:[0,0],leftFoot:[.17,.06,.08],rightFoot:[-.17,.1,-.06]},f/.12);
      actor.visible=f<1.2;
    } else if(step===3) {
      const land=w(4)+.05, f=Math.max(0,land-s);
      spot.y+=13*f+10*f*f;
      spot.z+=5*smooth(f/.25);
      roll=5*f;
      const dazed=go(land,.05)*(1-go(land+1.6,.7)), q=(s-land)*7;
      if(f>0) v=blend(v,{...POSES.cheer,brow:1,mouth:-1,look:[0,.6],leftFoot:[.17,.06,.08],rightFoot:[-.17,.1,-.06]},1);
      v=blend(v,{...v,left:[.3,.6,.1],right:[-.3,.6,.1],brow:-.4,mouth:0},dazed);
      v.look=f>0?[0,.6]:[.7*Math.sin(q)*dazed-.9*(1-dazed),.45*Math.cos(q)*dazed];
      v.tilt=.16*Math.sin(q*.7)*dazed;
      v.squat=.95*go(land,.04)*(1-go(land+.1,.4));
      actor.visible=f<.9;
    } else if(step===4) {
      const calm=go(w(8),.5);
      v.look=[.7*(1-calm)-.85*calm*(1-go(w(12),.3))+.75*go(w(13),.3),-.45+.45*calm*(1-go(w(13),.3))];
      v.look[0]=Math.max(-1,Math.min(1,v.look[0]));
    } else {
      // Same steady run. Only the face relaxes.
      const stop=go(w(6)-.05,.25);
      v.mouth+=(1-v.mouth)*stop;v.brow=.4*stop;
      v.look=[.5*(1-stop),-.25*(1-stop)+.35*go(w(7)+.25,.12)*(1-go(w(7)+.5,.2))];
    }
    // Tumble about the middle of the body.
    actor.position.copy(spot);
    actor.position.y+=1.15;
    actor.rotation.z=roll;
    sam.pose({...v,x:0,y:-.5,z:0},time);
  }
  // Shot list in set coordinates. Close shots lift the subject above captions.
  const wide=[0,0,0,1];
  function view(step,s) {
    const w=words[step];
    const on=(x,y,zoom)=>{
      const q=cut.localToWorld(new T.Vector3(x,y,0));
      return [q.x,q.y-2/zoom,0,zoom];
    };
    const list=[
      [[0,...wide]],
      [[0,...wide],[.05,...on(.25,2.1,1.6),.4],[w(12)-.2,...on(.1,1,1.42),.5],
        [w(17),...on(.25,.9,1.42),.5],[w(20),...on(.4,1,1.42),.5],[w(24),...wide,.8]],
      [[0,...wide],[w(6)-.1,...on(-.1,1.7,1.6),.6],[w(10)-.25,...wide,.5]],
      [[0,...wide],[w(5)+.1,...on(-3.6,1.1,1.9),.55],[plan.beats[3].seconds-.65,...wide,.6]],
      [[0,...wide]],
      [[0,...wide],[w(6)-.2,...on(-.35,1.9,1.24),.45]],
    ][step];
    const [x,y,,zoom]=framing(list,s);
    camera.position.set(x,y,30);
    camera.zoom=zoom;
    camera.updateProjectionMatrix();
    // Clear half-cropped scenery out of the close shots.
    const near=smooth((zoom-1.02)/.4);
    car.position.y+=8*near;
    gauge.position.y+=8*near;
    ends.forEach(m=>m.material.opacity=1-smooth((zoom-1.02)/.15));
  }
  return function draw(step,progress,time) {
    const s=progress*plan.beats[step].seconds;
    const zoom=step===0?smooth((s-4.75)/.8):1;
    const climb=[0,0,smooth(progress/.3),1-smooth(progress/.3),smooth(progress/.3),1][step];
    const boost=[.13,.13+.07*smooth(progress),.2+.73*smooth((progress-.3)/.62),
      .93-.73*smooth(progress/.27),.2+.52*smooth((progress-.09)/.36)-.12*smooth((progress-.55)/.25),.6][step];
    const gate=step===4?smooth((progress-.29)/.2):step===5?1:0;
    const push=smooth((boost-.18)/.35);
    signal.opacity=.3+.7*push;
    for(const {u,obj} of pulses) {
      obj.position.copy(hose.getPointAt((u+time*.45)%1));
      obj.visible=push>.05;
      obj.scale.setScalar(.35+.75*push);
    }
    const angle=shaftAngle(step,progress,time);
    actor.visible=true;
    car.scale.setScalar(1-.39*zoom);
    car.position.set(-1.87*zoom,.16+5.66*zoom,0);
    car.rotation.set(.255+.049*zoom,-.91+.53*smooth(time/4.2)+.055*Math.sin(time),.16*climb,'ZXY');
    for(const w of wheels) w.rotation.z=-time*4.1;
    intro.visible=zoom<.52;
    intro.position.y=11*zoom;
    intro.children[3].material.opacity=1-smooth(zoom*4);
    gauge.visible=cut.visible=zoom>0;
    gauge.position.y=6.68+7*(1-zoom);
    needle.rotation.z=dial(boost);
    const open=smooth((zoom-.35)/.65);
    cut.scale.setScalar(.001+.999*open);
    cut.position.y=-2.5*(1-open);
    cut.rotation.y=.46*Math.sin(time*.56+.9);
    bypass.visible=step>=4 || (step===3 && progress>.22);
    valve.rotation.z=gate*1.35;
    labels.forEach((l,i)=>l.visible=step+progress>[1.42,1.56,1.68][i]);
    spindle.rotation.x=-angle;
    for(const {curve,obj,u,branch} of flow) {
      const at=(u+time*.37)%1;
      obj.visible=!branch || gate>at;
      obj.position.copy(curve.getPointAt(at));
      obj.quaternion.setFromUnitVectors(up,curve.getTangentAt(at));
    }
    cut.updateWorldMatrix(true,false);
    act(step,s,time,angle,boost);
    view(step,s);
    renderer.render(scene,camera);
  };
}
