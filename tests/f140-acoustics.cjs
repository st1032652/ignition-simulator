const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const html = fs.readFileSync(path.join(__dirname, "../index.html"), "utf8");
function section(start, end) {
  const a = html.indexOf(start), b = html.indexOf(end, a);
  assert.ok(a >= 0 && b > a, start);
  return html.slice(a, b);
}
const { MotorSynth, stockEngines, getAudioConfig, cycleBank } = new Function(
  section("class RecordedExhaust", "\n`;") +
  section("const driveProfileNames", "function engineCaption") +
  section("const cycleBanks", "async function prepareCycles") +
  ";return { MotorSynth, stockEngines, getAudioConfig, cycleBank }"
)();
const car = stockEngines.find(e => e.id === "ferrari-812-competizione");
const bank = cycleBank(car);
const bytes = fs.readFileSync(path.join(__dirname, "../assets/f140-ports.bin"));
const ports = new Int16Array(bytes.buffer, bytes.byteOffset, bytes.length / 2);
assert.equal(bank.file, "f140");
assert.equal(ports.length, bank.portRows * (1 + 12 * 288));
assert.equal(getAudioConfig(car).midRear, false);
assert.equal(getAudioConfig(stockEngines.find(e => e.id === "ferrari-296-gts")).midRear, true);

function check(rpm, cabin, rate) {
  const motor = new MotorSynth(rate);
  motor.configure(getAudioConfig(car));
  // The engine can already be running when the port data finishes loading.
  motor.message({kind:"portData", data:ports, bank:bank.file});
  assert.ok(motor.portResponse);
  const state = {kind:"state", rpm, throttle:1, load:1, valve:1, on:true, cabin, exhaustTemp:750};
  const left = new Float32Array(rate / 5), right = new Float32Array(left.length);
  for (let i=0; i<4; i++) {
    motor.message(state);
    motor.render(left, right);
  }
  // Both test speeds give an integer number of firing cycles in 200 ms.
  const omega = 2 * Math.PI * (rpm / 60 * 6) / rate;
  let re=0, im=0, power=0;
  for (let i=0; i<left.length; i++) {
    const mono = (left[i]+right[i]) / 2;
    power += mono * mono;
    re += mono * Math.cos(omega*i);
    im += mono * Math.sin(omega*i);
  }
  const rms = Math.sqrt(power / left.length);
  const share = 2 * (re*re + im*im) / (left.length * power);
  console.log(rpm, cabin ? "cabin" : "exhaust", rate, "RMS", rms.toFixed(3), "firing tone", share.toFixed(3));
  assert.ok(rms > .08 && rms < .60, "unexpected level or invalid sample");
  assert.ok(share < .55, "one narrow firing tone dominates the whole signal");
}
check(6300, true, 48000);
check(9120, false, 44100);
