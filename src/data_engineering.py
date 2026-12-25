"""Pipeline reproduzível de dados empresariais inteiramente sintéticos.

Não usa empresas, observações ou fontes de mercado reais. O exercício de
correção usa um extrato de contingência simulado, propositalmente disponível
para as células corrompidas. Sem esse extrato, a limpeza falha explicitamente.
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd

PERIODS = pd.period_range("2021-01", "2026-11", freq="M").astype(str)
# setor, nomes fictícios, receita mensal inicial (mi), preço unitário, 
# participação insumos, logística, perdas, fixos, folha, administração, estoque
SECTORS = [
    ("Varejo", "Vértice Lojas (fictícia)", "Aurora Varejo (fictícia)", 2.6, 175, .47,.045,.02,.11,.14,.08,.45),
    ("Supermercados", "Grão Nobre Mercados (fictícia)", "Horizonte Cestas (fictícia)", 4.1, 125, .62,.026,.025,.062,.09,.045,.31),
    ("Indústria", "Ferrovia Moldes (fictícia)", "Nexo Componentes (fictícia)", 5.0, 730, .43,.048,.022,.11,.15,.072,.67),
    ("Logística", "Rota Prisma (fictícia)", "Via Névoa (fictícia)", 2.2, 420, .28,.20,.012,.13,.17,.065,.03),
    ("Tecnologia", "Senda Digital (fictícia)", "Quasar Sistemas (fictícia)", 1.6, 950, .16,.015,.005,.12,.34,.10,.025),
    ("Construção civil", "Aresta Obras (fictícia)", "Marco Cedro (fictícia)", 5.8, 8500, .45,.046,.025,.13,.14,.06,.70),
    ("Alimentação", "Tempero Lua (fictícia)", "Mesa Âmbar (fictícia)", 1.1, 55, .35,.05,.035,.16,.18,.085,.18),
    ("Comércio eletrônico", "Pulso Vendas (fictícia)", "Vitrine Órion (fictícia)", 3.2, 195, .47,.075,.018,.072,.105,.09,.47),
    ("Agronegócio", "Raiz Boreal (fictícia)", "Campo Íris (fictícia)", 3.9, 1400, .41,.075,.04,.11,.10,.07,.85),
    ("Farmácias", "Elixir Saúde (fictícia)", "Flor Alquimia (fictícia)", 2.0, 96, .52,.035,.022,.085,.13,.065,.55),
]
COMPANY_COLUMNS=["company_id","company_name","sector","size"]
MONTHLY_COLUMNS=[
    "company_id","period","gross_revenue","returns","sales_tax","variable_cost",
    "logistic_cost","inventory_loss","fixed_cost","payroll","admin_cost",
    "depreciation","interest","income_tax","inventory","inventory_begin","receivables",
    "cash","other_current_assets","noncurrent_assets","current_liabilities","long_term_debt",
    "equity","operational_cash_flow","investment","customers","suppliers","default_rate",
    "retention_rate","units_sold","price","productivity"]
SIGNED={"equity","operational_cash_flow"}
COUNTS={"customers","suppliers","units_sold"}

def generate(seed: int):
    rng = np.random.default_rng(seed)
    company_rows=[]; rows=[]
    def money(x):
        return round(float(max(x,0)), 2)
    for i,(sector,name1,name2,base,price0,vc,lc,il,fc,pay,adm,stock) in enumerate(SECTORS):
        for j,name in enumerate((name1,name2)):
            cid=f"E{i*2+j+1:03}"
            sz="Grande" if j else "Média"
            company_rows.append({"company_id":cid,"company_name":name,"sector":sector,"size":sz})
            scale=base*1e6*(1.40 if j else .86)*rng.uniform(.92,1.08)
            baseprice=price0*rng.uniform(.94,1.06)
            inv_prev=money(scale*stock)
            cash_prev=money(scale*.36)
            receivables_prev=money(scale*.55)
            debt0=scale*(1.1 if j else 2.2)
            long_debt_prev=money(debt0)
            cur_liab_prev=money(scale*.65)
            noncurrent_prev=money(scale*1.7)
            other_prev=money(scale*.12)
            for t,period in enumerate(PERIODS):
                month=(t%12)+1
                trend=(1+(.004 if j else .0025))**t
                # Pares contrastantes: empresa 1 deteriora gradualmente, empresa 2
                # apresenta expansão moderada. Picos de calendário são ilustrativos.
                squeeze=max(0,(t-24)/46) if not j else 0
                seasonal=1+(.11 if sector in ("Varejo","Comércio eletrônico","Alimentação") else .065)*np.cos(2*np.pi*(month-12)/12)
                if sector=="Agronegócio":
                    seasonal=1+.21*np.cos(2*np.pi*(month-5)/12)
                target=scale*trend*seasonal*(1-.18*squeeze)*rng.uniform(.94,1.06)
                price=money(baseprice*((1+.0028)**t)*rng.uniform(.985,1.015))
                units=max(1,round(target/price))
                gross=money(units*price)
                returns=money(gross*(.016+.021*squeeze+(.025 if sector=="Comércio eletrônico" else 0))*rng.uniform(.82,1.18))
                sales_tax=money((gross-returns)*(.065 if sector=="Tecnologia" else .082))
                net=gross-returns-sales_tax
                variable=money(net*(vc+.09*squeeze)*rng.uniform(.96,1.04))
                logistics=money(net*(lc+.028*squeeze)*rng.uniform(.90,1.10))
                loss=money(net*(il+.022*squeeze)*rng.uniform(.85,1.15))
                fixed=money(scale*fc*(1.003**t)*(1+.075*squeeze)*rng.uniform(.97,1.03))
                payroll=money(scale*pay*(1.0035**t)*(1+.04*squeeze)*rng.uniform(.97,1.03))
                admin=money(scale*adm*(1.003**t)*(1+.05*squeeze)*rng.uniform(.94,1.06))
                ebitda=net-variable-logistics-loss-fixed-payroll-admin
                depreciation=money(noncurrent_prev*.0125)
                investment=money(scale*(.023 if j else .014)*rng.uniform(.75,1.25))
                noncurrent=money(noncurrent_prev+investment-depreciation)
                long_debt=money(debt0*(1+.31*squeeze)*(.9975**t if j else 1.0015**t))
                interest=money((long_debt+cur_liab_prev*.3)*(.009+.0035*squeeze))
                pre_tax=ebitda-depreciation-interest
                tax=money(max(pre_tax,0)*.24)
                profit=pre_tax-tax
                inventory=money(net*stock*rng.uniform(.88,1.11)*(1+.35*squeeze))
                receivables=money(gross*(.45+.20*squeeze)*rng.uniform(.94,1.06))
                other=money(net*.12)
                cur_liab=money(net*(.55+.20*squeeze)*rng.uniform(.90,1.10))
                # CFO indireto simplificado: lucro + depreciação - variação do giro.
                cfo=round(profit+depreciation-(inventory-inv_prev)-(receivables-receivables_prev)-(other-other_prev)+(cur_liab-cur_liab_prev),2)
                # Caixa com reinvestimento, financiamento e distribuição/aporte residuais.
                # Fluxos patrimoniais adicionais não são detalhados, logo não é DFC completa.
                cash_target=scale*(.32+.05*j-.16*squeeze)*rng.uniform(.85,1.15)
                cash=money(cash_target)
                equity=round(cash+inventory+receivables+other+noncurrent-cur_liab-long_debt,2)
                row={"company_id":cid,"period":period,"gross_revenue":gross,"returns":returns,
                     "sales_tax":sales_tax,"variable_cost":variable,"logistic_cost":logistics,
                     "inventory_loss":loss,"fixed_cost":fixed,"payroll":payroll,"admin_cost":admin,
                     "depreciation":depreciation,"interest":interest,"income_tax":tax,"inventory":inventory,
                     "inventory_begin":inv_prev,"receivables":receivables,"cash":cash,"other_current_assets":other,
                     "noncurrent_assets":noncurrent,"current_liabilities":cur_liab,"long_term_debt":long_debt,
                     "equity":equity,"operational_cash_flow":cfo,"investment":investment,
                     "customers":max(1,round(units*rng.uniform(.42,.7))),
                     "suppliers":max(2,round(16+np.sqrt(scale/1e6)*15+4*j+rng.normal(0,2))),
                     "default_rate":round(float(np.clip(.018+.055*squeeze+rng.normal(0,.004),.003,.20)),4),
                     "retention_rate":round(float(np.clip(.79+.08*j-.14*squeeze+rng.normal(0,.016),.40,.97)),4),
                     "units_sold":units,"price":price,
                     "productivity":round(float(units/(max(1, payroll/5500))),2)}
                rows.append(row)
                inv_prev,cash_prev,receivables_prev,long_debt_prev,cur_liab_prev,noncurrent_prev,other_prev=inventory,cash,receivables,long_debt,cur_liab,noncurrent,other
    return pd.DataFrame(company_rows,columns=COMPANY_COLUMNS),pd.DataFrame(rows,columns=MONTHLY_COLUMNS)

def inject_faults(monthly,seed):
    raw=monthly.copy()
    raw.insert(0,"source_id",[f"L{x+1:05}" for x in range(len(raw))])
    # A forma de texto é intencional na zona raw.
    raw=raw.astype(object)
    rng=np.random.default_rng(seed+1701)
    chosen=iter(rng.choice(len(raw),size=30,replace=False))
    fixes=[]
    def inject(i,field,new,reason):
        fixes.append({"source_id":raw.at[i,"source_id"],"field":field,"original_value":raw.at[i,field],"issue":reason})
        raw.at[i,field]=new
    for _ in range(10):
        i=next(chosen)
        field=["gross_revenue","variable_cost","inventory","customers","default_rate"][_%5]
        inject(i,field,None,"valor ausente")
    for _ in range(6):
        i=next(chosen); p=raw.at[i,"period"]
        raw.at[i,"period"]=p[5:]+"/"+p[:4]
    for _ in range(5):
        i=next(chosen)
        raw.at[i,"gross_revenue"]=f"R$ {raw.at[i,'gross_revenue']:.2f}".replace(".",",")
    for _ in range(4):
        i=next(chosen); inject(i,"company_id","SEM_CADASTRO","chave órfã")
    for _ in range(5):
        i=next(chosen); inject(i,"gross_revenue",round(raw.at[i,"gross_revenue"]*15,2),"outlier injetado")
    raw=pd.concat([raw,raw.sample(12,random_state=int(seed)%2**32)],ignore_index=True)
    raw=raw.sample(frac=1,random_state=(int(seed)+1)%2**32).reset_index(drop=True)
    return raw,pd.DataFrame(fixes)

def clean(raw, companies, recovery):
    df=raw.copy(); audit=[]; changes=[]
    def log(issue,count,action,detail,stage="limpeza"):
        audit.append({"stage":stage,"issue":issue,"count":int(count),"action":action,"detail":detail})
    def change(sid,field,before,after,issue):
        changes.append({"source_id":sid,"field":field,"before":before,"after":after,"issue":issue})
    dups=df.duplicated()
    for sid in df.loc[dups,"source_id"]:
        change(sid,"linha","duplicada","removida","duplicidade exata")
    log("duplicidades exatas",dups.sum(),"remover cópia","Registro íntegro remanescente preservado")
    df=df.loc[~dups].copy()
    if df.source_id.duplicated().any(): raise ValueError("IDs de origem em conflito")
    orig=df.period.copy()
    df["period"]=df.period.map(lambda v: (str(v)[3:]+"-"+str(v)[:2]) if "/" in str(v) else str(v))
    dates=orig.ne(df.period)
    for i in df.index[dates]: change(df.at[i,"source_id"],"period",orig[i],df.at[i,"period"],"data padronizada")
    log("formato de data",dates.sum(),"padronizar","MM/YYYY convertido para YYYY-MM")
    nfmt=df.gross_revenue.astype(str).str.startswith("R$")
    for i in df.index[nfmt]:
        b=df.at[i,"gross_revenue"]; a=float(str(b).replace("R$ ","").replace(",","."))
        df.at[i,"gross_revenue"]=a; change(df.at[i,"source_id"],"gross_revenue",b,a,"tipo padronizado")
    log("formato monetário",nfmt.sum(),"padronizar","Texto monetário decimal convertido para número")
    for col in MONTHLY_COLUMNS[2:]: df[col]=pd.to_numeric(df[col],errors="coerce")
    # Detector operacional/financeiro de extrema inconsistência: receita e unidades*preço
    # têm vínculo contábil por construção, portanto desvio maior que 5% é suspeito.
    # Não corrige automaticamente; exige fonte auxiliar correspondente.
    suspect=(df.gross_revenue.notna() & ((df.gross_revenue-df.units_sold*df.price).abs()/(df.units_sold*df.price)>.05))
    orphan=~df.company_id.isin(companies.company_id)
    missing=int(df[MONTHLY_COLUMNS].isna().sum().sum())
    log("valores ausentes",missing,"detectar","Sem imputação por zero")
    log("chaves órfãs",orphan.sum(),"detectar","Comparação com cadastro mestre")
    log("outliers e inconsistências",suspect.sum(),"detectar","Receita difere de unidades x preço em mais de 5%")
    rec=recovery.set_index(["source_id","field"])
    if rec.index.has_duplicates: raise ValueError("Extrato de contingência possui chaves em conflito")
    def recover(i,col,reason):
        sid=df.at[i,"source_id"]; key=(sid,col)
        if key not in rec.index: raise ValueError(f"Extrato auxiliar ausente: {sid}/{col}")
        old=df.at[i,col]
        new=rec.loc[key,"original_value"]
        if col!="company_id": new=float(new)
        df.at[i,col]=new
        change(sid,col,old,new,reason)
    for i in df.index:
        for col in MONTHLY_COLUMNS:
            if pd.isna(df.at[i,col]): recover(i,col,"ausente recuperado")
        if orphan[i]: recover(i,"company_id","chave recuperada")
        if suspect[i]: recover(i,"gross_revenue","outlier reconciliado")
    log("recuperação de valores",missing+orphan.sum()+suspect.sum(),"reconciliar","Extrato de contingência sintético vinculado pelo source_id e campo")
    for col in COUNTS: df[col]=df[col].astype("int64")
    df=df.sort_values(["company_id","period"])[MONTHLY_COLUMNS].reset_index(drop=True)
    validate(companies,df)
    log("integridade final",len(df),"validar","Chave composta, cobertura, nulos, tipos, balanço e receita reconciliados",stage="validação")
    log("períodos parciais",20,"informar","Dados analíticos de 2026 até novembro (11 meses); dezembro não gerado",stage="metadados")
    return df,pd.DataFrame(audit),pd.DataFrame(changes)

def validate(companies, monthly):
    if list(companies.columns)!=COMPANY_COLUMNS or list(monthly.columns)!=MONTHLY_COLUMNS: raise ValueError("Colunas inesperadas")
    if len(companies)!=20 or companies.company_id.duplicated().any(): raise ValueError("Cadastro inválido")
    if len(monthly)!=len(companies)*len(PERIODS) or monthly.duplicated(["company_id","period"]).any(): raise ValueError("Cobertura ou chave inválida")
    if not set(monthly.company_id).issubset(set(companies.company_id)): raise ValueError("Chave órfã")
    if not set(monthly.period)==set(PERIODS) or monthly.groupby("company_id").period.nunique().min()!=len(PERIODS): raise ValueError("Períodos inválidos")
    if monthly.isna().any().any(): raise ValueError("Valores ausentes remanescentes")
    num=monthly[MONTHLY_COLUMNS[2:]]
    if not np.isfinite(num.to_numpy(dtype=float)).all(): raise ValueError("Valores não finitos")
    if (num.drop(columns=list(SIGNED))<0).any().any(): raise ValueError("Valores negativos proibidos")
    if (monthly[["default_rate","retention_rate"]]>1).any().any(): raise ValueError("Taxa fora de escala")
    assets=monthly.cash+monthly.inventory+monthly.receivables+monthly.other_current_assets+monthly.noncurrent_assets
    liabilities=monthly.current_liabilities+monthly.long_term_debt+monthly.equity
    if not np.allclose(assets,liabilities,rtol=0,atol=.011): raise ValueError("Balanço não fecha")
    if not np.allclose(monthly.gross_revenue,monthly.units_sold*monthly.price,rtol=0,atol=.011): raise ValueError("Receita diverge de unidades x preço")
    if ((monthly.returns+monthly.sales_tax)>monthly.gross_revenue).any(): raise ValueError("Dedução supera receita bruta")

def run_data(seed:int,out:Path):
    out=Path(out)
    for folder in ("raw","treated"): (out/folder).mkdir(parents=True,exist_ok=True)
    companies,truth=generate(seed)
    raw,recovery=inject_faults(truth,seed)
    # CSV é o ponto efetivo de entrada da etapa de tratamento.
    companies.to_csv(out/"raw"/"companies.csv",index=False)
    raw.to_csv(out/"raw"/"monthly_raw.csv",index=False)
    recovery.to_csv(out/"raw"/"recovery_extract.csv",index=False)
    companies=pd.read_csv(out/"raw"/"companies.csv")
    raw=pd.read_csv(out/"raw"/"monthly_raw.csv",low_memory=False)
    recovery=pd.read_csv(out/"raw"/"recovery_extract.csv",dtype={"original_value":str})
    monthly,audit,changes=clean(raw,companies,recovery)
    companies.to_csv(out/"treated"/"companies.csv",index=False)
    monthly.to_csv(out/"treated"/"monthly.csv",index=False,float_format="%.4f")
    audit.to_csv(out/"treated"/"audit.csv",index=False)
    changes.to_csv(out/"treated"/"transformation_log.csv",index=False)
    report={"natureza":"dados sintéticos — simulação educacional","seed":seed,
            "empresas":len(companies),"setores":companies.sector.nunique(),"periodo_inicio":PERIODS[0],"periodo_fim":PERIODS[-1],
            "2026":"parcial (jan–nov); dezembro não simulado","linhas_raw":len(raw),"linhas_tratadas":len(monthly),
            "nulos_remanescentes":int(monthly.isna().sum().sum()),"duplicidades_remanescentes":int(monthly.duplicated(["company_id","period"]).sum()),
            "transformacoes":len(changes),"limite":"extrato auxiliar recupera células corrompidas de propósito; não há fonte de mercado real",
            "validacoes":audit.to_dict(orient="records")}
    (out/"treated"/"quality_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    return companies,monthly,audit
