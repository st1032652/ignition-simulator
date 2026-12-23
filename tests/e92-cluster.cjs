const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const html=fs.readFileSync(require('node:path').join(__dirname,'../index.html'),'utf8');
const section=html.slice(html.indexOf('const e92SpeedMarks='),html.indexOf('function drawE92Gauge()'));
const ctx=vm.createContext({clamp:(n,a,b)=>Math.max(a,Math.min(b,n))});
vm.runInContext(section+';globalThis.result={marks:e92SpeedMarks,angles:e92SpeedAngles,angle:e92SpeedAngle}',ctx);
const {marks,angles,angle}=ctx.result;
assert.equal(marks.length,angles.length);
for(let i=0;i<marks.length;i++){
  assert.equal(angle(marks[i]),angles[i]);
  if(i){assert.ok(angles[i]>angles[i-1]);assert.ok(marks[i]>marks[i-1]);}
}
assert.equal(angle(-20),140);
assert.equal(angle(400),400);
assert.equal(angle(30),169);
assert.match(html,/gaugeStyle:9,driveLayout:1/);
console.log('E92 cluster geometry OK');
