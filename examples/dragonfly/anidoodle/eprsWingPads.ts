import type { Ctx, Env, P } from './core';
import type { Film } from './film';
const W = 720, H = 1280, N = 110;
const chalk = '#eff0c9', mist = '#89b8ae', amber = '#efad70';
const clamp = (x:number) => Math.max(0, Math.min(1,x));
const cue = (f:number,a:number,b:number) => {const x=clamp((f-a)/(b-a)); return x*x*(3-2*x);};
const curve = (a:P,b:P,c:P,d:P):P[] => Array.from({length:41},(_,i)=>{
 const t=i/40,q=1-t; return [q*q*q*a[0]+3*q*q*t*b[0]+3*q*t*t*c[0]+t*t*t*d[0],q*q*q*a[1]+3*q*q*t*b[1]+3*q*t*t*c[1]+t*t*t*d[1]];
});
const ellipse = (cx:number,cy:number,rx:number,ry:number):P[] => Array.from({length:65},(_,i)=>{
 const a=2*Math.PI*i/64-Math.PI/2;return [cx+rx*Math.cos(a),cy+ry*Math.sin(a)];
});
const stroke=(c:Ctx,p:P[],t:number,color:string,width=4)=>{
 if(t<=0||p.length<2)return;
 const end=clamp(t)*(p.length-1), i=Math.floor(end), s=end-i;
 c.strokeStyle=color;c.lineWidth=width;c.beginPath();c.moveTo(...p[0]);
 for(let j=1;j<=i;j++)c.lineTo(...p[j]);
 if(i<p.length-1)c.lineTo(p[i][0]+s*(p[i+1][0]-p[i][0]),p[i][1]+s*(p[i+1][1]-p[i][1]));
 c.stroke();
};
const mirrored=(p:P[]):P[]=>p.map(([x,y])=>[W-x,y]);
const body=[
 ellipse(360,479,89,63),
 curve([307,528],[239,572],[265,653],[299,676]),
 curve([299,669],[275,779],[276,884],[360,949]),
 curve([360,949],[444,884],[445,779],[421,669]),
 curve([421,676],[455,653],[481,572],[413,528]),
];
const legs:P[][]=[
 [[288,573],[227,574],[174,621],[146,607]],
 [[281,614],[216,643],[171,703],[137,701]],
 [[288,654],[242,697],[211,762],[173,784]],
];
const pads=[
 curve([326,572],[303,605],[302,659],[336,713]),
 curve([336,713],[350,675],[356,616],[341,577]),
];
const draw=(c:Ctx,f:number,env:Env)=>{
 c.setTransform(1.5 * env.scale, 0, 0, 1.5 * env.scale, 0, 0);
 const sky=c.createLinearGradient(0,0,0,H);
 sky.addColorStop(0,'#102929');sky.addColorStop(1,'#0a1819');
 c.fillStyle=sky;c.fillRect(0,0,W,H);c.lineCap='round';c.lineJoin='round';
 c.strokeStyle='#65827a';c.lineWidth=1;c.strokeRect(36,40,648,1200);
 for(let i=0;i<113;i++){
   const x=62+(i*173)%596,y=314+(i*151)%710;
   const r=i%7===0?1.5:.7;
   c.fillStyle=i%4===0?'#365450':'#233a38';c.fillRect(x,y,r,r);
 }
 c.textAlign='left';c.fillStyle=mist;c.font='700 25px sans-serif';
 c.fillText('EPRS  /  FIELD NOTES',64,109);
 c.fillStyle=chalk;c.font='italic 58px Georgia';
 c.fillText('Before flight',63,192);
 c.fillStyle=mist;c.font='27px sans-serif';
 c.fillText('Dragonfly juvenile · illustration',65,242);
 c.fillStyle='#0c3b40'; c.fillRect(41,313,638,24);
 const water=Array.from({length:100},(_,i):P=>[42+i*6.43,321+4*Math.sin(i/6+f/18)]);
 stroke(c,water,1,mist,2.2);
 for(const [i,p] of body.entries())stroke(c,p,cue(f,8+i*3,41+i*3),chalk,4.6);
 for(const [i,p] of legs.entries()){
   const t=cue(f,26+i*4,55+i*4);
   stroke(c,p,t,mist,4);stroke(c,mirrored(p),t,mist,4);
 }
 for(let i=0;i<6;i++){
   const y=738+i*31, w=69-i*i;
   stroke(c,curve([360-w,y],[340,y+13],[380,y+13],[360+w,y]),cue(f,37+i*2,52+i*2),'#688f83',2.5);
 }
 for(const x of [316,404])stroke(c,ellipse(x,468,20,15),cue(f,22,40),mist,3);
 for(const p of pads){
   const t=cue(f,52,75);stroke(c,p,t,amber,5.6);stroke(c,mirrored(p),t,amber,5.6);
 }
 for(const sign of [-1,1]){
   const p:P[]=[[360+sign*41,647],[360+sign*19,735],[360+sign*36,690]];
   if(f>=74){c.fillStyle='rgba(239,173,112,0.17)';c.beginPath();c.moveTo(...p[0]);c.lineTo(...p[1]);c.lineTo(...p[2]);c.fill();}
 }
 const lead:P[]=[[394,676],[476,855],[616,855]];
 stroke(c,lead,cue(f,70,86),amber,3);
 if(f>=80){
   c.globalAlpha=cue(f,80,91);c.fillStyle=amber;c.font='700 25px sans-serif';
   c.fillText('WING PADS',477,842);c.globalAlpha=1;
 }
 c.fillStyle=mist;c.font='24px sans-serif';c.fillText('An aquatic stage, not an adult sighting.',63,1119);
 c.fillStyle='#527c72';c.font='20px sans-serif';c.fillText('SCHEMATIC 01',63,1166);
};
export const eprsWingPads: Film={
 meta:{title:'EPRS · Before flight',W:1080,H:1920,fps:30,bpm:120,durationFrames:N,raster:'cpu',kind:'explainer'},
 assets:{images:{}},
 shots:[{id:'beforeFlight',start:0,end:N,draw}],
};
