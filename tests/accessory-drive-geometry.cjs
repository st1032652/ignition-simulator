const fs=require('fs'),vm=require('vm'),ctx={};
vm.createContext(ctx);
const html=fs.readFileSync(require('path').join(__dirname,'../index.html'),'utf8');
vm.runInContext(html.slice(html.indexOf('function accessoryDriveProfile('),html.indexOf('function assembleMotor(')),ctx);
const tau=2*Math.PI;
function path(w,s){
 let l=s.map(i=>[w[Math.abs(i)][0],w[Math.abs(i)][1],(w[Math.abs(i)][2]+.017)*Math.sign(i||1)]);
 let a=l.map(([x,y,r],i)=>{let [X,Y,R]=l[(i+1)%l.length];return Math.atan2(Y-y,X-x)-Math.acos((r-R)/Math.hypot(X-x,Y-y))});
 let pts=[];
 l.forEach(([x,y,r],i)=>{let d=Math.sign(r),b=a[(i+l.length-1)%l.length],sw=d*((d*(a[i]-b)%tau+tau)%tau);
 for(let j=0;j<=24;j++){let t=b+sw*j/24;pts.push([x+r*Math.cos(t),y+r*Math.sin(t)])}});
 return pts;
}
function dist(p,a,b){let dx=b[0]-a[0],dy=b[1]-a[1],t=Math.max(0,Math.min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy||1)));return Math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy)}
function cross(a,b,c,d){let f=(p,q,r)=>(q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0]);return f(a,b,c)*f(a,b,d)<-1e-9&&f(c,d,a)*f(c,d,b)<-1e-9}
let failed=0;
for(let k of ['S55','S58','B58','S63','S63TU','S85','S65','GT2RS','GT3RS','M156']){
 let {w,loops}=ctx.accessoryDriveProfile(k),notes=[];
 for(let q=0;q<loops.length;q++){
  let {s,z,crank}=loops[q],ww=w.map((v,i)=>i===0&&crank?[v[0],v[1],crank,v[3]]:v),p=path(ww,s),crossings=0;
  for(let i=0;i<p.length;i++)for(let j=i+2;j<p.length;j++)if(cross(p[i],p[(i+1)%p.length],p[j],p[(j+1)%p.length]))crossings++;
  if(crossings)notes.push('loop '+q+' crosses '+crossings);
  for(let n=0;n<loops.length;n++)if(loops[n].z>z){
   for(let i of loops[n].s.map(Math.abs).filter(i=>i!==0&&!s.map(Math.abs).includes(i))){
    let min=Math.min(...p.map((a,j)=>dist(w[i],a,p[(j+1)%p.length])));
    if(min<.09)notes.push('shaft '+i+' crosses rear loop at '+min.toFixed(2));
   }
  }
 }
 if(notes.length){failed++;console.error(k,notes.join('; '))} else console.log(k,'OK');
}

if(failed)process.exitCode=1;
