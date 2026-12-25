"""Portability: verify package and filtered CSV exports against real synthetic DB."""
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from urllib.request import urlopen
from urllib.error import HTTPError
from urllib.parse import urlencode
from threading import Thread
from http.server import ThreadingHTTPServer

from scripts.validate_import import validate_import, REQUIRED, main as validate_main
from src.database import query_df
from backend import Handler

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / 'data/cti.sqlite'
ANALYTICS = ROOT / 'data/analytics/monthly.csv'


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TestImportValidation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = query_df(DB, 'SELECT company_id,period,net_revenue,net_profit FROM v_financial ORDER BY company_id,period LIMIT 2')
        cls.records=[tuple(row) for row in d.itertuples(index=False, name=None)]

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / 'recorte.csv'
        self.before = checksum(DB)

    def tearDown(self):
        self.assertEqual(checksum(DB), self.before, 'Validação nunca deve alterar SQLite')
        self.temp.cleanup()

    def write(self, records, columns=REQUIRED, delimiter=',', bom=True):
        with self.path.open('w', newline='', encoding='utf-8-sig' if bom else 'utf-8') as out:
            w = csv.writer(out, delimiter=delimiter)
            w.writerow(columns)
            w.writerows(records)

    def test_original_analytics_csv(self):
        report=validate_import(ANALYTICS, DB)
        self.assertEqual(report['status'], 'ok')
        self.assertEqual(report['rows_validated'], report['reference_rows'])
        self.assertEqual(report['coverage_pct'], 100)
        self.assertEqual(report['compared_matching_fields'],report['rows_read']*report['columns_checked'])
        self.assertEqual(report['error_count'],0)

    def test_export_subset_bom_and_plain(self):
        for bom in [True, False]:
            with self.subTest(bom=bom):
                self.write(self.records,bom=bom)
                report=validate_import(self.path,DB)
                self.assertEqual(report['status'],'ok')
                self.assertEqual(report['rows_validated'],2)
                self.assertLess(report['coverage_pct'],100)

    def test_excel_semicolon_decimal_comma(self):
        self.write([(*r[:2],str(r[2]).replace('.',','),str(r[3]).replace('.',',')) for r in self.records],delimiter=';')
        report=validate_import(self.path,DB)
        self.assertEqual(report['status'],'ok')
        self.assertEqual(report['separator'],';')

    def test_duplicate_key(self):
        self.write([self.records[0],self.records[0]])
        report=validate_import(self.path,DB)
        self.assertEqual(report['status'],'invalid')
        self.assertEqual(report['errors_by_code']['duplicate_key'],1)

    def test_wrong_month_or_unknown_company(self):
        r=self.records[0]
        self.write([('X-unknown',*r[1:]),(r[0],'2026-99',*r[2:]),(r[0],'2027-01',*r[2:])])
        report=validate_import(self.path,DB)
        self.assertEqual(report['errors_by_code'], {'unknown_key':2,'invalid_key':1})

    def test_invalid_numbers(self):
        r=self.records[0]
        for n in ('banana','NaN','Infinity','1e999','=1+1','1.2.3'):
            with self.subTest(n=n):
                self.write([(*r[:2],n,r[3])])
                report=validate_import(self.path,DB)
                self.assertEqual(report['errors_by_code']['invalid_number'],1)

    def test_changed_value_and_blank(self):
        r=self.records[0]
        self.write([(*r[:2],r[2]+1,'')])
        result=validate_import(self.path,DB)
        self.assertEqual(result['errors_by_code'],{'value_mismatch':1,'unexpected_null':1})

    def test_header_rejections(self):
        for cols, code in [(['company_id','period','net_profit'],'missing_column'),
                           ([*REQUIRED,'UNRECOGNIZED'],'unknown_column'),
                           ([*REQUIRED,'net_profit'],'duplicate_or_empty_column')]:
            with self.subTest(cols=cols):
                self.write([],cols)
                self.assertIn(code,validate_import(self.path,DB)['errors_by_code'])

    def test_malformed_csv(self):
        self.path.write_text(','.join(REQUIRED)+'\n"truncated',encoding='utf-8')
        self.assertIn('malformed_csv',validate_import(self.path,DB)['errors_by_code'])
        self.write([self.records[0][:-1]])
        self.assertIn('row_width',validate_import(self.path,DB)['errors_by_code'])
        self.write([])
        self.assertIn('empty_data',validate_import(self.path,DB)['errors_by_code'])

    def test_cli_status_and_source_overwrite_protection(self):
        self.write(self.records)
        p=subprocess.run([sys.executable,str(ROOT/'scripts/validate_import.py'),str(self.path),'--db',str(DB)],capture_output=True,text=True)
        self.assertEqual(p.returncode,0)
        self.assertEqual(json.loads(p.stdout)['rows_validated'],2)
        self.assertEqual(validate_main([str(self.path),'--db',str(DB),'--report',str(DB)]),2)
        self.assertEqual(validate_main([str(self.path),'--db',str(DB),'--report',str(self.path)]),2)

    def test_nullable_field_matches(self):
        r=self.records[0] # first chronological period; YoY unavailable
        self.write([(*r,'')],(*REQUIRED,'yoy_growth'))
        self.assertEqual(validate_import(self.path,DB)['status'],'ok')
        self.write([(*r,0)],(*REQUIRED,'yoy_growth'))
        self.assertIn('unexpected_value',validate_import(self.path,DB)['errors_by_code'])


class TestAPIExportRoundtrip(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        cls.thread=Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.url=f'http://127.0.0.1:{cls.server.server_address[1]}'

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)

    def get_json(self,path):
        with urlopen(self.url+path,timeout=10) as response:
            return json.load(response)

    def test_api_roundtrip(self):
        before=checksum(DB)
        self.assertEqual(self.get_json('/api/health')['status'],'ok')
        rows=self.get_json('/api/companies')['rows']
        cid=rows[0]['company_id']
        params=urlencode({'company':cid,'start':'2026-01','end':'2026-11'})
        records=self.get_json('/api/monthly?'+params)
        self.assertEqual(records['count'],len(records['rows']))
        self.assertEqual(records['count'],11)
        self.assertEqual(len(self.get_json('/api/scenarios?company='+cid)['rows']),3)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'api-export.csv'
            with urlopen(self.url+'/api/export.csv?'+params,timeout=10) as response:
                self.assertIn('text/csv',response.headers['Content-Type'])
                path.write_bytes(response.read())
            result=validate_import(path,DB)
            self.assertEqual(result['status'],'ok',result)
            self.assertEqual(result['rows_validated'],11)
        self.assertEqual(checksum(DB),before)

    def test_api_period_validation(self):
        for query in ('start=2026-13','start=2026-11&end=2026-01'):
            with self.subTest(query=query):
                with self.assertRaises(HTTPError) as err:
                    self.get_json('/api/monthly?'+query)
                self.assertEqual(err.exception.code,400)


if __name__=='__main__':
    unittest.main()
