"""Build a static, offline, single-file dashboard. No external browser dependencies."""
from __future__ import annotations
import json
from pathlib import Path

def _plotly_js() -> str:
    local = Path('/usr/share/python3-plotly/plotly.js')
    if local.is_file():
        return local.read_text(encoding='utf-8')
    try:
        from plotly.offline import get_plotlyjs
    except ImportError as e:
        raise RuntimeError('Plotly não encontrado. Instale requirements.txt antes de construir o painel.') from e
    return get_plotlyjs()

def _safe_script(s: str) -> str:
    # Guard against closing the enclosing HTML script.
    return s.replace('</script', '<\\/script').replace('</SCRIPT', '<\\/SCRIPT')

def build_dashboard(payload: dict, root: Path) -> Path:
    root = Path(root)
    frontend = root / 'frontend'
    tpl = (frontend / 'painel.template.html').read_text(encoding='utf-8')
    css = (frontend / 'painel.css').read_text(encoding='utf-8')
    js = (frontend / 'sazonalidade.js').read_text(encoding='utf-8') + '\n' + (frontend / 'scenario_io.js').read_text(encoding='utf-8') + '\n' + (frontend / 'painel.js').read_text(encoding='utf-8')
    source = _plotly_js()
    encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(',', ':')).replace('<','\\u003c')
    html = (tpl.replace('/*__CSS__*/', css).replace('__PAYLOAD__', encoded)
            .replace('/*__PLOTLY__*/', _safe_script(source)).replace('/*__JS__*/', _safe_script(js)))
    target = root / 'index.html'
    temp = target.with_suffix('.html.tmp')
    temp.write_text(html, encoding='utf-8')
    temp.replace(target)
    return target
