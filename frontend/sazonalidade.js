/* Heatmap de sazonalidade descritiva sobre dados fictícios. Sem dependências. */
(function(root){
  'use strict';
  const MONTHS=['Jan','Fev','Mar','Abr','Mai','Jun','Jul','Ago','Set','Out','Nov','Dez'];
  const METRICS={
    net_revenue:{label:'Receita líquida',unit:'reais (BRL)',currency:true,sequential:true},
    net_profit:{label:'Lucro líquido',unit:'reais (BRL)',currency:true,sequential:false},
    net_margin:{label:'Margem líquida',unit:'percentual (razão × 100)',currency:false,sequential:false}
  };
  const COLORS={panel:'#151F30',text:'#F8FAFC',grid:'#26374B',blue:'#38BDF8',green:'#10B981',red:'#F87171'};
  const money=new Intl.NumberFormat('pt-BR',{style:'currency',currency:'BRL',maximumFractionDigits:2});
  const percent=new Intl.NumberFormat('pt-BR',{style:'percent',minimumFractionDigits:1,maximumFractionDigits:2});
  const number=new Intl.NumberFormat('pt-BR',{maximumFractionDigits:2});
  const valid=v=>typeof v==='number' && Number.isFinite(v);
  const periodValid=p=>typeof p==='string' && /^\d{4}-(0[1-9]|1[0-2])$/.test(p);
  const escape=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
  const periodLabel=p=>p.slice(5)+'/'+p.slice(0,4);
  const key=(year,month)=>String(year)+'-'+String(month).padStart(2,'0');
  function prevPeriod(p){
    const y=Number(p.slice(0,4)),m=Number(p.slice(5));
    return m===1 ? key(y-1,12):key(y,m-1);
  }
  function prevYear(p){return key(Number(p.slice(0,4))-1,Number(p.slice(5)))}
  function valueLabel(v,meta){return !valid(v)?'n/d':meta.currency?money.format(v):percent.format(v)}
  function deltaLabel(v,prev,meta){
    if(!valid(v)||!valid(prev))return 'n/d no recorte';
    let delta=v-prev;
    if(Object.is(delta,-0))delta=0;
    const sign=delta>0?'+':delta<0?'−':'';
    return sign+(meta.currency?money.format(Math.abs(delta)):number.format(Math.abs(delta)*100)+' p.p.');
  }
  function short(v,meta){
    if(!meta.currency)return percent.format(v);
    const sign=v<0?'−':'';
    let a=Math.abs(v), div=1,suffix='';
    if(a>=1e9){div=1e9;suffix=' bi'}
    else if(a>=1e6){div=1e6;suffix=' mi'}
    else if(a>=1e3){div=1e3;suffix=' mil'}
    return sign+'R$ '+number.format(a/div)+suffix;
  }
  function colorScale(values,meta){
    // Profit and margin have a centered symmetric zero scale; hue alone never conveys sign:
    // colorbar ticks, tooltip and exact values expose the same semantics.
    const maxAbs=values.reduce((m,v)=>Math.max(m,Math.abs(v)),0);
    const bound=maxAbs|| (meta.currency?1:0.01);
    const sequential=meta.sequential && !values.some(v=>v<0);
    if(sequential){
      const colorscale=[[0,COLORS.panel],[0.35,'#164E63'],[0.7,'#0284C7'],[1,COLORS.blue]];
      const tickvals=[0,bound*0.5,bound];
      return {colorscale,zmin:0,zmax:bound,tickvals,ticktext:tickvals.map(v=>short(v,meta))};
    }
    const colorscale=[[0,COLORS.red],[0.35,'#9F495A'],[0.5,COLORS.panel],[0.65,'#146D59'],[1,COLORS.green]];
    const tickvals=[-bound,-bound*0.5,0,bound*0.5,bound];
    return {colorscale,zmin:-bound,zmax:bound,tickvals,ticktext:tickvals.map(v=>short(v,meta))};
  }
  function tooltip(period,value,meta,company,byPeriod){
    const get=p=>byPeriod.get(p);
    return '<b>'+escape(meta.label)+'</b><br>'+escape(company||'Empresa fictícia')+
      '<br>Período: '+escape(periodLabel(period))+
      '<br>Valor: '+escape(valueLabel(value,meta))+
      '<br>Unidade: '+escape(meta.unit)+
      '<br>Δ vs. mês anterior: '+escape(deltaLabel(value,get(prevPeriod(period)),meta))+
      '<br>Δ vs. mesmo mês do ano anterior: '+escape(deltaLabel(value,get(prevYear(period)),meta))+
      '<br>Dados sintéticos — simulação educacional';
  }
  /**
   * @param {Array<Object>} rows registros de uma empresa, com period YYYY-MM.
   * @param {Object} options metric, companyName, from, to; yearStart/yearEnd opcionais.
   * @returns {Object} trace e layout Plotly + contagem de observações e lacunas.
   */
  function build(rows,options={}){
    if(!Array.isArray(rows))throw new TypeError('rows deve ser um array');
    const metric=options.metric||'net_profit', meta=METRICS[metric];
    if(!meta)throw new RangeError('Indicador de sazonalidade não suportado: '+metric);
    const companyIds=new Set(rows.map(r=>r.company_id).filter(v=>v!==undefined&&v!==null));
    if(companyIds.size>1)throw new RangeError('Heatmap exige recorte de uma única empresa');
    if(rows.some(r=>!periodValid(r.period)))throw new RangeError('Período inválido; use YYYY-MM');
    const observedPeriods=rows.map(r=>r.period).sort();
    const start=options.from??observedPeriods[0]??'2021-01';
    const end=options.to??observedPeriods.at(-1)??'2026-11';
    if(!periodValid(start)||!periodValid(end)||start>end)throw new RangeError('Recorte inválido');
    const yearStart=options.yearStart??Number(start.slice(0,4));
    const yearEnd=options.yearEnd??Number(end.slice(0,4));
    if(!Number.isInteger(yearStart)||!Number.isInteger(yearEnd)||yearStart>yearEnd||yearEnd-yearStart>50)
      throw new RangeError('Faixa de anos inválida');
    const years=Array.from({length:yearEnd-yearStart+1},(_,i)=>String(yearStart+i));
    const company=options.companyName||rows.find(r=>r.company_name)?.company_name||
      (companyIds.size===1?[...companyIds][0]:'Empresa fictícia');
    const byPeriod=new Map();
    for(const row of rows){
      if(row.period<start||row.period>end)continue;
      if(byPeriod.has(row.period))throw new RangeError('Período duplicado no recorte: '+row.period);
      byPeriod.set(row.period,valid(row[metric])?row[metric]:null);
    }
    const values=[], z=[], descriptions=[];
    let outsideFilter=0, missingWithinFilter=0;
    for(const yr of years){
      const yearValues=[], yearHover=[];
      for(let m=1;m<=12;m++){
        const p=key(Number(yr),m), out=p<start||p>end;
        const val=!out&&valid(byPeriod.get(p))?byPeriod.get(p):null;
        yearValues.push(val);
        if(out)outsideFilter++;
        else if(val===null)missingWithinFilter++;
        if(val!==null){values.push(val);yearHover.push(tooltip(p,val,meta,company,byPeriod));}
        else yearHover.push(null);
      }
      z.push(yearValues); descriptions.push(yearHover);
    }
    const {colorscale,zmin,zmax,tickvals,ticktext}=colorScale(values,meta);
    const trace={
      type:'heatmap', name:meta.label, showlegend:true,
      x:MONTHS.slice(), y:years, z,
      customdata:descriptions, hovertemplate:'%{customdata}<extra></extra>',
      hoverongaps:false, connectgaps:false, xgap:2,ygap:2,
      colorscale,zmin,zmax,zauto:false,
      colorbar:{title:{text:meta.currency?'BRL':'%',side:'right',font:{size:10}},
        thickness:10,tickmode:'array',tickvals,ticktext,
        tickfont:{color:COLORS.text,size:10},outlinewidth:0,x:1.02}
    };
    const axis={type:'category',showgrid:false,zeroline:false,automargin:true,
      tickfont:{color:COLORS.text,size:10}};
    const layout={
      paper_bgcolor:COLORS.panel,plot_bgcolor:COLORS.panel,
      font:{family:'Inter, system-ui, sans-serif',color:COLORS.text,size:11},
      margin:{l:40,r:82,t:27,b:32},showlegend:true,legend:{orientation:'h',x:0,y:1.09,font:{size:9}},hovermode:'closest',
      xaxis:{...axis,categoryorder:'array',categoryarray:MONTHS,side:'bottom'},
      yaxis:{...axis,categoryorder:'array',categoryarray:years,autorange:'reversed'},
      autosize:true
    };
    return {data:[trace],layout,statistics:{
      observations:values.length,
      missing:outsideFilter+missingWithinFilter,
      outsideFilter,missingWithinFilter,
      min:values.length?Math.min(...values):null,max:values.length?Math.max(...values):null,
      metric,indicator:meta.label,unit:meta.unit,from:start,to:end
    }};
  }
  const api=Object.freeze({build,months:MONTHS.slice(),metrics:Object.keys(METRICS)});
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  root.CTISeasonality=api;
})(typeof globalThis!=='undefined'?globalThis:this);
