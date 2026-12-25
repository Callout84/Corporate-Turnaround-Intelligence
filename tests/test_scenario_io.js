/* Executable with Node.js: node tests/test_scenario_io.js */
'use strict';
const assert=require('node:assert/strict');
const io=require('../frontend/scenario_io.js');
const defs=[
 ['demand_growth','Demanda','',-20,30],['price_change','Preço','',-15,20],
 ['production_cost_reduction','Produção','',0,30],['admin_reduction','Administração','',0,30],
 ['logistic_reduction','Logística','',0,30],['inventory_loss_reduction','Perdas','',0,50],
 ['default_reduction','Inadimplência','',0,50],['interest_reduction','Juros','',0,40],
 ['productivity_gain','Produtividade','',0,30],['retention_gain','Retenção','',0,15],
 ['upfront_rate','Custo inicial','',0,35],['monthly_cost_rate','Recorrentes','',0,10],['ramp_months','Prazo','',1,12]
];
const parameters=Object.fromEntries(defs.map(([key,,,,])=>[key,key==='ramp_months'?3:0.05]));
const input={company_id:'E001',base_period:'2026-11',scenario:'moderado',parameters,paramDefs:defs};
const original=structuredClone(input);
const payload=io.build(input);
let checks=0;
function check(fn){fn();checks++;}
const opts={company_id:input.company_id,base_period:input.base_period,paramDefs:defs};
const read=(p,options=opts)=>io.parse(JSON.stringify(p),options);
check(()=>assert.deepEqual(io.parse('\uFEFF'+JSON.stringify(payload),opts),payload));
check(()=>assert.deepEqual(input,original));
check(()=>assert.notStrictEqual(payload.parameters,parameters));
check(()=>{const result=read(payload); result.parameters.demand_growth=0.1;assert.equal(payload.parameters.demand_growth,0.05)});
check(()=>assert.throws(()=>read({...payload,company_id:'E002'}),/outra empresa/));
check(()=>assert.throws(()=>read({...payload,base_period:'2026-10'}),/Período-base diferente/));
check(()=>assert.throws(()=>read({...payload,scenario:'impossível'}),/Cenário inválido/));
check(()=>assert.throws(()=>read({...payload,format:'cti-history'}),/incompatível/));
check(()=>assert.throws(()=>read({...payload,version:'2.0'}),/incompatível/));
check(()=>assert.throws(()=>read({...payload,monthly:[]}),/incompatível/));
check(()=>{const p=structuredClone(payload);delete p.parameters.retention_gain;assert.throws(()=>read(p),/13 parâmetros/)});
check(()=>assert.throws(()=>read({...payload,parameters:{...parameters,extra:1}}),/13 parâmetros/));
check(()=>assert.throws(()=>read({...payload,parameters:{...parameters,demand_growth:30}}),/fora dos limites/));
check(()=>assert.throws(()=>read({...payload,parameters:{...parameters,demand_growth:-0.21}}),/fora dos limites/));
check(()=>assert.throws(()=>read({...payload,parameters:{...parameters,ramp_months:2.5}}),/inteiro/));
check(()=>assert.throws(()=>read({...payload,parameters:{...parameters,ramp_months:0}}),/fora dos limites/));
check(()=>assert.throws(()=>read({...payload,parameters:{...parameters,price_change:'0.05'}}),/numérico inválido/));
check(()=>assert.throws(()=>read({...payload,parameters:{...parameters,price_change:null}}),/numérico inválido/));
check(()=>assert.throws(()=>io.build({...input,parameters:{...parameters,price_change:Infinity}}),/numérico inválido/));
check(()=>assert.throws(()=>io.parse('{malformed',opts),/JSON inválido/));
check(()=>assert.throws(()=>io.parse('x'.repeat(io.MAX_LENGTH+1),opts),/16 KB/));
check(()=>assert.throws(()=>read(payload,{...opts,paramDefs:defs.slice(1)}),/incompatível/));
check(()=>assert.deepEqual(read({...payload,parameters:{...parameters,demand_growth:-.2,price_change:.2,ramp_months:12}}).parameters.demand_growth,-.2));
console.log(`${checks} verificações de importação/exportação de cenários: aprovadas.`);
