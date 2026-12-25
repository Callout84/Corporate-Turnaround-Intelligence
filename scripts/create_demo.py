"""Captura uma demonstração real do dashboard (1920 × 1080, 12 fps, 10–15 s).

Pré-requisitos: Playwright com Chromium e FFmpeg instalado no PATH.
    python -m playwright install chromium
    python scripts/create_demo.py
Opcional: CTI_CHROMIUM=/caminho/chromium
"""
from __future__ import annotations
from pathlib import Path
import argparse
import json
import hashlib
import shutil
import os
import subprocess
import tempfile
from PIL import Image
from playwright.sync_api import sync_playwright
from qa_browser import browser_launch, block_remote, ready, options

ROOT=Path(__file__).resolve().parents[1]
WIDTH,HEIGHT,FPS=1920,1080,12

def record(output, binary=None):
    with tempfile.TemporaryDirectory(prefix='cti-demo-') as work:
        frames=Path(work)
        with sync_playwright() as p:
            browser=browser_launch(p,binary)
            ctx=browser.new_context(viewport={'width':WIDTH,'height':HEIGHT},
                accept_downloads=True,device_scale_factor=1,reduced_motion='reduce')
            ctx.route('**/*',block_remote)
            page=ctx.new_page()
            errors=[]
            page.on('pageerror',lambda exc:errors.append(str(exc)))
            page.goto((ROOT/'index.html').as_uri(),wait_until='load')
            ready(page)
            page.evaluate("""() => {
                const c=document.createElement('div'); c.id='demo-pointer';
                c.style='position:fixed;width:19px;height:19px;border:2px solid #fff;box-shadow:0 0 0 4px #3B82F6aa;background:#3B82F644;border-radius:50%;z-index:99999;pointer-events:none;left:45px;top:105px;transform:translate(-50%,-50%);display:none';
                document.body.appendChild(c);
            }""")
            number=0
            xy=[45.0,105.0]
            def capture(hold=1):
                nonlocal number
                name=frames/f'{number:04d}.png'
                page.screenshot(path=name,animations='disabled')
                number+=1
                for _ in range(hold-1):
                    os.link(name,frames/f'{number:04d}.png')
                    number+=1
            def move(selector,n=5):
                target=page.locator(selector).first
                target.scroll_into_view_if_needed()
                b=target.bounding_box(); assert b,selector
                tx=b['x']+b['width']/2;ty=b['y']+b['height']/2
                if not (0<tx<WIDTH and 0<ty<HEIGHT): raise RuntimeError(f'Controle fora da área: {selector}')
                sx,sy=xy
                for i in range(1,n+1):
                    x=sx+(tx-sx)*i/n;y=sy+(ty-sy)*i/n
                    page.mouse.move(x,y)
                    page.evaluate("""([x,y])=>{let c=document.getElementById('demo-pointer');c.style.display='block';c.style.left=x+'px';c.style.top=y+'px'}""",[x,y])
                    capture()
                xy[:]=[tx,ty]
            def hide():
                page.evaluate("document.getElementById('demo-pointer').style.display='none'")
                page.mouse.move(5,5)
            def scroll_to(y,n=5):
                hide()
                start=page.evaluate('scrollY')
                for i in range(1,n+1):
                    page.evaluate('(y)=>window.scrollTo(0,y)',start+(y-start)*i/n)
                    capture()
            def element_y(sel,offset=0):
                return max(0,page.locator(sel).first.evaluate('e=>e.getBoundingClientRect().top+scrollY')-offset)
            def pause(hold):
                page.wait_for_timeout(260)
                capture(hold)
            # 0–2 s: identidade, diagnóstico e navegação desktop recolhível.
            pause(12)
            move('#menu-toggle',4);page.locator('#menu-toggle').click()
            page.wait_for_timeout(800)  # CSS transition + Plotly responsive layout debounce
            pause(5)
            move('#menu-toggle',4);page.locator('#menu-toggle').click()
            page.wait_for_timeout(800)  # CSS transition + Plotly responsive layout debounce
            pause(3)
            # Filtros reais de empresa/período.
            move('#company-filter',4)
            before=page.locator('#company-filter').input_value()
            ids=[r['value'] for r in options(page,'#company-filter') if r['value']!=before]
            new=ids[1] if len(ids)>1 else ids[0]
            page.locator('#company-filter').select_option(new)
            ready(page);pause(9)
            move('#start-filter',4)
            page.locator('#start-filter').select_option('2021-01')
            ready(page);pause(8)
            # Região sintética e simulador rápido aparecem na visão executiva.
            scroll_to(element_y('#chart-territorial',110),4)
            pause(8)
            move('#quick-demand_growth',4)
            page.locator('#quick-demand_growth').focus();page.keyboard.press('End')
            pause(9)
            # Heatmap mensal e troca de métrica, mantendo dez/2026 ausente.
            move('button[data-tab=revenues]',4);page.locator('button[data-tab=revenues]').click()
            pause(4)
            scroll_to(element_y('#chart-heatmap',95),3)
            pause(5)
            move('#heatmap-metric',4);page.locator('#heatmap-metric').select_option('net_margin')
            pause(5)
            # Simulador: cenário otimista e alterações reais nas alavancas.
            scroll_to(0,4)
            move('button[data-tab=simulator]',4);page.locator('button[data-tab=simulator]').click()
            pause(5)
            scroll_to(element_y('.callout',15),3)
            move('button[data-scenario=otimista]',3);page.locator('button[data-scenario=otimista]').click()
            pause(8)
            move('#sim-demand_growth',3)
            page.locator('#sim-demand_growth').focus();page.keyboard.press('End')
            pause(6)
            # Projeções 2027, distintas da sensibilidade.
            scroll_to(0,3)
            move('button[data-tab=forecast]',3);page.locator('button[data-tab=forecast]').click()
            pause(4)
            scroll_to(element_y('#chart-forecast-revenue',70),3);pause(5)
            # Exportação real do recorte histórico.
            scroll_to(0,3)
            move('#export-csv',3)
            with page.expect_download(timeout=10000) as ev:
                page.locator('#export-csv').click()
            assert ev.value.path().stat().st_size>100
            pause(max(10,174-number))
            assert not errors,errors
            browser.close()
        assert 120<=number<=180, f'Duração fora do briefing: {number/FPS:.2f}s'
        output.parent.mkdir(parents=True,exist_ok=True)
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y',
            '-framerate',str(FPS),'-i',str(frames/'%04d.png'),'-filter_complex',
            '[0:v]split[a][b];[a]palettegen=stats_mode=diff:max_colors=192[p];[b][p]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle',
            '-loop','0',str(output)],check=True)
        with Image.open(output) as gif:
            duration=0
            for i in range(gif.n_frames):
                gif.seek(i)
                duration+=gif.info.get('duration',0)
            assert gif.size==(WIDTH,HEIGHT) and 10000<=duration<=15000, (gif.size,duration)
            result={'width':WIDTH,'height':HEIGHT,'fps_requested':FPS,'capture_frames':number,
                'gif_frames':gif.n_frames,'duration_ms':duration,'bytes':output.stat().st_size,
                'html_sha256':hashlib.sha256((ROOT/'index.html').read_bytes()).hexdigest()}
            if shutil.which('ffprobe'):
                proc=subprocess.run(['ffprobe','-v','error','-show_entries','stream=width,height,nb_frames,duration:format=size','-of','json',str(output)],check=True,capture_output=True,text=True)
                probe=json.loads(proc.stdout)
                stream=probe['streams'][0]
                result['ffprobe_verified']={'width':int(stream['width']),'height':int(stream['height']),
                    'duration_seconds':float(stream['duration']),'nb_frames':int(stream['nb_frames']),
                    'size_bytes':int(probe['format']['size'])}
            print(json.dumps(result,ensure_ascii=False,indent=2))
            (ROOT/'docs/demo_metadata.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output',type=Path,default=ROOT/'assets/demo.gif')
    ap.add_argument('--chromium')
    a=ap.parse_args();record(a.output,a.chromium)
