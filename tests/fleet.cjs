// Exercise the production synth and the garage's automatic gauge selection.
const assert = require("node:assert/strict");
const path = require("node:path");
const fs = require("node:fs");
const root = path.join(__dirname,"..");
const html = fs.readFileSync(path.join(root,"index.html"),"utf8");
function section(start,end) {
  const a=html.indexOf(start), b=html.indexOf(end,a);
  assert.ok(a>=0 && b>a,start);
  return html.slice(a,b);
}
const {MotorSynth,stockEngines,getAudioConfig,cycleBank,gaugeFor} = new Function(
  section("class RecordedExhaust","\n`;")+
  section("const driveProfileNames","function engineCaption")+
  section("const cycleBanks","async function prepareCycles")+
  section("const gaugeThemes =","function drawGauge()")+
  ";return {MotorSynth,stockEngines,getAudioConfig,cycleBank,gaugeFor}"
)();
const assignments = {
  "g80-m3-xdrive":"g80", "g20-m340i-valvetronic":"g80",
  "f90-m5-s63":"f90", "f10-m5-s63tu":"f10", "e60-m5-s85":"e60",
  "f80-m3-competition":"f80", "f80-550-6mt":"f80",
  "e46-m3-s54":"f80", "e92-m3-s65":"e92", "w204-c63-m156":"w204",
  "9912-gt2rs":"gt2rs", "9912-gt3rs-valvetronic":"gt3rs","porsche-911-rsr19":"rsr",
  "ferrari-812-competizione":"812", "ferrari-f8-tributo":"f8", "ferrari-296-gts":"296",
  "koenigsegg-jesko":"jesko", "lamborghini-revuelto":"revuelto", "lamborghini-temerario":"temerario"
};
const menu=section('id="gaugeTheme"',"</select>");
const banks=new Set();
const synth=new MotorSynth(44100);
assert.equal(stockEngines.length,Object.keys(assignments).length);
for(const car of stockEngines) {
  const theme=gaugeFor(car,"auto");
  assert.equal(theme,assignments[car.id],car.id);
  assert.ok(menu.includes('value="'+theme+'"'));
  assert.equal(gaugeFor(car,"f1"),"f1");
  const config=getAudioConfig(car);
  assert.ok(config.sweptCC>200 && config.sweptCC<1000,car.id);
  synth.configure(config);
  const original=["f80-m3-competition","f80-550-6mt","g20-m340i-valvetronic"].includes(car.id);
  assert.equal(synth.liveBanks,!original,car.id);
  assert.equal(synth.portResponse,null);
  if (original) {
    assert.equal(config.portFile,null);
    assert.equal(config.stockS55,car.id==="f80-m3-competition");
  }
  const bank=cycleBank(car);
  if(bank) {
    assert.equal(bank.file,config.portFile);
    const file=fs.readFileSync(path.join(root,"assets",bank.file+"-ports.bin"));
    const data=new Int16Array(file.buffer,file.byteOffset,file.length/2);
    const stride=1+288*12;
    assert.equal(data.length,bank.portRows*stride);
    for(let i=0; i<data.length; i+=stride) assert.ok(data[i]>(i?data[i-stride]:0));
    assert.ok(!banks.has(bank.file));
    banks.add(bank.file);
    synth.message({kind:"portData",bank:"other",data});
    assert.equal(synth.portResponse,null);
    synth.message({kind:"portData",bank:bank.file,data});
    assert.ok(synth.portResponse);
    assert.equal(cycleBank({...car,layout:"rotary"}),null);
  }
  const channels=Array.from({length:4},()=>new Float32Array(4096));
  for(const [rpm,load,cabin] of [[car.idle,0,false],[2300,.42,true],[car.redline*.94,1,false]]) {
    synth.message({kind:"state",on:true,ignition:1,rpm,load,throttle:load,cabin,valve:1,exhaustTemp:450});
    synth.render(...channels);
    for(const ch of channels) {
      assert.ok(ch.every(Number.isFinite),car.id+" invalid sample at "+rpm);
      assert.ok(ch.some(x=>Math.abs(x)>.0001),car.id+" silent channel at "+rpm);
    }
  }
  console.log(car.id,theme,config.portFile||"geometry");
}
assert.equal(banks.size,11);
