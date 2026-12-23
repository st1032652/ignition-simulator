const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const html = fs.readFileSync(path.join(__dirname, "../index.html"), "utf8");
const dsp = html.match(/const audioDSP = String.raw`([\s\S]*?)`;/)[1];
const MotorSynth = new Function(dsp + ";return MotorSynth")();
const start = html.indexOf('stockEngine({\n    id:"e46-m3-s54"');
const end = html.indexOf("  // BMW 2009 E92", start);
assert.ok(start >= 0 && end > start);
const expression = html.slice(start, end).trim().replace(/,$/, "");
const car = new Function("stockEngine", "Gearbox", "gearboxTypes", "return " + expression)(
  value => value, {MT:0}, {0:{tuning:{}}});
assert.equal(car.aspiration ?? "na", "na");
assert.deepEqual(car.audio.order, [1,5,3,6,2,4]);
assert.equal(car.redline, 8000);
assert.ok(car.audio.raspMix < 0.6 && car.audio.mufflerHz < 1800);
assert.ok(Math.abs(304.6 * 7900 * Math.PI / 30000 - 252) < .1);
function render(rpm, load) {
  const synth = new MotorSynth(48000);
  synth.configure({...synth.config, ...car.audio, aspiration:"na", cycleDegrees:720,
    idleRpm:car.idle, redline:car.redline, stroke:car.stroke, s54Stock:true});
  synth.message({kind:"state",on:true,ignition:1,rpm,load,throttle:load,boost:0});
  const l = new Float32Array(48000), r = new Float32Array(48000);
  for (let i=0;i<3;i++) synth.render(l,r);
  assert.ok(l.every(Number.isFinite) && r.every(Number.isFinite));
  const rms = Math.sqrt(l.reduce((sum, x) => sum+x*x, 0)/l.length);
  assert.ok(rms > .005 && rms < .8);
  return rms;
}
for (const rpm of [800,1200,2400,4000,6500,7900]) {
  console.log("S54",rpm,"RPM RMS",render(rpm,.65).toFixed(4));
}

// Stock S54 intake and valve train must not excite the fixed pitched filters.
{
  const synth = new MotorSynth(48000);
  synth.configure({...synth.config, ...car.audio, aspiration:"na", cycleDegrees:720,
    idleRpm:car.idle, redline:car.redline, stroke:car.stroke, s54Stock:true});
  const forbidden = new Set([synth.airbox, synth.runner, synth.tickFilter]);
  const excite = synth.excite;
  synth.excite = function(mode, input) {
    assert.ok(!forbidden.has(mode), "stock S54 excited a pitched intake or valve filter");
    return excite.call(this, mode, input);
  };
  synth.message({kind:"state",on:true,ignition:1,rpm:3500,load:.7,throttle:.7,boost:0});
  synth.render(new Float32Array(4096), new Float32Array(4096));
  assert.ok(synth.engineRadiation.every(mode => mode.impulse === 0));
}
