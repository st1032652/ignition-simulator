const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync('index.html', 'utf8');
const original = require('node:child_process').execFileSync('git', ['show', '06a1c50:index.html'], {encoding:'utf8', maxBuffer: 50*1024*1024});
function section(source, start, end) {
  const a=source.indexOf(start), b=source.indexOf(end,a);
  assert.ok(a>=0 && b>a);
  return source.slice(a,b);
}
assert.equal(hash(section(html,'    // A short, turbulent volume appears','  function updateExhaustFlow')),
  '138c85afc782de4b0c008f64f1fdc2bc812ff2b35dc6be0fea3c3dfbef94c30d');
assert.equal(hash(section(html,'    const nowMs=performance.now();','    flowCloud.material.uniforms.pixelScale')),
  '60542827f9467dfb0455f01df66feb1ec5d5155b25ec282ad1faf2cccc3e0e42');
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
