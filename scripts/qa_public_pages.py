"""Valida implantação estática pública sem cookies, token ou autenticação.

Uso: python scripts/qa_public_pages.py https://usuario.github.io/projeto/
"""
from pathlib import Path
import argparse, hashlib, json, math, urllib.parse, urllib.request, os
from playwright.sync_api import sync_playwright
from qa_browser import ROOT, browser_launch, ready, chart_data, no_overflow, click_tab, select_distinct

def run(url: str, *, browser_proxy=None):
    root=url.rstrip('/')+'/'
    if urllib.parse.urlparse(root).scheme!='https':
        raise ValueError('URL HTTPS pública exigida')
    result={'url':root,'checks':[],'public_session':True}
    def check(name,fn):
        try:
            data=fn();result['checks'].append({'name':name,'status':'PASS','detail':data})
            print('PASS',name,data)
        except Exception as e:
            result['checks'].append({'name':name,'status':'FAIL','detail':str(e)})
            print('FAIL',name,e)
    with sync_playwright() as p:
        if browser_proxy:
            kwargs={'proxy':{'server':browser_proxy},'args':['--no-sandbox','--disable-dev-shm-usage','--disable-gpu']}
            if os.environ.get('CTI_CHROMIUM'): kwargs['executable_path']=os.environ['CTI_CHROMIUM']
            b=p.chromium.launch(headless=True,**kwargs)
        else: b=browser_launch(p)
        # Headless browser may not inherit the trusted CA of the execution proxy.
        # In proxy mode, verify HTTPS and exact release bytes independently using
        # the system TLS store before running the interactive Chromium check.
        if browser_proxy:
            with urllib.request.urlopen(root,timeout=60) as response:
                body=response.read()
                assert response.status==200
                assert hashlib.sha256(body).hexdigest()==hashlib.sha256((ROOT/'index.html').read_bytes()).hexdigest()
            result['transport']='HTTPS bytes verified via system trust; browser uses execution-environment proxy'
            result['system_client_sha256']=hashlib.sha256(body).hexdigest()
        c=b.new_context(viewport={'width':1920,'height':1080},accept_downloads=True,ignore_https_errors=bool(browser_proxy))
        assert c.cookies()==[]
        page=c.new_page()
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        def open_page():
            response=page.goto(root,wait_until='load',timeout=60000)
            assert response and response.status==200,response.status if response else None
            assert page.url.rstrip('/')==root.rstrip('/'),page.url
            ready(page)
            expected=hashlib.sha256((ROOT/'index.html').read_bytes()).hexdigest()
            # A 15MB navigation exceeds the default DevTools response buffer.
            # The system HTTPS client already retrieved and compared those bytes.
            actual=result.get('system_client_sha256') or hashlib.sha256(response.body()).hexdigest()
            assert expected==actual,(expected,actual)
            assert 'dados sintéticos' in page.locator('body').inner_text().lower()
            assert 'offline' in page.locator('#mode').inner_text().lower()
            result['html_sha256']=expected
            return {'status':response.status,'sha256':actual,'title':page.title(),'login':False}
        check('HTML público sem autenticação, bytes idênticos ao release',open_page)
        if result['checks'][-1]['status']!='PASS':
            b.close();return result
        def charts():
            assert len(chart_data(page))==4
            map_meta=page.locator('#chart-territorial').evaluate("e=>e.data.filter(t=>t.meta?.uf).length")
            assert map_meta==27
            c1=chart_data(page)
            select_distinct(page,'#company-filter');ready(page);c2=chart_data(page);assert c1!=c2
            select_distinct(page,'#start-filter');ready(page);c3=chart_data(page);assert c2!=c3
            return {'plotly':True,'series':4,'UFs':map_meta,'empresa_e_periodo':'atualizaram os gráficos'}
        check('Plotly, mapa e filtros sincronizados',charts)
        def legend_export():
            ready(page)
            target=page.locator('#chart-main .legendtoggle').first
            target.click();page.wait_for_timeout(500)
            assert chart_data(page)[0]['visible']=='legendonly'
            target.click();page.wait_for_timeout(500)
            with page.expect_download(timeout=15000) as event: page.locator('#export-csv').click()
            d=event.value;raw=d.path().read_text(encoding='utf-8-sig');assert len(raw.splitlines())>1
            return {'legenda':'alternada','csv':d.suggested_filename,'bytes':len(raw.encode())}
        check('Legenda clicável e exportação CSV no site',legend_export)
        def sim():
            before=float(page.locator('#quick-profit').get_attribute('data-value'))
            slider=page.locator('#quick-demand_growth')
            slider.focus();page.keyboard.press('End');page.wait_for_timeout(250)
            after=float(page.locator('#quick-profit').get_attribute('data-value'))
            assert math.isfinite(after) and before!=after
            page.locator('[data-jump=simulator]').first.click();page.wait_for_timeout(250)
            advance=float(page.locator('#sim-profit').get_attribute('data-value'))
            assert math.isclose(after,advance,abs_tol=.01)
            return {'antes':before,'depois':after,'avancado':advance}
        check('Simulador rápido/avançado público',sim)
        def assets():
            outputs=[]
            for file in ('assets/cover.png','assets/demo.gif'):
                asset_url=urllib.parse.urljoin(root,file)
                with urllib.request.urlopen(asset_url,timeout=45) as response:
                    received=response.read()
                    status=response.status
                    mime=response.headers.get('content-type','')
                assert status==200,(file,status)
                assert hashlib.sha256(received).hexdigest()==hashlib.sha256((ROOT/file).read_bytes()).hexdigest(),file
                assert mime.startswith('image/'),mime
                # A fresh browser page renders the publicly hosted image itself.
                image_page=c.new_page()
                asset_response=image_page.goto(asset_url,wait_until='load',timeout=60000)
                assert asset_response.status==200
                dims=image_page.locator('img').first.evaluate('e=>[e.naturalWidth,e.naturalHeight]')
                assert min(dims)>0,dims
                image_page.close()
                outputs.append({'asset':file,'bytes':len(received),'status':status,'decoded_dimensions':dims})
            return outputs
        check('Capa e GIF públicos, bytes idênticos',assets)
        def mobile():
            page.set_viewport_size({'width':390,'height':844});page.wait_for_timeout(500)
            click_tab(page,'executive')
            page.locator('#reset-filters').click();ready(page)
            return no_overflow(page,390)
        check('Responsividade pública móvel',mobile)
        check('Sem erros JavaScript',lambda: [] if not errors else (_ for _ in ()).throw(RuntimeError(errors)))
        b.close()
    return result

if __name__=='__main__':
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('url');arg.add_argument('--browser-proxy')
    arg.add_argument('--report',type=Path,default=ROOT/'docs/public_pages_qa.json')
    a=arg.parse_args();r=run(a.url,browser_proxy=a.browser_proxy)
    a.report.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
    failed=sum(x['status']=='FAIL' for x in r['checks']);print(f'{len(r["checks"])-failed} PASS; {failed} FAIL')
    raise SystemExit(bool(failed))
