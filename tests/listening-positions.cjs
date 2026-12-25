const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");

const html = fs.readFileSync(path.join(__dirname, "../index.html"), "utf8");
const dsp = html.match(/const audioDSP = String.raw`([\s\S]*?)`;/)[1];
const MotorSynth = new Function(dsp + ";return MotorSynth")();

function measure(mode) {
  const synth = new MotorSynth(48000);
  synth.configure({
    ...synth.config,
    aspiration: "na",
    cycleDegrees: 720,
    idleRpm: 800,
    redline: 8400,
    stroke: 75.2,
    cabinFilter: 1180,
    cabinExhaustGain: .95,
    cabinIntakeGain: 1.2,
    cabinMechanicalGain: .9,
    intake: .85,
    mechanical: .26,
    gearWhine: .14
  });
  synth.message({
    kind: "state",
    on: true,
    ignition: 1,
    rpm: 5200,
    load: .75,
    throttle: .75,
    boost: 0,
    valve: 1,
    front: mode === "front",
    cabin: mode === "cabin" || mode === "race",
    raceCabin: mode === "race"
  });
  const l = new Float32Array(24000), r = new Float32Array(24000);
  const eng = new Float32Array(24000), exh = new Float32Array(24000);
  synth.render(l, r, eng, exh);
  synth.render(l, r, eng, exh);
  assert.ok(l.every(Number.isFinite) && r.every(Number.isFinite), `${mode}: non-finite sample`);
  let sumSq = 0, hiSq = 0, diffSq = 0, engSq = 0, exhSq = 0;
  for (let i = 1; i < l.length; i++) {
    sumSq += l[i] * l[i];
    const d = l[i] - l[i - 1];
    hiSq += d * d;
    const s = l[i] - r[i];
    diffSq += s * s;
    engSq += eng[i] * eng[i];
    exhSq += exh[i] * exh[i];
  }
  const rms = Math.sqrt(sumSq / l.length);
  const brightness = Math.sqrt(hiSq / Math.max(1e-9, sumSq));
  const stereo = Math.sqrt(diffSq / Math.max(1e-9, sumSq));
  const engRms = Math.sqrt(engSq / l.length);
  const exhRms = Math.sqrt(exhSq / l.length);
  assert.ok(rms > .02 && rms < .85, `${mode}: RMS out of range (${rms})`);
  return { rms, brightness, stereo, engRms, exhRms };
}

const stats = {};
for (const mode of ["exhaust", "cabin", "front", "race"]) {
  stats[mode] = measure(mode);
  console.log(
    mode.padEnd(8),
    "RMS", stats[mode].rms.toFixed(4),
    "eng", stats[mode].engRms.toFixed(4),
    "exh", stats[mode].exhRms.toFixed(4),
    "bright", stats[mode].brightness.toFixed(4),
    "stereo", stats[mode].stereo.toFixed(4)
  );
}

// Cabin should be engine/intake-led (more engine than rear exhaust) and warmer than exterior exhaust.
assert.ok(stats.cabin.engRms > stats.cabin.exhRms, "cabin should be led by engine sound over rear exhaust");
assert.ok(stats.front.engRms > stats.front.exhRms * 1.5, "front bay should be strongly engine-led");
assert.ok(stats.exhaust.exhRms > stats.exhaust.engRms * 2, "exterior exhaust should be strongly exhaust-led");
assert.ok(stats.cabin.brightness < stats.exhaust.brightness, "cabin should be warmer than exterior exhaust");
assert.ok(stats.cabin.rms > stats.exhaust.rms * .42, "cabin should remain full and audible");
// Race cabin should be louder and brighter/rawer than street cabin.
assert.ok(stats.race.rms > stats.cabin.rms, "race cabin should be louder than street cabin");
assert.ok(stats.race.brightness > stats.cabin.brightness, "race cabin should be brighter than street cabin");
// All 4 modes should have genuine stereo room/spatial width.
for (const mode of ["exhaust", "cabin", "front", "race"]) {
  assert.ok(stats[mode].stereo > .02, `${mode} should have stereo spatial width`);
}
console.log("Listening positions acoustics OK");
