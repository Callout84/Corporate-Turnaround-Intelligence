/* CTI v1.1 | portable simulator settings only. No network, no historical writes. */
(function (root) {
  'use strict';
  const FORMAT='cti-scenario', VERSION='1.1', NATURE='Dados sintéticos — Simulação educacional';
  const MAX_LENGTH=16*1024;
  const CHOICES=['conservador','moderado','otimista'];
  const TOP=['format','version','nature','company_id','base_period','scenario','parameters'];
  // Canonical parameter roster. Values are fractions except ramp_months (integer).
  // The parser uses the active UI definitions as its range authority.
  const KEYS=['demand_growth','price_change','production_cost_reduction','admin_reduction',
    'logistic_reduction','inventory_loss_reduction','default_reduction','interest_reduction',
    'productivity_gain','retention_gain','upfront_rate','monthly_cost_rate','ramp_months'];
  const own=(o,k)=>Object.prototype.hasOwnProperty.call(o,k);
  const object=o=>o!==null && typeof o==='object' && !Array.isArray(o);
  const exactKeys=(obj,keys)=>object(obj) && Object.keys(obj).length===keys.length && keys.every(k=>own(obj,k));
  function fail(message){throw new Error(message);}
  function validateMetadata(company_id, base_period, scenario){
    if(typeof company_id!=='string' || !/^[A-Za-z0-9_-]{1,40}$/.test(company_id)) fail('Identificador de empresa inválido.');
    if(typeof base_period!=='string' || !/^20\d{2}-(0[1-9]|1[0-2])$/.test(base_period)) fail('Período-base inválido. Use YYYY-MM.');
    if(!CHOICES.includes(scenario)) fail('Cenário inválido. Escolha conservador, moderado ou otimista.');
  }
  function definitions(paramDefs){
    if(!Array.isArray(paramDefs) || paramDefs.length!==KEYS.length) fail('Configuração dos controles incompatível com o arquivo.');
    const entries=paramDefs.map(def=>{
      if(!Array.isArray(def) || !KEYS.includes(def[0]) || typeof def[1]!=='string' || !Number.isFinite(def[3]) || !Number.isFinite(def[4]) || def[3]>def[4]) fail('Configuração dos controles inválida.');
      const [key,label,,min,max]=def;
      return [key,{label,min:key==='ramp_months'?min:min/100,max:key==='ramp_months'?max:max/100}];
    });
    const bounds=Object.fromEntries(entries);
    if(!exactKeys(bounds,KEYS)) fail('Configuração dos controles incompleta.');
    return bounds;
  }
  function validateParams(parameters, bounds){
    if(!exactKeys(parameters,KEYS)) fail('O arquivo deve conter exatamente os 13 parâmetros do simulador.');
    const clean={};
    for(const key of KEYS){
      const value=parameters[key], range=bounds?.[key], label=range?.label||key;
      if(typeof value!=='number' || !Number.isFinite(value)) fail('Valor numérico inválido: '+label+'.');
      if(key==='ramp_months' && !Number.isInteger(value)) fail('Prazo de implantação deve ser um número inteiro de meses.');
      if(range && (value<range.min || value>range.max)) fail('Valor fora dos limites do simulador: '+label+'.');
      clean[key]=value;
    }
    return clean;
  }
  function build({company_id,base_period,scenario,parameters,paramDefs}={}){
    validateMetadata(company_id,base_period,scenario);
    const clean=validateParams(parameters,paramDefs===undefined?undefined:definitions(paramDefs));
    return {format:FORMAT,version:VERSION,nature:NATURE,company_id,base_period,scenario,parameters:clean};
  }
  function parse(text,{company_id,base_period,paramDefs}={}){
    if(typeof text!=='string' || text.length>MAX_LENGTH) fail('Arquivo inválido ou maior que 16 KB.');
    let obj;
    try{obj=JSON.parse(text.replace(/^\uFEFF/,''));}catch(_){fail('JSON inválido. Selecione um arquivo de cenário exportado pelo CTI.');}
    if(!exactKeys(obj,TOP) || obj.format!==FORMAT || obj.version!==VERSION || obj.nature!==NATURE) fail('Arquivo incompatível. Use o formato de cenário educacional CTI v1.1.');
    validateMetadata(obj.company_id,obj.base_period,obj.scenario);
    if(obj.company_id!==company_id) fail('Este cenário pertence a outra empresa. Selecione a mesma empresa do arquivo antes de importá-lo.');
    if(obj.base_period!==base_period) fail('Período-base diferente da seleção atual. O histórico não será alterado.');
    // All values validated before a fresh object is returned to the caller.
    if(paramDefs===undefined) fail('Configuração dos controles incompatível com o arquivo.');
    return build({company_id:obj.company_id,base_period:obj.base_period,scenario:obj.scenario,
      parameters:obj.parameters,paramDefs});
  }
  const api=Object.freeze({build,parse,MAX_LENGTH});
  root.CTIScenarioIO=api;
  if(typeof module==='object' && module.exports) module.exports=api;
})(typeof globalThis==='object'?globalThis:this);
