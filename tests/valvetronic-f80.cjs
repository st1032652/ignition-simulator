const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const path = require("node:path");
const html = fs.readFileSync(process.argv[2] || path.join(__dirname, "../index.html"), "utf8");
for (const match of html.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/g)) {
  if (match[1].trim()) new vm.Script(match[1]);
}
const dsp = html.match(/const audioDSP = String.raw`([\s\S]*?)`;/)[1];
const MotorSynth = new Function(dsp + ";return MotorSynth")();
const presetLine = html.split("\n").find(line => line.startsWith("const f80Preset ="));
const preset = JSON.parse(presetLine.slice(presetLine.indexOf("{"), presetLine.lastIndexOf("}") + 1));
const tuned = html.slice(html.indexOf('...f80Preset,id:"f80-550-6mt"'), html.indexOf('  stockEngine({', html.indexOf('...f80Preset,id:"f80-550-6mt"')));
assert.match(tuned, /exhaustKit:"tuned"/);
assert.match(tuned, /crossPipe:2,pipes:\[.0042,.0042\]/);
assert.doesNotMatch(tuned, /catalystCells:200|boostPressure:1.65/);
assert.match(tuned, /F80 M3 Equal-Length Midpipe/);
const audio = new Function("f80Preset", "return ({" + tuned.match(/audio:(\{\.\.\.f80Preset\.audio,[\s\S]*?\})\s*\n/)[1].slice(1,-1) + "})")(preset);
const curve = tuned.match(/torque:(\[\[[\s\S]*?\.toFixed\(3\)\)\]\))/)[1];
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const boostAt = new Function("clamp", "return (" + html.slice(html.indexOf("function boostAt("), html.indexOf("function driveTorque(")).trim() + ")")(clamp);
const torque = new Function("f80Preset", "boostAt", "return (" + curve + ")")(preset, boostAt);
const outputs = torque.map(([rpm, base]) => [rpm, base * (1 + .72 * boostAt(preset, rpm))]);
assert.ok(Math.abs(Math.max(...outputs.map(([, t]) => t)) - 550) < .1);
assert.ok(Math.abs(Math.max(...outputs.map(([rpm, t]) => t * rpm * Math.PI / 30000)) - 317) < .5);
function render(overrides, rpm, load) {
  const synth = new MotorSynth(48000);
  synth.configure({...synth.config, ...audio, aspiration:"turbo", cycleDegrees:720, idleRpm:750, redline:7600, stroke:89.6, ...overrides});
  synth.message({kind:"state", on:true, ignition:1, rpm, load, throttle:load, boost:load});
  const left = new Float32Array(48000), right = new Float32Array(48000);
  synth.render(left, right);
  synth.render(left, right);
  assert.ok(left.every(Number.isFinite) && right.every(Number.isFinite));
  const rms = Math.sqrt(left.reduce((sum, x) => sum + x*x, 0) / left.length);
  assert.ok(rms > 0.0001 && rms < 1);
  return {left, rms};
}
for (const rpm of [750, 2500, 5000, 7400]) {
  const withCat = render({catalystCells:200}, rpm, .7), noCat = render({catalystCells:0}, rpm, .7);
  const difference = withCat.left.reduce((sum, x, i) => sum + (x-noCat.left[i])**2, 0);
  assert.ok(difference > 0);
  console.log(rpm, "rpm", "RMS", withCat.rms.toFixed(4), "catalyst delta", Math.sqrt(difference/48000).toFixed(5));
}
