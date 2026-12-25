"""Verifica as cores semânticas e KPIs das 20 empresas com a base SQLite."""
from pathlib import Path
import hashlib,json,sqlite3,math
from playwright.sync_api import sync_playwright
from qa_browser import ROOT,browser_launch,block_remote,ready,no_overflow
def run():
    with sqlite3.connect(f"file:{ROOT/'data/cti.sqlite'}?mode=ro",uri=True) as db:
        db.row_factory=sqlite3.Row
        data=[dict(x) for x in db.execute("SELECT company_id,net_revenue,net_profit,net_margin,cogs,opex,depreciation,interest,income_tax FROM v_financial WHERE period='2026-11' ORDER BY company_id")]
    assert len(data)==20
    errors=[]; results=[]
    with sync_playwright() as p:
        b=browser_launch(p)
        ctx=b.new_context(viewport={'width':1920,'height':1080});ctx.route('**/*',block_remote)
        page=ctx.new_page();page.on('pageerror',lambda exc:errors.append(str(exc)))
        page.goto((ROOT/'index.html').as_uri(),wait_until='load'); ready(page)
        for r in data:
            page.locator('#company-filter').select_option(r['company_id'])
            page.wait_for_function("(id)=>state.company===id && document.querySelector('#chart-main')?.data?.length===4",arg=r['company_id'])
            page.wait_for_timeout(150)
            fin_color='#f87171' if r['net_profit']<0 else '#10b981'
            expect={'revenue':(r['net_revenue'],'#38bdf8'),
                'expenses':(sum(r[k] for k in ('cogs','opex','depreciation','interest','income_tax')),'#f87171'),
                'profit':(r['net_profit'],fin_color),'margin':(r['net_margin'],fin_color)}
            for key,(v,color) in expect.items():
                state=page.locator('#exec-'+key).evaluate("e=>({raw:Number(e.dataset.value),accent:e.closest('.kpi').style.getPropertyValue('--accent').trim().toLowerCase()})")
                assert math.isclose(state['raw'],v,abs_tol=1e-9 if key=='margin' else .01,rel_tol=1e-11),(r['company_id'],key,state,v)
                assert state['accent']==color,(r['company_id'],key,state,color)
            assert page.locator('#chart-waterfall').evaluate("e=>e.data[0].totals.marker.color.toLowerCase()")==fin_color
            assert page.locator('#chart-main').evaluate("e=>e.data[0].line.color.toLowerCase()")=='#38bdf8'
            assert page.locator('#chart-main').evaluate("e=>e.data[3].line.color.toLowerCase()")=='#f87171'
            assert page.locator('.status').first.inner_text().lower().find('prejuízo' if r['net_profit']<0 else 'positivo')>=0
            no_overflow(page,1920)
            results.append({'company_id':r['company_id'],'net_profit':r['net_profit'],'expected_sign_color':fin_color,'checks':12})
        # Further 1280×720 desktop size, no overflow, no clipped KPI.
        page.set_viewport_size({'width':1280,'height':720});page.locator('#reset-filters').click();ready(page);page.wait_for_timeout(700)
        dims=no_overflow(page,1280)
        page.screenshot(path=str(ROOT/'assets/qa-desktop-1280.png'))
        b.close()
    assert not errors,errors
    report={'company_count':len(results),'negative_count':sum(r['net_profit']<0 for r in results),'positive_count':sum(r['net_profit']>0 for r in results),'checks':sum(r['checks'] for r in results),'dimensions_1280':dims,'results':results,'errors':errors,'html_sha256':hashlib.sha256((ROOT/'index.html').read_bytes()).hexdigest()}
    (ROOT/'docs/semantic_colors_qa.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='results'},ensure_ascii=False,indent=2))
if __name__=='__main__':run()
