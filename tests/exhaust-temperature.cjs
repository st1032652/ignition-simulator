const fs=require('fs'),vm=require('vm'),assert=require('assert');
const h=fs.readFileSync(process.argv[2] || require('path').join(__dirname,'../index.html'),'utf8');
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
const ctx={clamp,displacement:()=>3000,driveTorque:()=>500,boostAt:()=>1,startupColdness:()=>0,maintainPreheat:()=>{}};
vm.createContext(ctx);vm.runInContext(h.slice(h.indexOf('function stepEngineTemperatures('),h.indexOf('// Use the same manifold pressure')),ctx);
const engine={redline:7500,stroke:90,aspiration:'turbo',layout:'line',cylinders:6,audio:{alsEnergy:0},vehicle:{ambientTemp:24,egtIdle:320,egtFull:945,thermostatTemp:95,coolantLoadDrop:10,statTime:5,oilStat:105,fanDelta:10,radiatorGain:1,oilCoolerGain:1,blockCapacity:180,coolantCapacity:40,oilCapacity:20}};
function state(){return {coolantTemp:90,oilTemp:100,blockTemp:105,exhaustTemp:270,egt:320,bayTemp:60,rpm:750,speed:0,load:.05,throttleBody:.05,clutch:0,gear:0,actualBoost:0,fuelUsed:0}}
let idle=state(),full=state(),free=state();
Object.assign(full,{rpm:6000,load:1,throttleBody:1,clutch:1,gear:3,clutchTorque:500,actualBoost:1,speed:30});
Object.assign(free,{rpm:6000,load:.6,throttleBody:1});
for(let i=0;i<600;i++)for(let s of [idle,full,free])ctx.stepEngineTemperatures(s,engine,true,.1);
console.log('idle/free/load gas and wall',...[idle,free,full].map(s=>[Math.round(s.egt),Math.round(s.exhaustTemp)]));
assert(idle.egt<free.egt && free.egt<full.egt);assert(full.egt<=945 && full.exhaustTemp<full.egt);
let prior=full.exhaustTemp;for(let i=0;i<600;i++)ctx.stepEngineTemperatures(full,engine,false,.1);
assert(full.exhaustTemp<prior);assert(full.egt<full.exhaustTemp);console.log('shutdown',Math.round(full.egt),Math.round(full.exhaustTemp));
