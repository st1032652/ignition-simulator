const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");

const html = fs.readFileSync(path.join(__dirname, "../index.html"), "utf8");
const dsp = html.match(/const audioDSP = String.raw`([\s\S]*?)`;/)[1];
const MotorSynth = new Function(dsp + ";return MotorSynth")();

// Goertzel magnitude at target frequency (Hz) on a Hann-windowed signal.
function goertzel(samples, sr, freq) {
  const n = samples.length;
  const omega = (2 * Math.PI * freq) / sr;
  const coeff = 2 * Math.cos(omega);
  let s1 = 0, s2 = 0;
  for (let i = 0; i < n; i++) {
    const w = 0.5 * (1 - Math.cos((2 * Math.PI * i) / (n - 1)));
    const s0 = samples[i] * w + coeff * s1 - s2;
    s2 = s1;
    s1 = s0;
  }
  const power = s1 * s1 + s2 * s2 - coeff * s1 * s2;
  return Math.sqrt(Math.max(0, power)) / (n * 0.5);
}

// Representative engine configurations mirroring presets in index.html.
const ENGINES = [
  { id: "e46-m3-s54", cyl: 6, idle: 800, redline: 8000, stroke: 91.0, asp: "na", inertia: .18, peakNm: 365,
    audio: { banks: [0,1,0,1,0,1], body: 147, rasp: 720, raspMix: .42, mufflerHz: 1550, s54Stock: true, burble: .28 } },
  { id: "e92-m3-s65", cyl: 8, idle: 780, redline: 8400, stroke: 75.2, asp: "na", inertia: .17, peakNm: 400,
    audio: { banks: [0,1,0,1,1,0,1,0], body: 122, rasp: 640, raspMix: .48, mufflerHz: 2600, burble: .35 } },
  { id: "e60-m5-s85", cyl: 10, idle: 780, redline: 8250, stroke: 75.2, asp: "na", inertia: .19, peakNm: 520,
    audio: { banks: [0,1,0,1,0,1,0,1,0,1], body: 162, rasp: 880, raspMix: .62, mufflerHz: 3400, burble: .40 } },
  { id: "f80-550-6mt", cyl: 6, idle: 750, redline: 7600, stroke: 89.6, asp: "turbo", inertia: .20, peakNm: 550,
    audio: { banks: [0,1,0,1,0,1], body: 138, rasp: 690, raspMix: .50, mufflerHz: 4800, burble: .78, wetBurble: 1, valveType: 2 } },
  { id: "9912-gt3rs", cyl: 6, idle: 850, redline: 9000, stroke: 81.5, asp: "na", inertia: .14, peakNm: 470,
    audio: { banks: [0,1,0,1,0,1], body: 175, rasp: 940, raspMix: .68, mufflerHz: 4600, burble: .32, valveType: 1 } }
];

const SR = 48000;
console.log("Engine        | f1(Hz) | Sub/f1 | 2f/f1  | 3f/f1  | Rev(s) | LiftRMS");
console.log("--------------+--------+--------+--------+--------+--------+--------");

for (const e of ENGINES) {
  const synth = new MotorSynth(SR);
  synth.configure({
    ...synth.config,
    ...e.audio,
    weights: Array.from({ length: e.cyl }, (_, k) => 0.94 + (k % 3) * 0.05),
    aspiration: e.asp,
    cycleDegrees: 720,
    idleRpm: e.idle,
    redline: e.redline,
    stroke: e.stroke
  });

  // 1) Measure firing-order harmonics at 5000 RPM, 75% load.
  const testRpm = 5000;
  synth.message({ kind: "state", on: true, ignition: 1, rpm: testRpm, load: .75, throttle: .75, boost: e.asp === "turbo" ? .7 : 0, valve: 1 });
  const warm = new Float32Array(SR / 2), l = new Float32Array(SR / 2), r = new Float32Array(SR / 2);
  synth.render(warm, r);
  synth.render(l, r);
  assert.ok(l.every(Number.isFinite), `${e.id}: non-finite samples`);

  const f1 = (testRpm / 60) * (e.cyl / 2);
  const mSub = goertzel(l, SR, f1 * 0.5);
  const m1 = Math.max(1e-6, goertzel(l, SR, f1));
  const m2 = goertzel(l, SR, f1 * 2);
  const m3 = goertzel(l, SR, f1 * 3);

  // 2) Estimate free-rev time (idle -> 95% redline) from inertia & peak torque.
  let rpm = e.idle, revSec = 0;
  const dt = 0.005, targetRpm = e.redline * 0.95;
  while (rpm < targetRpm && revSec < 5) {
    const torque = e.peakNm * (0.58 + 0.42 * Math.sin(Math.min(1, rpm / e.redline) * Math.PI * 0.85));
    const drag = 18 + (rpm / e.redline) * 42;
    const radAcc = (torque - drag) / e.inertia;
    rpm += (radAcc * 60 / (2 * Math.PI)) * dt;
    revSec += dt;
  }
  assert.ok(revSec > 0.25 && revSec < 3.5, `${e.id}: unrealistic free-rev time ${revSec}s`);

  // 3) Measure throttle-lift decel overrun / burble energy (6200 RPM -> throttle 0).
  synth.message({ kind: "state", on: true, ignition: 1, rpm: 6200, load: .85, throttle: .85, boost: e.asp === "turbo" ? .85 : 0, valve: 1 });
  synth.render(warm, r);
  synth.message({ kind: "state", on: true, ignition: 1, rpm: 5600, load: 0, throttle: 0, boost: 0, valve: 1 });
  const liftL = new Float32Array(SR / 2), liftR = new Float32Array(SR / 2);
  synth.render(liftL, liftR);
  const liftRms = Math.sqrt(liftL.reduce((s, x) => s + x * x, 0) / liftL.length);
  assert.ok(liftRms > 0.002 && liftRms < 0.85, `${e.id}: lift-off RMS out of range (${liftRms})`);

  console.log(
    `${e.id.padEnd(13)} | ${f1.toFixed(1).padStart(6)} | ${(mSub / m1).toFixed(3).padStart(6)} | ${(m2 / m1).toFixed(3).padStart(6)} | ${(m3 / m1).toFixed(3).padStart(6)} | ${revSec.toFixed(2).padStart(6)} | ${liftRms.toFixed(4).padStart(7)}`
  );
}
console.log("Acoustic profile measurement OK");
