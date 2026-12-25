"""Corporate Turnaround Intelligence | pipeline reproduzível (dados fictícios)."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
import tempfile
from pathlib import Path
from time import perf_counter
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parent

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()

def strict_records(df: pd.DataFrame) -> list[dict]:
    # JSON padrão: números reais, bool, nulos; sem NaN/Infinity.
    return json.loads(df.to_json(orient="records", date_format="iso", double_precision=12))

def write_json(path: Path, content) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(content, ensure_ascii=False, allow_nan=False, indent=2), encoding='utf-8')
    tmp.replace(path)

def export_excel(frames: dict[str, pd.DataFrame], target: Path) -> None:
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    tmp = target.with_name(target.stem + '.tmp.xlsx')
    with pd.ExcelWriter(tmp, engine='openpyxl') as writer:
        notes = pd.DataFrame({'Informação':['Natureza','Período histórico','Projeções','Unidades','Atenção','Autor'],
                              'Descrição':['Dados sintéticos — simulação educacional; empresas fictícias',
                                           'Janeiro/2021 a novembro/2026; 2026 incompleto',
                                           '2027 experimental; não representa mercado real',
                                           'BRL nominais; razões decimais, salvo unidades explícitas',
                                           'Campos vazios = não aplicável ou indisponível; não são zero',
                                           'Hewerson Francelino | Estudante de Data Science na Alura | assistência de IA']})
        notes.to_excel(writer, index=False, sheet_name='LEIA_ME')
        for sheet, frame in frames.items():
            frame.to_excel(writer, index=False, sheet_name=sheet[:31])
        for ws in writer.book.worksheets:
            ws.freeze_panes = 'A2'
            ws.auto_filter.ref = ws.dimensions
            for cell in ws[1]:
                cell.font = Font(color='F8FAFC', bold=True)
                cell.fill = PatternFill('solid', fgColor='1E3A5F')
                cell.alignment = Alignment(vertical='center', wrap_text=True)
            ws.row_dimensions[1].height = 30
            for i, col in enumerate(ws.iter_cols(), start=1):
                length = max(min(len(str(c.value or '')), 65) for c in list(col)[:80])
                ws.column_dimensions[get_column_letter(i)].width = min(max(length + 3, 14), 65)
    tmp.replace(target)

def main(seed: int = 42, reuse_data: bool = False, prepare_only: bool = False, reuse_models: bool = False) -> dict:
    from src.data_engineering import run_data
    from src.finance import compute_metrics, build_scenarios
    from src.models import run_models
    from src.database import build_db, query_df, load_dashboard_monthly, install_analytical_snapshot, ident
    from src.territorial import install_territorial, load_territorial, load_geography, load_geojson
    t0=perf_counter()
    data = ROOT / 'data'
    analytics = data / 'analytics'
    analytics.mkdir(parents=True, exist_ok=True)
    checkpoints = {}
    cache = data / 'data_checkpoint.json'
    data_code = ROOT / 'src/data_engineering.py'
    treated = data / 'treated'
    files = [treated/n for n in ('companies.csv','monthly.csv','audit.csv')]
    signature = {'seed': seed, 'generator_sha256': sha256(data_code)}
    can_reuse = False
    if reuse_data and cache.exists() and all(p.exists() for p in files):
        try:
            cached=json.loads(cache.read_text(encoding='utf-8'))
            can_reuse = isinstance(cached,dict) and cached.get('signature') == signature and cached.get('files') == {p.name: sha256(p) for p in files}
        except (OSError, ValueError):
            can_reuse=False
    if can_reuse:
        companies, monthly, audit = (pd.read_csv(p) for p in files)
    else:
        companies, monthly, audit = run_data(seed, data)
        if all(p.exists() for p in files):
            write_json(cache, {'signature': signature,'files': {p.name:sha256(p) for p in files}})
    checkpoints['engenharia']={'rows':len(monthly),'companies':len(companies),'reused':can_reuse}
    assert not monthly.duplicated(['company_id','period']).any()
    # Load synthetic ETL facts into a staging SQLite snapshot, then calculate ALL
    # indicators from queried facts. Re-use of model checkpoints remains exact
    # because the SQLite REAL values round-trip the original numeric inputs.
    with tempfile.TemporaryDirectory(dir=data, prefix='.cti_stage_') as staging:
        staging_db = Path(staging) / 'facts.sqlite'
        keys = monthly[['company_id', 'period']].copy()
        no_scenarios = pd.DataFrame(columns=['company_id', 'scenario'])
        build_db(staging_db, companies, monthly, keys, no_scenarios, audit)
        columns = ', '.join(map(ident, monthly.columns))
        sql_monthly = query_df(staging_db, f'SELECT {columns} FROM v_financial ORDER BY company_id, period')
        sql_monthly = sql_monthly.astype(monthly.dtypes)
        sql_companies = query_df(staging_db, 'SELECT * FROM companies ORDER BY company_id').astype(companies.dtypes)
        pd.testing.assert_frame_equal(sql_monthly, monthly.sort_values(['company_id', 'period']).reset_index(drop=True))
        pd.testing.assert_frame_equal(sql_companies, companies.sort_values('company_id').reset_index(drop=True))
        monthly, companies = sql_monthly, sql_companies
    metrics=compute_metrics(monthly, companies)
    scenarios=build_scenarios(metrics)
    assert len(metrics)==len(monthly)
    expected=metrics['gross_revenue']-metrics['returns']-metrics['sales_tax']-metrics['variable_cost']-metrics['logistic_cost']-metrics['inventory_loss']-metrics['fixed_cost']-metrics['payroll']-metrics['admin_cost']-metrics['depreciation']-metrics['interest']-metrics['income_tax']
    assert np.allclose(metrics['net_profit'],expected,rtol=1e-8,atol=.05), 'Falha na reconciliação da DRE'
    checkpoints['financeiro']={'rows':len(metrics),'scenarios':len(scenarios),'source':'SQLite facts → Python analytical formulas'}
    model_cache = data/'model_checkpoint.json'
    model_names = ('forecasts','model_validation','model_diagnostics','model_backtest_detail',
                   'model_band_calibration','monte_carlo_2027','model_explainability')
    model_files = [analytics/(name+'.csv') for name in model_names]
    model_signature = {'seed':seed, 'model_sha256':sha256(ROOT/'src/models.py'),
                       'metrics_sha256':hashlib.sha256(metrics.to_csv(index=False).encode('utf-8')).hexdigest()}
    model_reused = False
    if reuse_models and model_cache.exists() and all(p.exists() for p in model_files):
        try:
            cached=json.loads(model_cache.read_text(encoding='utf-8'))
            model_reused=isinstance(cached,dict) and cached.get('signature')==model_signature and cached.get('files')=={p.name:sha256(p) for p in model_files}
        except (OSError, ValueError):
            model_reused=False
    if model_reused:
        forecasts,validation,diagnostics=(pd.read_csv(p,encoding='utf-8-sig',float_precision='round_trip') for p in model_files[:3])
    else:
        forecasts, validation, diagnostics=run_models(metrics, seed, analytics)
    checkpoints['modelos']={'forecasts':len(forecasts),'validation_rows':len(validation),'diagnostics_rows':len(diagnostics),'reused':model_reused}
    # Model evidence remains byte-preserved in the checkpoint artifacts. Insert
    # model results in the same transaction as history/scenarios/territory.
    evidence = {}
    for name in ('model_backtest_detail', 'model_band_calibration', 'monte_carlo_2027', 'model_explainability'):
        p = analytics/(name+'.csv')
        if p.exists():
            evidence[name] = pd.read_csv(p, float_precision='round_trip')
    model_frames = {'model_forecasts':forecasts,'model_validation':validation,
                    'model_diagnostics':diagnostics, **evidence}
    def finalize(conn):
        install_analytical_snapshot(conn, list(metrics.columns), model_frames)
        install_territorial(conn)
    db = data/'cti.sqlite'
    build_db(db, companies, monthly, metrics, scenarios, audit, finalize=finalize)
    checkpoints['sqlite']={'sha256':sha256(db), 'historical_view':'v_dashboard_monthly',
                           'model_tables':list(model_frames)}

    # All report-facing frames now come from the final SQLite snapshot.
    sql_history = load_dashboard_monthly(db).astype(metrics.dtypes)
    pd.testing.assert_frame_equal(sql_history, metrics.reset_index(drop=True), check_exact=False, atol=1e-7, rtol=1e-12)
    sql_scenarios = query_df(db, 'SELECT * FROM scenarios ORDER BY rowid').astype(scenarios.dtypes)
    pd.testing.assert_frame_equal(sql_scenarios, scenarios.reset_index(drop=True),check_exact=False,atol=1e-7,rtol=1e-12)
    sql_models = {name:query_df(db, f'SELECT * FROM {ident(name)} ORDER BY rowid').astype(frame.dtypes) for name,frame in model_frames.items()}
    for name,frame in model_frames.items():
        pd.testing.assert_frame_equal(sql_models[name],frame.reset_index(drop=True),check_exact=False,atol=1e-7,rtol=1e-12)
    frames={'companies':query_df(db,'SELECT * FROM companies ORDER BY company_id'),
            'monthly':sql_history,'scenarios':sql_scenarios,
            'forecasts':sql_models['model_forecasts'],'validation':sql_models['model_validation'],
            'diagnostics':sql_models['model_diagnostics'],
            'audit':query_df(db,'SELECT stage,issue,count,action,detail FROM audit_log ORDER BY audit_id'),
            'territorial':load_territorial(db),'geography':load_geography(db)}
    checkpoints['territorial']={'rows':len(frames['territorial']),'allocations':len(frames['geography']),
                                'source':'v_territorial_monthly'}
    for name, frame in frames.items():
        frame.to_csv(analytics/(name+'.csv'), index=False, encoding='utf-8-sig')
    export_excel({**frames, **{name:sql_models[name] for name in evidence}}, data/'Corporate_Turnaround_Intelligence.xlsx')
    if all(p.exists() for p in model_files):
        write_json(model_cache,{'signature':model_signature,'files':{p.name:sha256(p) for p in model_files}})
    payload={key:strict_records(frame) for key,frame in frames.items()}
    if 'monte_carlo_2027' in sql_models:
        payload['monte_carlo']=strict_records(sql_models['monte_carlo_2027'])
    payload['geojson']=load_geojson(ROOT)
    payload['meta']={'seed':seed,'cutoff':'2026-11','start':'2021-01','history_2026':'parcial (jan–nov)','nature':'Dados sintéticos — simulação educacional','version':'1.0.0','release':'primeira versão pública','source':'SQLite'}
    write_json(analytics/'payload.json', payload)
    if not prepare_only:
        from src.dashboard import build_dashboard
        html=build_dashboard(payload,ROOT)
        checkpoints['dashboard']={'file':str(Path(html).relative_to(ROOT)), 'bytes':Path(html).stat().st_size,'sha256':sha256(Path(html))}
    checkpoints['exportacoes']={'csvs':len(frames),'xlsx':'data/Corporate_Turnaround_Intelligence.xlsx'}
    manifest={'seed':seed,'data_cutoff':'2026-11','status':'dados_preparados' if prepare_only else 'pipeline_concluido','stages':checkpoints,'elapsed_seconds':round(perf_counter()-t0,2)}
    write_json(data/'pipeline_manifest.json',manifest)
    print(json.dumps(manifest,ensure_ascii=False,indent=2))
    return manifest

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--seed',type=int,default=42)
    p.add_argument('--reuse-data',action='store_true',help='Reaproveita CSVs tratados somente se semente, código e hashes coincidirem.')
    p.add_argument('--reuse-models',action='store_true',help='Reaproveita previsões e evidências somente se histórico, código, semente e arquivos coincidirem.')
    p.add_argument('--prepare-only',action='store_true',help='Gera dados, indicadores, modelos e exportações, deixando a interface para depois.')
    args=p.parse_args()
    main(args.seed,args.reuse_data,args.prepare_only,args.reuse_models)
