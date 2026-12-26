const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync('index.html', 'utf8');
const hash = text => require('node:crypto').createHash('sha256').update(text).digest('hex');
function section(source, start, end) {
  const a=source.indexOf(start), b=source.indexOf(end,a);
  assert.ok(a>=0 && b>a);
  return source.slice(a,b);
}
const flameShader = section(html,'    // Volumetric afterburn & exhaust flame jet','  function updateExhaustFlow');
assert.ok(flameShader.includes('float fbm(vec3 p)') && flameShader.includes('uMode') && flameShader.includes('mach'));
const flowUpdate = section(html,'    const nowMs=performance.now();','    flowCloud.material.uniforms.pixelScale');
assert.ok(flowUpdate.includes('wotActive') && flowUpdate.includes('balancedBanks') && flowUpdate.includes('flameClock'));
let time=100;
const context=vm.createContext({performance:{now:()=>time}});
vm.runInContext(section(html,'let lastExhaustBurst=','\nclass EngineAudio'),context);
context.recordExhaustBurst(.8);
assert.equal(vm.runInContext('lastExhaustBurst.strength',context),.8);
const release=vm.runInNewContext('({' + section(html,'  s55Release(','\n  scheduleExhaustBurst(') + '}).s55Release');
let reported, deposits=0;
release.call({rate:48000,onExhaustBurst:(...args)=>reported=args,deposit:()=>deposits++},{},20,5000,1,true,1);
assert.deepEqual(reported,[.7,1]);
assert.equal(deposits,9);
console.log('Original flame rendering and release tests passed');
