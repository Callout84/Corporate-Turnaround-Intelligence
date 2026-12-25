"""Local-only dashboard and read-only SQLite API; never exposes a public listener."""
from __future__ import annotations
import argparse, io, json, sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from src.database import load_dashboard_monthly, query_df
from src.territorial import load_geojson, load_geography, load_territorial
ROOT=Path(__file__).resolve().parent
DB=ROOT/'data'/'cti.sqlite'

class Handler(BaseHTTPRequestHandler):
    def send_bytes(self, body:bytes, kind:str, status:int=200, filename:str|None=None):
        self.send_response(status)
        self.send_header('Content-Type',kind)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        if filename:self.send_header('Content-Disposition',f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(body)
    def send_json(self, data, status=200):
        self.send_bytes(json.dumps(data, ensure_ascii=False,allow_nan=False).encode(),'application/json; charset=utf-8',status)
    def do_GET(self):
        parsed=urlparse(self.path)
        query=parse_qs(parsed.query)
        get=lambda k:query.get(k,[None])[0]
        try:
            if parsed.path in ('/','/index.html'):
                html=(ROOT/'index.html').read_text('utf-8').replace('data-backend="false"','data-backend="true"',1)
                return self.send_bytes(html.encode('utf-8'),'text/html; charset=utf-8')
            if parsed.path=='/api/health':
                return self.send_json({'status':'ok','mode':'sqlite','companies':int(query_df(DB,'SELECT COUNT(*) AS n FROM companies').iloc[0]['n'])})
            if parsed.path=='/api/companies':
                return self.send_json({'rows':json.loads(query_df(DB,'SELECT * FROM v_company_sector ORDER BY company_name').to_json(orient='records',force_ascii=False))})
            if parsed.path in ('/api/monthly','/api/export.csv','/api/territorial'):
                start,end=get('start'),get('end')
                import re
                for value in (start,end):
                    if value is not None and not re.fullmatch(r'20\d\d-(0[1-9]|1[0-2])',value):
                        return self.send_json({'error':'Período inválido: use YYYY-MM'},400)
                if start and end and start>end:return self.send_json({'error':'Período inicial posterior ao final'},400)
                if parsed.path=='/api/territorial':
                    frame=load_territorial(DB,company_id=get('company'),sector=get('sector'),start=start,end=end)
                    return self.send_json({'rows':json.loads(frame.to_json(orient='records',force_ascii=False,double_precision=15)),'count':len(frame),'mode':'sqlite','nature':'Alocação territorial sintética'})
                frame=load_dashboard_monthly(DB,company_id=get('company'),sector=get('sector'),start=start,end=end)
                if parsed.path.endswith('.csv'):
                    csv=frame.to_csv(index=False).encode('utf-8-sig')
                    return self.send_bytes(csv,'text/csv; charset=utf-8',filename='cti-recorte.csv')
                return self.send_json({'rows':json.loads(frame.to_json(orient='records',force_ascii=False,double_precision=15)),'count':len(frame),'mode':'sqlite'})
            if parsed.path=='/api/geojson':
                return self.send_json(load_geojson(ROOT))
            if parsed.path=='/api/geography':
                frame=load_geography(DB)
                return self.send_json({'rows':json.loads(frame.to_json(orient='records',force_ascii=False,double_precision=15)),'count':len(frame),'mode':'sqlite'})
            if parsed.path=='/api/scenarios':
                frame=query_df(DB,'SELECT * FROM scenarios WHERE (? IS NULL OR company_id=?)',(get('company'),get('company')))
                return self.send_json({'rows':json.loads(frame.to_json(orient='records',force_ascii=False,double_precision=15))})
            return self.send_json({'error':'Rota não encontrada'},404)
        except (ValueError, sqlite3.Error, FileNotFoundError) as exc:
            return self.send_json({'error':'Não foi possível concluir a consulta local.'},500)
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=8000)
    args=parser.parse_args()
    print(f'Painel local: http://127.0.0.1:{args.port}')
    ThreadingHTTPServer(('127.0.0.1',args.port), Handler).serve_forever()
if __name__=='__main__':main()
