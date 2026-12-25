"""Verificação independente de navegador. Executar após run.py.

    python -m pip install playwright
    python -m playwright install chromium
    python scripts/qa_browser.py
    CTI_CHROMIUM=/caminho/chromium python scripts/qa_browser.py
    python scripts/qa_browser.py --url http://127.0.0.1:8000/

A saída JSON distingue verificações executadas de falhas. Não depende de rede
para o HTML estático: a busca de origens externas é bloqueada no navegador.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import io
import json
import math
import os
import re
import sqlite3
from pathlib import Path
from typing import Callable
from playwright.sync_api import sync_playwright, Page

ROOT = Path(__file__).resolve().parents[1]
TABS = ['executive','companies','sector','finance','revenues','costs','cash',
        'attention','diagnosis','territorial','simulator','forecast','quality']


def browser_launch(p, binary=None):
    kwargs = {}
    binary = binary or os.environ.get('CTI_CHROMIUM')
    if binary:
        kwargs['executable_path'] = binary
    return p.chromium.launch(headless=True,
        args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu'], **kwargs)


def options(page: Page, selector: str) -> list[dict]:
    return page.locator(selector).evaluate("""e => Array.from(e.options).map(o =>
      ({value:o.value, text:o.textContent.trim(), disabled:o.disabled}))""")

def select_distinct(page: Page, selector: str, *, index=1):
    old = page.locator(selector).input_value()
    valid = [o['value'] for o in options(page, selector) if not o['disabled'] and o['value'] != old and o['value']]
    assert len(valid) >= index, f'{selector}: falta opção alternativa'
    new = valid[index-1]
    page.locator(selector).select_option(new)
    assert page.locator(selector).input_value() == new
    stable_backend(page)
    page.wait_for_timeout(250)
    return old, new

def stable_backend(page: Page):
    # Backend first paints the offline snapshot then re-renders after async query.
    # Wait for the exact selected request to complete before acting on the DOM.
    page.wait_for_function("typeof state !== 'undefined' && (state.mode!=='sqlite' || state.remoteKey===[state.company,state.from,state.to].join('|'))",timeout=20000)
    page.evaluate("() => window.CTI?.ready()")

def ready(page: Page):
    stable_backend(page)
    page.wait_for_function("""() => typeof Plotly !== 'undefined' &&
      !!document.querySelector('#chart-main')?.data?.length""", timeout=20000)

def chart_data(page: Page, selector='#chart-main'):
    return page.locator(selector).evaluate("""e => (e.data || []).map(t => ({
      name:t.name, x:Array.from(t.x || []), y:Array.from(t.y || []), visible:t.visible
    }))""")

def drawer(page: Page):
    return page.locator('body').get_attribute('data-drawer')=='true'

def reveal_nav(page: Page):
    # Drawer is collapsed by default on tablet/mobile, independent of desktop state.
    if page.evaluate('innerWidth') <= 1024 and not drawer(page):
        page.locator('#menu-toggle').click()
        assert drawer(page), 'Menu não abriu'
        page.wait_for_timeout(180)

def click_tab(page: Page, name: str):
    stable_backend(page)
    reveal_nav(page)
    target=page.locator(f'button[data-tab="{name}"]')
    target.scroll_into_view_if_needed()
    target.click()
    stable_backend(page)
    page.wait_for_timeout(180)
    assert target.get_attribute('aria-selected') in (None,'true') or target.get_attribute('aria-current') in ('page','true'), f'aba {name} não ativada'

def no_overflow(page: Page, expected: int):
    data = page.evaluate("""() => ({innerWidth, docWidth:document.documentElement.scrollWidth,
      bodyWidth:document.body.scrollWidth, docHeight:document.documentElement.scrollHeight})""")
    assert data['innerWidth'] == expected, data
    assert data['docWidth'] <= expected + 2 and data['bodyWidth'] <= expected + 2, data
    clipped=page.locator('.kpi .value:visible').evaluate_all("(els)=>els.filter(e=>e.scrollWidth>e.clientWidth+2).map(e=>e.innerText)")
    assert not clipped,('KPIs com texto cortado',clipped)
    return data

def block_remote(route):
    u=route.request.url
    if u.startswith(('file:', 'data:', 'blob:', 'http://127.0.0.1:', 'http://localhost:')):
        route.continue_()
    else:
        route.abort()


def run(args):
    width,height=args.width,args.height
    report = {'url': ('index.html (arquivo local)' if args.url.startswith('file:') else args.url), 'html_sha256': hashlib.sha256((ROOT/'index.html').read_bytes()).hexdigest(), 'desktop': f'{width}x{height}', 'tablet': '768x1024', 'mobile': '390x844', 'checks': [], 'errors': []}
    def check(name: str, func: Callable):
        try:
            details=func()
            report['checks'].append({'name':name,'status':'PASS','detail':details})
            print('PASS',name, str(details)[:250])
        except Exception as exc:
            report['checks'].append({'name':name,'status':'FAIL','detail':str(exc)})
            print('FAIL',name, str(exc)[:400])
    def errors(page):
        page.on('pageerror', lambda exc: report['errors'].append(str(exc)))
        page.on('console', lambda msg: report['errors'].append(msg.text) if msg.type == 'error' else None)
    payload_path=ROOT/'data/analytics/payload.json'
    payload=json.loads(payload_path.read_text(encoding='utf-8')) if payload_path.exists() else {}
    with sync_playwright() as p:
        browser=browser_launch(p,args.chromium)
        c=browser.new_context(viewport={'width':width,'height':height},accept_downloads=True)
        if not args.public: c.route('**/*',block_remote)
        page=c.new_page(); errors(page)
        def open_dashboard():
            response=page.goto(args.url, wait_until='load',timeout=30000)
            if response: assert response.ok, response.status
            ready(page)
            text=page.locator('body').inner_text()
            assert re.search(r'dados sintéticos',text,re.I)
            return {'title':page.title(),'traces':len(chart_data(page))}
        check('Carregamento e identificação de dados sintéticos',open_dashboard)
        if not report['checks'][-1]['status']=='PASS':
            browser.close()
            return report
        if width==1920 and height>=1080:
            def executive_above_fold():
                page.evaluate('window.scrollTo(0,0)')
                selectors=['#exec-revenue','#exec-expenses','#exec-profit','#exec-margin','#chart-main','#chart-waterfall','#chart-cost-pressure','#chart-territorial','#quick-profit']
                positions={sel:page.locator(sel).bounding_box() for sel in selectors}
                assert all(b and b['y']>=0 and b['y']+b['height']<=height+1 for b in positions.values()),positions
                return {'indicadores_e_gráficos_visíveis':len(positions),'viewport':f'{width}x{height}'}
            check('Leitura executiva Full HD: nove indicadores/gráficos sem rolagem',executive_above_fold)
        check('Responsividade desktop sem overflow horizontal',lambda:no_overflow(page,width))
        def palette():
            expected={'--bg':'#0b1120','--panel':'#151f30','--border':'#26374b','--blue':'#38bdf8','--green':'#10b981','--red':'#f87171','--yellow':'#fbbf24','--purple':'#a78bfa'}
            actual=page.evaluate("(keys)=>Object.fromEntries(keys.map(k=>[k,getComputedStyle(document.documentElement).getPropertyValue(k).trim().toLowerCase()]))",list(expected))
            assert actual==expected,(actual,expected)
            return actual
        check('Identidade visual: paleta definitiva',palette)
        def desktop_sidebar():
            button=page.locator('#menu-toggle')
            old=page.locator('body').get_attribute('data-nav')
            width0=page.locator('#sidebar').bounding_box()['width']
            assert old in ('expanded','collapsed')
            button.focus(); page.keyboard.press('Enter')
            page.wait_for_timeout(300)
            new=page.locator('body').get_attribute('data-nav')
            width1=page.locator('#sidebar').bounding_box()['width']
            assert new!=old and new in ('expanded','collapsed')
            assert abs(width1-width0)>40,(width0,width1)
            assert button.get_attribute('aria-expanded')==('true' if new=='expanded' else 'false')
            no_overflow(page,width)
            button.click(); page.wait_for_timeout(300)
            assert page.locator('body').get_attribute('data-nav')==old
            return {'estado_antes':old,'estado_depois':new,'larguras_px':[round(width0),round(width1)]}
        check('Menu lateral desktop: recolher, expandir e teclado',desktop_sidebar)
        def company_filter():
            orig=chart_data(page)
            old,new=select_distinct(page,'#company-filter')
            ready(page); changed=chart_data(page)
            assert orig != changed, 'Gráfico não reagiu à mudança de empresa'
            return {'antes':old,'depois':new,'pontos':len(changed[0]['x'])}
        check('Filtro de empresa atualiza gráfico',company_filter)
        def sector_filter():
            old,new=select_distinct(page,'#sector-filter')
            ready(page)
            selected=page.locator('#company-filter').input_value()
            crows=[x for x in payload.get('companies',[]) if x.get('company_id')==selected]
            if crows: assert crows[0].get('sector')==new, 'Empresa fora do setor'
            return {'antes':old,'depois':new,'empresa':selected}
        check('Filtro de setor e associação de empresas',sector_filter)
        def period_filter():
            orig=chart_data(page)
            old,new=select_distinct(page,'#start-filter')
            ready(page)
            after=chart_data(page)
            assert orig!=after,'Série não reagiu ao início do período'
            return {'inicio_antigo':old,'inicio_novo':new,'pontos':len(after[0]['x'])}
        check('Filtro de período atualiza série',period_filter)
        def reset():
            page.locator('#reset-filters').click(); ready(page)
            return {sel:page.locator(sel).input_value() for sel in ['#sector-filter','#company-filter','#start-filter','#end-filter']}
        check('Restaurar filtros',reset)

        def compare_chart():
            company=page.locator('#company-filter').input_value()
            start=page.locator('#start-filter').input_value()
            end=page.locator('#end-filter').input_value()
            rows=sorted([r for r in payload['monthly'] if r['company_id']==company and start<=r['period']<=end],
                        key=lambda r:r['period'])
            traces=chart_data(page)
            assert len(traces)==4
            for t,key in zip(traces,['net_revenue','ebitda','net_profit','total_expenses']):
                assert t['x']==[r['period'] for r in rows], (key,t['x'])
                assert len(t['y'])==len(rows)
                assert all(math.isclose(v,r['net_revenue']-r['net_profit'] if key=='total_expenses' else r[key],rel_tol=1e-11,abs_tol=.01) for v,r in zip(t['y'],rows)),key
            return {'empresa':company,'periodos':len(rows),'pontos_conferidos':len(rows)*4}
        check('Correspondência das séries com payload analítico',compare_chart)
        def executive_financial():
            company=page.locator('#company-filter').input_value()
            start,end=(page.locator(k).input_value() for k in ('#start-filter','#end-filter'))
            with sqlite3.connect(f"file:{ROOT/'data/cti.sqlite'}?mode=ro",uri=True) as conn:
                conn.row_factory=sqlite3.Row
                data=conn.execute('SELECT * FROM v_financial WHERE company_id=? AND period BETWEEN ? AND ? ORDER BY period',(company,start,end)).fetchall()
            r=data[-1]
            total=r['cogs']+r['opex']+r['depreciation']+r['interest']+r['income_tax']
            expected={'revenue':r['net_revenue'],'expenses':total,'profit':r['net_profit'],'margin':r['net_margin']}
            assert math.isclose(r['net_revenue']-total,r['net_profit'],abs_tol=.01)
            for key,v in expected.items():
                elem=page.locator('#exec-'+key)
                raw=elem.get_attribute('data-value')
                assert raw is not None and math.isclose(float(raw),v,rel_tol=1e-10,abs_tol=1e-9 if key=='margin' else .01),(key,raw,v)
            waterfall=page.locator('#chart-waterfall').evaluate('e=>({y:Array.from(e.data[0].y),colors:{increase:e.data[0].increasing.marker.color,decrease:e.data[0].decreasing.marker.color,total:e.data[0].totals.marker.color}})')
            y=[r['net_revenue'],-r['cogs'],-r['opex'],-r['depreciation'],-r['interest'],-r['income_tax'],r['net_profit']]
            assert len(waterfall['y'])==len(y) and all(math.isclose(v,w,abs_tol=.01,rel_tol=1e-10) for v,w in zip(y,waterfall['y']))
            assert waterfall['colors']['total'].lower()==('#f87171' if r['net_profit']<0 else '#10b981')
            assert waterfall['colors']['increase'].lower()=='#38bdf8' and waterfall['colors']['decrease'].lower()=='#f87171'
            cost_data=page.locator('#chart-cost-pressure').evaluate('e=>Array.from(e.data[0].x||[])')
            expected_costs=sorted(r[k] for k in ('variable_cost','logistic_cost','inventory_loss','fixed_cost','payroll','admin_cost'))
            assert len(cost_data)==6 and all(math.isclose(v,w,abs_tol=.01,rel_tol=1e-10) for v,w in zip(cost_data,expected_costs)),(cost_data,expected_costs)
            sparklines=page.locator('.kpi svg').count()
            assert sparklines>=4, sparklines
            return {'empresa':company,'base':r['period'],'indicadores':expected,'waterfall':waterfall,'sparklines':sparklines,'cost_values_checked':len(cost_data)}
        check('Indicadores executivos, sparklines e waterfall: fórmulas e cores a partir do SQLite',executive_financial)
        def map_check():
            def compare_map():
                company=page.locator('#company-filter').input_value()
                start,end=(page.locator(k).input_value() for k in ('#start-filter','#end-filter'))
                with sqlite3.connect(f"file:{ROOT/'data/cti.sqlite'}?mode=ro",uri=True) as conn:
                    expected=dict(conn.execute('SELECT uf,SUM(net_revenue) FROM v_territorial_monthly WHERE company_id=? AND period BETWEEN ? AND ? GROUP BY uf',(company,start,end)).fetchall())
                    total=conn.execute('SELECT SUM(net_revenue) FROM v_financial WHERE company_id=? AND period BETWEEN ? AND ?',(company,start,end)).fetchone()[0]
                assert expected and math.isclose(sum(expected.values()),total,rel_tol=1e-10,abs_tol=.01)
                stable_backend(page)
                page.wait_for_function("document.querySelector('#chart-territorial')?.data?.some(t=>t.meta?.uf)",timeout=10000)
                data=page.locator('#chart-territorial').evaluate("""e=>e.data.filter(t=>t.meta?.uf).map(t=>({meta:t.meta,x:Array.from(t.x||[]),y:Array.from(t.y||[]),type:t.type,fill:t.fill}))""")
                actual={}
                for trace in data:
                    assert trace['type']=='scatter',trace['type']
                    assert len(trace['x'])==len(trace['y']) and len(trace['x'])>=3, trace['meta']
                    actual[trace['meta']['uf']]=trace['meta']['net_revenue']
                assert len(actual)>=len(expected)
                assert set(expected).issubset(actual),(expected,actual)
                for uf,v in actual.items():
                    if uf not in expected: assert v is None or v==0,(uf,v)
                    else:
                        exp=expected[uf]
                        assert math.isclose(v,exp,abs_tol=.01,rel_tol=1e-10),(uf,v,exp)
                assert math.isclose(sum(v or 0 for v in actual.values()),total,rel_tol=1e-10,abs_tol=.01)
                return {'empresa':company,'inicio':start,'fim':end,'UFs':len(expected),'UFs_mapa':len(actual),'total':total}
            initial=compare_map()
            select_distinct(page,'#company-filter')
            alternate=compare_map()
            page.locator('#end-filter').select_option('2026-09')
            changed=compare_map()
            assert initial['empresa']!=alternate['empresa']
            assert alternate['fim']!=changed['fim']
            click_tab(page,'territorial'); regional=compare_map()
            assert page.locator('#territorial-table').is_visible()
            map_plot=page.locator('#chart-territorial')
            map_plot.scroll_into_view_if_needed();map_plot.hover()
            legend=map_plot.locator('.legendtoggle').first
            assert legend.is_visible()
            group_before=map_plot.evaluate("e=>e.data.filter(t=>t.meta?.uf && t.legendgroup===e.data.find(t=>t.showlegend===true).legendgroup).map(t=>t.visible)")
            legend.click();page.wait_for_timeout(500)
            group_hidden=map_plot.evaluate("e=>e.data.filter(t=>t.meta?.uf && t.legendgroup===e.data.find(t=>t.showlegend===true).legendgroup).map(t=>t.visible)")
            assert group_before and group_hidden and all(v in (False,'legendonly') for v in group_hidden),(group_before,group_hidden)
            legend.click();page.wait_for_timeout(500)
            map_plot.hover()
            target=map_plot.locator('.modebar-btn[data-title*="PNG"],.modebar-btn[data-title*="png"]').first
            with page.expect_download(timeout=10000) as ev: target.click()
            image=ev.value.path().read_bytes()
            assert image[:8]==b'\x89PNG\r\n\x1a\n'
            if args.screenshot:
                page.locator('#chart-territorial').scroll_into_view_if_needed()
                page.screenshot(path=str(ROOT/'assets/qa-territorial.png'))
            click_tab(page,'executive');page.locator('#reset-filters').click();ready(page)
            return {'executivo':initial,'empresa_alternativa':alternate,'período_alternativo':changed,'aba_territorial':regional,'tabela':True,'legenda_grupo':len(group_hidden),'map_png_bytes':len(image)}
        check('Mapa territorial: UFs, valores SQLite e filtros sincronizados',map_check)
        def quick_sim():
            # Test older historical month, not just fixed November.
            page.locator('#start-filter').select_option('2025-01')
            page.locator('#end-filter').select_option('2025-10')
            ready(page)
            slider=page.locator('#quick-demand_growth')
            assert slider.is_visible()
            before=float(page.locator('#quick-profit').get_attribute('data-value'))
            slider.focus();page.keyboard.press('End');page.wait_for_timeout(180)
            after=float(page.locator('#quick-profit').get_attribute('data-value'))
            assert before!=after
            admin=page.locator('#quick-admin_reduction')
            admin.focus();page.keyboard.press('End');page.wait_for_timeout(180)
            after2=float(page.locator('#quick-profit').get_attribute('data-value'))
            assert after2!=after
            params=page.evaluate('({...simParams})')
            company=page.locator('#company-filter').input_value()
            import sys
            if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
            from src.finance import simulate_scenario
            with sqlite3.connect(f"file:{ROOT/'data/cti.sqlite'}?mode=ro",uri=True) as conn:
                conn.row_factory=sqlite3.Row
                base=dict(conn.execute('SELECT * FROM v_analytics WHERE company_id=? AND period=?',(company,'2025-10')).fetchone())
            expected=simulate_scenario(base,params)['projected_net_profit']
            assert math.isclose(after2,expected,abs_tol=.01,rel_tol=1e-11),(after2,expected)
            page.locator('[data-jump=simulator]').first.click();page.wait_for_timeout(250)
            assert page.evaluate("state.tab")=='simulator'
            advanced=float(page.locator('#sim-profit').get_attribute('data-value'))
            assert math.isclose(after2,advanced,abs_tol=.01,rel_tol=1e-11)
            assert page.evaluate("simBase().period")=='2025-10'
            click_tab(page,'executive');page.locator('#reset-filters').click();ready(page)
            return {'empresa':company,'base':'2025-10','resultado_moderado':before,'apos_receita':after,'apos_admin':after2,'resultado_python':expected,'resultado_avancado':advanced}
        check('Simulador rápido e avançado sincronizados no período histórico selecionado',quick_sim)
        def tooltip():
            page.locator('#chart-main').scroll_into_view_if_needed()
            page.locator('#chart-main').evaluate("""e => Plotly.Fx.hover(e,[{curveNumber:0,pointNumber:0}])""")
            page.wait_for_timeout(180)
            s=page.locator('#chart-main .hoverlayer').text_content() or ''
            assert len(s.strip())>3, 'Tooltip vazio'
            page.locator('#chart-main').evaluate('e => Plotly.Fx.unhover(e)')
            return s[:350]
        check('Tooltip do Plotly',tooltip)
        def legend():
            e=page.locator('#chart-main .legendtoggle').first
            assert e.is_visible()
            before=chart_data(page)[0].get('visible')
            e.click(); page.wait_for_timeout(450)
            after=chart_data(page)[0].get('visible')
            assert after=='legendonly' or after is False, f'Visibilidade não alterada: {before} -> {after}'
            e.click(); page.wait_for_timeout(450)
            return {'before':before,'after':after,'restored':chart_data(page)[0].get('visible')}
        check('Legenda clicável alterna série',legend)
        def zoom():
            chart=page.locator('#chart-main')
            chart.scroll_into_view_if_needed(); chart.hover()
            before=chart.evaluate('e=>e._fullLayout.xaxis.range.slice()')
            # Make an actual zoom gesture by dragging inside the Plotly cartesian area.
            drag=page.locator('#chart-main .nsewdrag').first.bounding_box()
            assert drag and drag['width']>100 and drag['height']>60,drag
            x=drag['x']; y=drag['y']; w=drag['width']; h=drag['height']
            page.mouse.move(x+w*.20,y+h*.2); page.mouse.down()
            page.mouse.move(x+w*.75,y+h*.8,steps=12); page.mouse.up()
            page.wait_for_timeout(350)
            after=chart.evaluate('e=>e._fullLayout.xaxis.range.slice()')
            assert before!=after, (before,after)
            chart.hover()
            reset=page.locator('#chart-main .modebar-btn[data-title*="Reset axes"], #chart-main .modebar-btn[data-title*="Reset Axes"]').first
            assert reset.count(),'Botão redefinir eixos ausente'
            reset.click(); page.wait_for_timeout(350)
            restored=chart.evaluate('e=>e._fullLayout.xaxis.range.slice()')
            assert restored==before,(restored,before)
            return {'antes':before,'zoom':after,'restaurado':restored}
        check('Zoom por arraste e redefinição dos eixos',zoom)
        def png():
            page.locator('#chart-main').hover()
            target=page.locator('#chart-main .modebar-btn[data-title*="PNG"], #chart-main .modebar-btn[data-title*="png"]').first
            assert target.count(), 'Botão PNG não localizado'
            with page.expect_download(timeout=10000) as ev: target.click()
            download=ev.value
            path=download.path()
            assert path.read_bytes()[:8]==b'\x89PNG\r\n\x1a\n'
            return {'file':download.suggested_filename,'bytes':path.stat().st_size}
        check('Exportação PNG pelo Plotly',png)
        def csv_export():
            page.locator('#export-csv').scroll_into_view_if_needed()
            with page.expect_download(timeout=10000) as ev: page.locator('#export-csv').click()
            download=ev.value
            raw=download.path().read_text(encoding='utf-8-sig')
            header=raw.splitlines()[0]
            delimiter=max([',',';','\t'],key=lambda d:header.count(d))
            rows=list(csv.reader(io.StringIO(raw),delimiter=delimiter))
            assert len(rows)>1 and len(rows[0])>3, 'CSV vazio ou sem colunas'
            assert all(len(row)==len(rows[0]) for row in rows), 'CSV irregular'
            company=page.locator('#company-filter').input_value()
            start=page.locator('#start-filter').input_value(); end=page.locator('#end-filter').input_value()
            expected=[r for r in payload['monthly'] if r['company_id']==company and start<=r['period']<=end]
            assert len(rows)-1==len(expected), (len(rows)-1,len(expected))
            fields=rows[0]
            values=[dict(zip(fields,line)) for line in rows[1:]]
            expected_by_period={r['period']:r for r in expected}
            for item in values:
                period=item['period']
                assert period in expected_by_period and item['company_id']==company
                for k in ('net_revenue','net_profit','ebitda'):
                    assert math.isclose(float(item[k]),expected_by_period[period][k],abs_tol=.01,rel_tol=1e-11)
            return {'file':download.suggested_filename,'rows':len(rows)-1,'cols':len(rows[0]),'header':rows[0][:8]}
        check('Exportação CSV do recorte',csv_export)
        for name in TABS:
            def tab(name=name):
                click_tab(page,name)
                active=page.locator(f'button[data-tab="{name}"]')
                attr=active.get_attribute('aria-selected')
                assert attr is None or attr=='true', f'{name}: aria-selected={attr}'
                data=page.locator('body').inner_text()
                assert 'dados sintéticos' in data.lower()
                chart_states=page.locator('.js-plotly-plot:visible').evaluate_all("""els=>els.map(e=>({id:e.id,traces:(e.data||[]).length,hasModebar:!!e.querySelector('.modebar-btn'),hoverable:(e.data||[]).some(t=>t.hovertemplate||t.hovertext||t.text||t.hoverinfo)}))""")
                for plot in chart_states:
                    assert plot['traces']>0 and plot['hasModebar'],plot
                return {'tab':name,'visible_plots':len(chart_states),'plot_checks':chart_states}
            check(f'Módulo: {name}',tab)
        def single_series_legends():
            tested=[]
            # One or both single-series charts in the relevant modules;
            # actual mouse toggles, not just checking legend markup.
            for tab,ident in [('executive','chart-waterfall'),('companies','chart-compare'),('companies','chart-margin'),
                              ('sector','chart-compare'),('revenues','chart-heatmap'),('diagnosis','chart-driver'),
                              ('simulator','chart-sim'),('attention','chart-anomaly'),('territorial','chart-territorial-region'),('costs','chart-costsplit')]:
                click_tab(page,tab)
                chart=page.locator('#'+ident)
                chart.scroll_into_view_if_needed()
                legend=chart.locator('.legendtoggle').first
                assert legend.is_visible(),(tab,ident)
                legend.click();page.wait_for_timeout(450)
                if ident=='chart-costsplit':
                    hidden=chart.evaluate('e=>Array.from(e.layout.hiddenlabels||[])')
                    assert len(hidden)==1,(tab,ident,hidden)
                else:
                    hidden=chart.evaluate('e=>e.data[0].visible')
                    assert hidden in (False,'legendonly'),(tab,ident,hidden)
                legend.click();page.wait_for_timeout(450)
                if ident=='chart-costsplit':
                    visible=chart.evaluate('e=>Array.from(e.layout.hiddenlabels||[])')
                    assert not visible,(tab,ident,visible)
                else:
                    visible=chart.evaluate('e=>e.data[0].visible')
                    assert visible in (None,True), (tab,ident,visible)
                tested.append({'module':tab,'chart':ident,'hide':hidden,'restored':visible})
            click_tab(page,'executive')
            return tested
        check('Legendas funcionais: 10 verificações em gráficos de série única',single_series_legends)
        def rankings():
            start,end=(page.locator(k).input_value() for k in ('#start-filter','#end-filter'))
            results=[]
            for tab,field in [('companies','company_name'),('sector','sector')]:
                groups={}
                scope=page.locator('#sector-filter').input_value()
                for r in payload['monthly']:
                    if not start<=r['period']<=end:continue
                    if tab=='companies' and scope!='all' and r['sector']!=scope:continue
                    g=groups.setdefault(r[field],{'profit':0,'revenue':0})
                    g['profit']+=r['net_profit'];g['revenue']+=r['net_revenue']
                click_tab(page,tab)
                for mode in ('profit_asc','profit_desc','revenue_desc','margin_desc'):
                    page.locator('#ranking-order').select_option(mode)
                    page.wait_for_timeout(180)
                    metric,direction=mode.rsplit('_',1)
                    order=sorted(groups,key=lambda name:(groups[name][metric] if metric!='margin' else groups[name]['profit']/groups[name]['revenue']),reverse=direction=='desc')
                    displayed=page.locator('#chart-compare').evaluate('e=>Array.from(e.data[0].y)')
                    assert displayed==order,(mode,tab,displayed,order)
                    results.append({'module':tab,'order':mode,'top':displayed[0]})
            return results
        check('Ranking de empresas/setores: quatro ordenações verificadas',rankings)
        def heatmap():
            click_tab(page,'executive')
            page.locator('#start-filter').select_option('2021-01')
            page.locator('#end-filter').select_option('2026-11')
            click_tab(page,'revenues')
            company=page.locator('#company-filter').input_value()
            expected={r['period']:r for r in payload['monthly'] if r['company_id']==company}
            checks=0
            for metric in ('net_profit','net_revenue','net_margin'):
                page.locator('#heatmap-metric').select_option(metric)
                page.wait_for_timeout(220)
                chart=page.locator('#chart-heatmap')
                trace=chart.evaluate('e=>({x:Array.from(e.data[0].x),y:Array.from(e.data[0].y),z:Array.from(e.data[0].z).map(r=>Array.from(r))})')
                assert len(trace['y'])==6 and len(trace['x'])==12,trace
                for year,z in zip(trace['y'],trace['z']):
                    for m,v in enumerate(z,1):
                        period=f'{year}-{m:02d}'
                        if period=='2026-12': assert v is None,('Dez/2026 deve ser nulo',metric,v)
                        else:
                            assert period in expected and math.isclose(v,expected[period][metric],abs_tol=.01 if metric!='net_margin' else 1e-9,rel_tol=1e-11),(metric,period,v)
                            checks+=1
            if args.screenshot:
                chart.scroll_into_view_if_needed()
                page.screenshot(path=str(ROOT/'assets/qa-heatmap.png'))
            click_tab(page,'executive'); page.locator('#reset-filters').click(); ready(page)
            return {'empresa':company,'metricas':3,'celulas_conferidas':checks,'dez_2026_nulos':3}
        check('Heatmap mensal: 2021–2026, três métricas, dez/2026 nulo',heatmap)
        def import_csv():
            click_tab(page,'quality')
            company=page.locator('#company-filter').input_value()
            start=page.locator('#start-filter').input_value(); end=page.locator('#end-filter').input_value()
            n=len(payload['monthly']); row=next(r for r in payload['monthly'] if r['company_id']==company and r['period']==end)
            headers='company_id,period,net_revenue,net_profit'+chr(10)
            line=f"{row['company_id']},{row['period']},{row['net_revenue']},{row['net_profit']}"+chr(10)
            data=page.locator('#import-file')
            result=page.locator('#import-result')
            data.set_input_files({'name':'recorte-valido.csv','mimeType':'text/csv','buffer':(headers+line).encode('utf-8')})
            page.locator('#import-csv').click()
            page.wait_for_function("document.querySelector('#import-result').dataset.status==='valid'",timeout=6000)
            valid_text=result.inner_text()
            # Alter one verified financial value, then reject the same valid key.
            bad=f"{row['company_id']},{row['period']},{row['net_revenue']+1000},{row['net_profit']}"+chr(10)
            data.set_input_files({'name':'recorte-invalido.csv','mimeType':'text/csv','buffer':(headers+bad).encode('utf-8')})
            page.locator('#import-csv').click()
            page.wait_for_function("document.querySelector('#import-result').dataset.status==='invalid'",timeout=6000)
            invalid_text=result.inner_text()
            data.set_input_files({'name':'recorte-duplicado.csv','mimeType':'text/csv','buffer':(headers+line+line).encode('utf-8')})
            page.locator('#import-csv').click()
            page.wait_for_function("document.querySelector('#import-result').dataset.status==='invalid' && /duplic/i.test(document.querySelector('#import-result').textContent)",timeout=6000)
            duplicate_text=result.inner_text()
            assert page.evaluate('D.monthly.length')==n
            actual=page.evaluate("([id,period])=>D.monthly.find(r=>r.company_id===id && r.period===period).net_revenue",[company,end])
            assert actual==row['net_revenue']
            assert page.locator('#company-filter').input_value()==company
            assert page.locator('#start-filter').input_value()==start and page.locator('#end-filter').input_value()==end
            return {'valido':valid_text[:300],'invalido':invalid_text[:300],'duplicado':duplicate_text[:300],'base_intacta':True}
        check('Importação local: aceita recorte correto, rejeita divergência, preserva dados',import_csv)
        def simulator():
            click_tab(page,'simulator')
            slider=page.locator('#sim-demand_growth')
            assert slider.is_visible()
            before=page.locator('#sim-profit').inner_text()
            value=float(slider.input_value()); lo=float(slider.get_attribute('min') or 0); hi=float(slider.get_attribute('max') or 100)
            new=hi if value!=hi else lo
            slider.focus(); page.keyboard.press('End' if new==hi else 'Home'); page.wait_for_timeout(300)
            after=page.locator('#sim-profit').inner_text()
            assert before != after,'Resultado não mudou com a premissa'
            return {'input':value,'novo':new,'antes':before,'depois':after}
        check('Simulador responde ao controle',simulator)

        def scenario_crosscheck():
            click_tab(page,'simulator')
            company=page.locator('#company-filter').input_value()
            checked=[]
            for scenario in ('conservador','moderado','otimista'):
                page.locator(f'button[data-scenario="{scenario}"]').click()
                row=next(r for r in payload['scenarios'] if r['company_id']==company and r['scenario']==scenario)
                assert row['base_period']=='2026-11'
                assert '11/2026' in page.locator('.callout').first.inner_text()
                # Compare raw data-value emitted by the actual UI, avoiding rounding of abbreviated R$ values.
                for ident,key in (('sim-profit','projected_net_profit'),('sim-delta','profit_delta'),('sim-revenue','projected_net_revenue'),('sim-margin','projected_margin'),('sim-margin-delta','margin_delta'),('sim-break-even','projected_break_even'),('sim-break-gap','gap_to_break_even')):
                    raw=page.locator('#'+ident).get_attribute('data-value')
                    if raw is None and ident=='sim-profit':
                        raw=page.locator('#chart-sim').evaluate('e => e.data[0].y[1]')
                    assert raw is not None, ident+' sem valor bruto'
                    if row[key] is None:
                        assert raw in ('','null',None), (scenario,key,raw)
                    else:
                        assert math.isclose(float(raw),row[key],abs_tol=1e-9 if 'margin' in key else .01,rel_tol=1e-11),(scenario,key,raw,row[key])
                checked.append({'scenario':scenario,'profit':round(row['projected_net_profit'],2),'delta':round(row['profit_delta'],2)})
            page.locator('button[data-scenario="moderado"]').click()
            no_overflow(page,width)
            if args.screenshot:
                page.locator('#sim-profit').scroll_into_view_if_needed()
                page.screenshot(path=str(ROOT/'assets/qa-simulator.png'))
            return {'company':company,'base':'2026-11','cenarios':checked}
        check('Paridade Python e JS dos três cenários na interface',scenario_crosscheck)
        def every_scenario():
            extras=['base_margin','projected_margin','margin_delta','base_gross_margin','projected_gross_margin','base_break_even','projected_break_even','gap_to_break_even','base_gap_to_break_even','break_even_delta','projected_cogs','projected_opex']
            pairs={'profit':'projected_net_profit','revenue':'projected_net_revenue','delta':'profit_delta',**{k:k for k in extras}}
            results=page.evaluate("""pairs => D.scenarios.map(s => {
                const r=simCalc(latestByCompany[s.company_id],s);
                return {company:s.company_id,scenario:s.scenario,errors:Object.fromEntries(Object.entries(pairs).map(([js,py])=>[py,(r[js]==null&&s[py]==null)?0:(r[js]==null||s[py]==null)?null:Math.abs(r[js]-s[py])]))};
            })""",pairs)
            assert len(results)==len(payload['scenarios'])==60
            numeric=[v for r in results for k,v in r['errors'].items()]
            assert all(v is not None for v in numeric),[r for r in results if None in r['errors'].values()]
            errors_margin=[v for r in results for k,v in r['errors'].items() if 'margin' in k]
            monetary=[v for r in results for k,v in r['errors'].items() if 'margin' not in k]
            assert max(monetary)<.01 and max(errors_margin)<1e-9,(max(monetary),max(errors_margin))
            return {'cenarios':len(results),'comparacoes':len(numeric),'erro_monetario_maximo':max(monetary),'erro_margem_maximo':max(errors_margin)}
        check('Paridade dos 60 cenários: motor JS x CSV',every_scenario)
        def scenario_io():
            click_tab(page,'simulator')
            page.locator('button[data-scenario=moderado]').click()
            slider=page.locator('#sim-demand_growth')
            slider.focus();page.keyboard.press('End');page.wait_for_timeout(200)
            original=page.evaluate('({...simParams})')
            company=page.locator('#company-filter').input_value()
            profit=page.locator('#sim-profit').get_attribute('data-value')
            before_history=page.evaluate("JSON.stringify(D.monthly)")
            def open_io():
                details=page.locator('details.scenario-io')
                if not details.evaluate('e=>e.open'):details.locator('summary').click()
            open_io()
            with page.expect_download(timeout=10000) as ev:page.locator('#export-scenario').click()
            download=ev.value
            exported=json.loads(download.path().read_text(encoding='utf-8-sig'))
            assert exported['format']=='cti-scenario' and exported['version']=='1.1'
            assert exported['company_id']==company and exported['base_period']=='2026-11'
            assert exported['parameters']==original and len(original)==13
            page.locator('#reset-sim').click();page.wait_for_timeout(120)
            assert page.evaluate('({...simParams})')!=original
            open_io()
            def upload(obj,status):
                contents=obj if isinstance(obj,str) else json.dumps(obj,ensure_ascii=False)
                page.locator('#scenario-file').set_input_files({'name':'scenario.json','mimeType':'application/json','buffer':contents.encode('utf-8')})
                page.locator('#import-scenario').click()
                page.wait_for_function("(status)=>document.querySelector('#scenario-io-result')?.dataset.status===status",arg=status,timeout=6000)
                return page.locator('#scenario-io-result').inner_text()
            valid_text=upload(exported,'valid')
            assert page.evaluate('({...simParams})')==original
            assert math.isclose(float(page.locator('#sim-profit').get_attribute('data-value')),float(profit),abs_tol=.01,rel_tol=1e-11)
            failures={}
            malformed='{"not json"'
            wrong_company={**exported,'company_id':'E999'}
            wrong_date={**exported,'base_period':'2026-10'}
            range_error={**exported,'parameters':{**exported['parameters'],'demand_growth':999}}
            extra_history={**exported,'history':[1]}
            for label,bad in [('JSON malformado',malformed),('Outra empresa',wrong_company),('Outra base',wrong_date),('Fora do limite',range_error),('Campo histórico extra',extra_history)]:
                open_io()
                failures[label]=upload(bad,'invalid')[:240]
                assert page.evaluate('({...simParams})')==original,label
                assert math.isclose(float(page.locator('#sim-profit').get_attribute('data-value')),float(profit),abs_tol=.01,rel_tol=1e-11)
            assert page.evaluate("JSON.stringify(D.monthly)")==before_history
            return {'empresa':company,'base':exported['base_period'],'parametros':len(original),'arquivo':download.suggested_filename,'validacao':valid_text[:250],'rejeicoes':failures,'historico_intacto':True}
        check('Cenários JSON: exportar, restaurar, importar e rejeitar arquivos incompatíveis',scenario_io)
        def compare_forecast():
            click_tab(page,'forecast')
            company=page.locator('#company-filter').input_value()
            f=sorted([r for r in payload['forecasts'] if r['company_id']==company],key=lambda r:r['period'])
            assert len(f)==12
            for key in ('revenue','profit'):
                traces=chart_data(page,'#chart-forecast-'+key)
                projected=traces[-1]
                assert projected['x']==[r['period'] for r in f]
                assert all(math.isclose(v,r['forecast_'+key],abs_tol=.01,rel_tol=1e-11) for v,r in zip(projected['y'],f))
            return {'empresa':company,'meses':12,'pontos':24}
        check('Séries de projeção de 2027 correspondem ao payload',compare_forecast)
        def keyboard():
            reveal_nav(page)
            button=page.locator('button[data-tab=executive]')
            button.focus()
            assert button.evaluate('e=>document.activeElement===e')
            page.keyboard.press('Enter')
            ready(page)
            return 'Aba executiva ativada por teclado'
        check('Navegação por teclado',keyboard)
        if args.url.startswith('http') and not args.public:
            def backend_check():
                from urllib.parse import urljoin
                base=args.url
                health=c.request.get(urljoin(base,'/api/health'))
                assert health.ok,health.status
                company=page.locator('#company-filter').input_value()
                page.wait_for_timeout(500)
                assert 'sqlite' in page.locator('#mode').inner_text().lower()
                params={'company':company,'start':'2026-10','end':'2026-11'}
                response=c.request.get(urljoin(base,'/api/monthly'),params=params)
                assert response.ok,response.status
                rows=response.json()['rows']; assert len(rows)==2
                expected=sorted([r for r in payload['monthly'] if r['company_id']==company and '2026-10'<=r['period']<='2026-11'],key=lambda r:r['period'])
                for row,exp in zip(rows,expected):
                    assert row['period']==exp['period']
                    for key in ('net_revenue','ebitda','net_profit'):
                        assert math.isclose(row[key],exp[key],abs_tol=.01,rel_tol=1e-11), (key,row,exp)
                export=c.request.get(urljoin(base,'/api/export.csv'),params=params)
                assert export.ok and len(export.text().splitlines())==3
                return {'empresa':company,'linhas_SQLite':len(rows),'api_csv_linhas':3,'health':health.json()}
            check('Backend SQLite: modo navegador, API mensal e CSV',backend_check)
        if args.screenshot:
            page.evaluate('window.scrollTo(0,0)')
            page.screenshot(path=str(ROOT/'assets/qa-desktop.png'))
        for label,w,h in [('Tablet',768,1024),('Mobile',390,844)]:
            m=browser.new_context(viewport={'width':w,'height':h},is_mobile=True,has_touch=True,device_scale_factor=1)
            if not args.public: m.route('**/*',block_remote)
            mobile=m.new_page(); errors(mobile)
            def responsive_flow():
                mobile.goto(args.url,wait_until='load',timeout=30000); ready(mobile)
                dimensions=no_overflow(mobile,w)
                select_distinct(mobile,'#company-filter')
                toggle=mobile.locator('#menu-toggle')
                assert not drawer(mobile),'Drawer deve começar fechado'
                toggle.focus(); mobile.keyboard.press('Enter'); mobile.wait_for_timeout(180)
                assert drawer(mobile),'Drawer não abriu pelo teclado'
                assert toggle.get_attribute('aria-expanded')=='true'
                assert mobile.locator('#sidebar').is_visible()
                mobile.keyboard.press('Escape'); mobile.wait_for_timeout(200)
                assert not drawer(mobile),'Escape não fechou o menu'
                assert toggle.get_attribute('aria-expanded')=='false'
                assert toggle.evaluate('e=>document.activeElement===e'),'Foco não retornou ao acionador'
                toggle.tap(); mobile.wait_for_timeout(200)
                assert drawer(mobile),'Drawer não abriu pelo toque'
                mobile.locator('#close-menu').tap(); mobile.wait_for_timeout(200)
                assert not drawer(mobile),'Botão de fechar não recolheu drawer'
                click_tab(mobile,'simulator')
                assert not drawer(mobile),'Seleção de aba não fechou drawer'
                slider=mobile.locator('#sim-demand_growth')
                slider.scroll_into_view_if_needed()
                assert slider.is_visible()
                no_overflow(mobile,w)
                if args.screenshot:
                    mobile.screenshot(path=str(ROOT/f'assets/qa-simulator-{label.lower()}.png'))
                return {**dimensions,'drawer':'teclado + Escape + toque + seleção','foco_retorna':True}
            check(f'{label}: layout, filtro, drawer e simulador',responsive_flow)
            if args.screenshot:
                try:
                    click_tab(mobile,'executive'); mobile.evaluate('window.scrollTo(0,0)')
                    mobile.screenshot(path=str(ROOT/f'assets/qa-{label.lower()}.png'))
                except Exception:
                    pass
            m.close()
        browser.close()
    report['checks'].append({'name':'Console e erros de JavaScript','status':'FAIL' if report['errors'] else 'PASS','detail':report['errors']})
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url',default=(ROOT/'index.html').as_uri())
    parser.add_argument('--chromium')
    parser.add_argument('--report',default=str(ROOT/'docs/browser_qa.json'))
    parser.add_argument('--screenshot',action='store_true')
    parser.add_argument('--public',action='store_true',help='Validar hospedagem estática pública; não exigir API local')
    parser.add_argument('--width',type=int,default=1920)
    parser.add_argument('--height',type=int,default=1080)
    args=parser.parse_args()
    result=run(args)
    path=Path(args.report); path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    failed=sum(t['status']=='FAIL' for t in result['checks'])
    print(f"{len(result['checks'])-failed} PASS; {failed} FAIL; relatório: {path}")
    raise SystemExit(bool(failed))
