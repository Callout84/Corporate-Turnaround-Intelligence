"""Auditoria independente de fórmulas e evidências históricas contra SQLite.

Executar após o pipeline. Não modifica o banco de dados.
"""
from pathlib import Path
import argparse
import json
import sqlite3
import hashlib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT/'data/cti.sqlite'
ANALYTICS = ROOT/'data/analytics'

def run():
    out = {}
    with sqlite3.connect(f'file:{DB}?mode=ro', uri=True) as db:
        assert db.execute('PRAGMA integrity_check').fetchone() == ('ok',)
        assert db.execute('PRAGMA foreign_key_check').fetchall() == []
        rows = pd.read_sql_query('SELECT * FROM v_analytics ORDER BY company_id, period', db)
        assert len(rows) == 1420
        assert rows[['company_id','period']].duplicated().sum() == 0
        assert not rows.period.str.startswith('2027').any()
        assert rows.period.max() == '2026-11'
        formulas = {
            'net_revenue':rows.gross_revenue-rows.returns-rows.sales_tax,
            'cogs':rows.variable_cost+rows.logistic_cost+rows.inventory_loss,
            'opex':rows.fixed_cost+rows.payroll+rows.admin_cost,
            'gross_profit':rows.net_revenue-rows.cogs,
            'ebitda':rows.net_revenue-rows.cogs-rows.opex,
            'ebit':rows.net_revenue-rows.cogs-rows.opex-rows.depreciation,
            'ebt':rows.net_revenue-rows.cogs-rows.opex-rows.depreciation-rows.interest,
            'net_profit':rows.net_revenue-rows.cogs-rows.opex-rows.depreciation-rows.interest-rows.income_tax,
            'net_margin':rows.net_profit/rows.net_revenue,
            'gross_margin':rows.gross_profit/rows.net_revenue,
            'operating_margin':rows.ebit/rows.net_revenue,
            'ebitda_margin':rows.ebitda/rows.net_revenue,
            'current_assets':rows.inventory+rows.receivables+rows.cash+rows.other_current_assets,
            'total_assets':rows.current_assets+rows.noncurrent_assets,
            'working_capital':rows.current_assets-rows.current_liabilities,
            'current_ratio':rows.current_assets/rows.current_liabilities,
            'total_liabilities':rows.current_liabilities+rows.long_term_debt,
            'debt_ratio':rows.total_liabilities/rows.total_assets,
            'balance_difference':rows.total_assets-rows.total_liabilities-rows.equity,
            'break_even':rows.opex/rows.gross_margin.where(rows.gross_margin>0),
            'inventory_turnover':rows.cogs/((rows.inventory+rows.inventory_begin)/2),
        }
        errors={}
        for name,expected in formulas.items():
            actual=rows[name]
            atol=1e-8 if name in ('net_margin','gross_margin','operating_margin','ebitda_margin','current_ratio','debt_ratio','inventory_turnover') else .01
            np.testing.assert_allclose(actual,expected,atol=atol,rtol=1e-10,equal_nan=True,err_msg=name)
            errors[name]=float((actual-expected).abs().max(skipna=True))
        out['financial']={'rows':len(rows),'formulas':len(formulas),'values':len(rows)*len(formulas),'max_absolute_errors':errors}
        payload=json.loads((ANALYTICS/'payload.json').read_text())
        embedded=pd.DataFrame(payload['monthly']).rename(columns={'assets':'total_assets','total_debt':'total_liabilities'})
        subset=rows.merge(embedded,on=['company_id','period'],suffixes=('_db','_payload'),validate='one_to_one')
        assert len(subset)==len(rows)==len(embedded)
        for name in formulas: np.testing.assert_allclose(subset[name+'_db'],subset[name+'_payload'],atol=.01,rtol=1e-10,equal_nan=True,err_msg=name)
        out['payload']={'rows':len(subset),'fields':len(formulas),'values':len(subset)*len(formulas)}
        actuals=rows[['company_id','period','net_revenue','net_profit']]
        detail=pd.read_csv(ANALYTICS/'model_backtest_detail.csv')
        reported=pd.read_csv(ANALYTICS/'model_validation.csv')
        joined=detail.merge(actuals,on=['company_id','period'],validate='many_to_one')
        assert len(joined)==len(detail)
        expected=joined.net_revenue.where(joined.target=='revenue',joined.net_profit)
        np.testing.assert_allclose(joined.actual,expected,atol=.01,rtol=1e-10)
        assert (joined.period>joined.train_cutoff).all()
        metric_results=[]
        for _,row in reported.iterrows():
            sample=joined[(joined.split==row.split)&(joined.target==row.target)&(joined.model==row.model)]
            err=sample.actual-sample.prediction
            np.testing.assert_allclose(err,sample.error,atol=.01,rtol=1e-10)
            mae=err.abs().mean();rmse=np.sqrt((err**2).mean()); normalized=(err.abs()/sample.scale).mean()
            np.testing.assert_allclose([mae,rmse,normalized],[row.mae,row.rmse,row.normalized_mae],atol=1e-7,rtol=1e-10)
            assert len(sample)==row.n_predictions
            metric_results.append({'split':row.split,'target':row.target,'model':row.model,'n':len(sample),'MAE':mae,'RMSE':rmse,'normalized_MAE':normalized})
        for target in ('revenue','profit'):
            candidates=reported[(reported.split=='desenvolvimento')&(reported.target==target)]
            chosen=candidates.loc[candidates.normalized_mae.idxmin(),'model']
            assert candidates[candidates.selected].model.tolist()==[chosen]
        forecasts=pd.DataFrame(payload['forecasts'])
        assert len(forecasts)==240 and forecasts.period.min()=='2027-01' and forecasts.period.max()=='2027-12'
        for target in ('profit','revenue'):
            assert (forecasts[target+'_low']<=forecasts['forecast_'+target]).all()
            assert (forecasts[target+'_high']>=forecasts['forecast_'+target]).all()
        out['models']={'detail_rows':len(joined),'metric_groups':len(metric_results),'metric_values':len(metric_results)*3,'forecast_rows':len(forecasts),'metrics':metric_results}
        names={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='view'")}
        if 'v_territorial_monthly' in names:
            geo=pd.read_sql_query('SELECT * FROM v_territorial_monthly',db)
            agg=geo.groupby(['company_id','period'],as_index=False)[['net_revenue','net_profit']].sum()
            comp=rows.merge(agg,on=['company_id','period'],suffixes=('_financial','_territorial'),validate='one_to_one')
            assert len(comp)==len(rows)==len(agg)
            for name in ('net_revenue','net_profit'):
                np.testing.assert_allclose(comp[name+'_financial'],comp[name+'_territorial'],atol=.01,rtol=1e-10)
            out['territorial']={'rows':len(geo),'reconciled_months':len(comp),'values':len(comp)*2,'UFs':geo.uf.nunique(),'regions':geo.region.nunique()}
        else: out['territorial']={'not_run':'Territorial view not present'}
    out['database_sha256']=hashlib.sha256(DB.read_bytes()).hexdigest()
    out['html_sha256']=hashlib.sha256((ROOT/'index.html').read_bytes()).hexdigest()
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--report',type=Path,default=ROOT/'docs/sqlite_qa.json')
    args=p.parse_args()
    result=run()
    args.report.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:{x:y for x,y in v.items() if x!='metrics'} if isinstance(v,dict) else v for k,v in result.items()},ensure_ascii=False,indent=2))
