'use strict';
const assert=require('node:assert/strict');
const {test}=require('node:test');
const fs=require('node:fs');
const path=require('node:path');
const {build}=require('../frontend/sazonalidade.js');

const rows=[
  {company_id:'A',company_name:'Empresa <fictícia>',period:'2025-01',net_profit:-120,net_revenue:500,net_margin:-.24},
  {company_id:'A',company_name:'Empresa <fictícia>',period:'2026-01',net_profit:100,net_revenue:600,net_margin:.1666667},
  {company_id:'A',company_name:'Empresa <fictícia>',period:'2026-02',net_profit:0,net_revenue:700,net_margin:0},
  {company_id:'A',company_name:'Empresa <fictícia>',period:'2026-03',net_profit:null,net_revenue:800,net_margin:null}
];

test('matriz por ano e mês preserva mês ausente e lucro zero',()=>{
  const h=build(rows,{from:'2025-01',to:'2026-11'});
  assert.deepEqual(h.data[0].y,['2025','2026']);
  assert.equal(h.data[0].x.length,12);
  assert.equal(h.data[0].z[0][0],-120);
  assert.equal(h.data[0].z[1][0],100);
  assert.equal(h.data[0].z[1][1],0);
  assert.equal(h.data[0].z[1][2],null);
  assert.equal(h.data[0].z[1][11],null);
  assert.equal(h.statistics.observations,3);
  assert.equal(h.statistics.outsideFilter,1);
  assert.equal(h.statistics.missingWithinFilter,20);
  assert.equal(h.data[0].hoverongaps,false);
});
test('escala semântica e tooltip com contexto/comparação',()=>{
  const h=build(rows,{metric:'net_profit',from:'2025-01',to:'2026-11'});
  const t=h.data[0];
  assert.equal(t.zmin,-120);
  assert.equal(t.zmax,120);
  assert.equal(t.colorscale[0][1],'#F87171');
  assert.equal(t.colorscale.at(-1)[1],'#10B981');
  assert.match(t.customdata[1][0],/Empresa &lt;fictícia&gt;/);
  assert.match(t.customdata[1][0],/mesmo mês do ano anterior: \+R\$\s*220,00/);
  assert.match(t.customdata[1][1],/mês anterior: −R\$\s*100,00/);
  assert.match(t.customdata[1][0],/Dados sintéticos — simulação educacional/);
});
test('margem é razão decimal e variações em pontos percentuais',()=>{
  const h=build(rows,{metric:'net_margin',from:'2025-01',to:'2026-11'});
  assert.equal(h.data[0].z[0][0],-.24);
  assert.match(h.data[0].customdata[1][0],/16,67\s*%/);
  assert.match(h.data[0].customdata[1][0],/40,67 p\.p\./);
  assert.match(h.statistics.unit,/percentual/);
});
test('receita escala sequencial e recorte não inventa comparação anterior',()=>{
  const h=build(rows,{metric:'net_revenue',from:'2026-02',to:'2026-03'});
  assert.equal(h.data[0].zmin,0);
  assert.equal(h.data[0].colorscale.at(-1)[1],'#38BDF8');
  assert.equal(h.data[0].z[0][0],null);
  assert.equal(h.data[0].z[0][1],700);
  assert.match(h.data[0].customdata[0][1],/mês anterior: n\/d no recorte/);
  assert.match(h.data[0].customdata[0][2],/mês anterior: \+R\$\s*100,00/);
});
test('mistura de empresas, chaves duplicadas e valores inválidos não são ocultados',()=>{
  assert.throws(()=>build(rows.concat({...rows[0],company_id:'B'})),/única empresa/);
  assert.throws(()=>build(rows.concat(rows[0])),/duplicado/);
  assert.throws(()=>build([{period:'2026-13',net_profit:9}]),/Período inválido/);
  assert.throws(()=>build(rows,{metric:'unknown'}),/não suportado/);
  assert.equal(build([{period:'2026-01',net_profit:'9'}],{from:'2026-01',to:'2026-01'}).data[0].z[0][0],null);
});
test('payload atual: 71 meses x 20 empresas, dezembro 2026 não observável',()=>{
  const payload=JSON.parse(fs.readFileSync(path.join(__dirname,'../data/analytics/payload.json'),'utf8'));
  const companies=payload.companies;
  assert.equal(companies.length,20);
  for(const c of companies){
    const rs=payload.monthly.filter(r=>r.company_id===c.company_id);
    const h=build(rs,{metric:'net_revenue',companyName:c.company_name,from:'2021-01',to:'2026-11'});
    assert.equal(rs.length,71);
    assert.equal(h.data[0].z.length,6);
    assert.equal(h.statistics.observations,71);
    assert.equal(h.data[0].z[5][11],null);
    assert.equal(h.data[0].z[0][0],rs.find(r=>r.period==='2021-01').net_revenue);
  }
});
