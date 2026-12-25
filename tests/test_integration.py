import json
from pathlib import Path
import sqlite3
import unittest
import pandas as pd
import numpy as np

ROOT=Path(__file__).resolve().parents[1]

class TestIntegration(unittest.TestCase):
    def setUp(self):
        self.data=ROOT/'data'
        self.analytics=self.data/'analytics'
    def test_manifest_and_payload(self):
        obj=json.loads((self.analytics/'payload.json').read_text(encoding='utf-8'))
        self.assertEqual(obj['meta']['cutoff'],'2026-11')
        self.assertEqual(len(obj['companies']),20)
        self.assertEqual(len(obj['monthly']),1420)
        self.assertEqual(len(obj['scenarios']),60)
        self.assertEqual(len(obj['forecasts']),240)
        self.assertTrue(all(x['period'].startswith('2027-') for x in obj['forecasts']))
        self.assertTrue(all(x['period'] <= '2026-11' for x in obj['monthly']))
    def test_db_reconciles_to_analytics_data(self):
        f=pd.read_csv(self.analytics/'monthly.csv')
        with sqlite3.connect(self.data/'cti.sqlite') as conn:
            self.assertEqual(conn.execute('PRAGMA integrity_check').fetchone()[0],'ok')
            self.assertEqual(conn.execute('PRAGMA foreign_key_check').fetchall(),[])
            view=pd.read_sql_query('SELECT company_id, period, net_profit, net_revenue, ebitda FROM v_financial',conn)
        m=f.merge(view,on=['company_id','period'],suffixes=('_analytics','_db'),validate='one_to_one')
        self.assertEqual(len(m),len(f))
        for col in ('net_profit','net_revenue','ebitda'):
            np.testing.assert_allclose(m[col+'_analytics'],m[col+'_db'],rtol=1e-9,atol=.05)
    def test_sql_examples_with_real_generated_database(self):
        params={'company_id':None,'sector':None,'start':'2026-01','end':'2026-11'}
        with sqlite3.connect(self.data/'cti.sqlite') as conn:
            loss_count=conn.execute('SELECT COUNT(DISTINCT company_id) FROM v_financial WHERE net_profit<0 AND period BETWEEN :start AND :end',params).fetchone()[0]
            first=conn.execute('SELECT company_id FROM companies ORDER BY company_id LIMIT 1').fetchone()[0]
            expected={'01_monthly_financial.sql':220,'02_sector_benchmark.sql':220,
                      '03_time_comparison.sql':11,'04_loss_diagnostics.sql':loss_count,
                      '05_recovery_scenarios.sql':60,'06_balancing_audit.sql':0}
            for filename, count in expected.items():
                with self.subTest(filename=filename):
                    sql_params={**params, 'company_id':first} if filename=='03_time_comparison.sql' else params
                    rows=conn.execute((ROOT/'sql'/filename).read_text(encoding='utf-8'),sql_params).fetchall()
                    self.assertEqual(len(rows),count)
    def test_excel_matches_csv(self):
        p=self.data/'Corporate_Turnaround_Intelligence.xlsx'
        f=pd.read_csv(self.analytics/'monthly.csv')
        e=pd.read_excel(p,sheet_name='monthly')
        self.assertEqual(len(f),len(e))
        np.testing.assert_allclose(f['net_profit'],e['net_profit'],rtol=1e-9,atol=.05)
    def test_dashboard_exists(self):
        html=(ROOT/'index.html').read_text(encoding='utf-8')
        self.assertGreater(len(html),10000)
        self.assertIn('Plotly',html)
        self.assertIn('2026-11',html)

if __name__=='__main__': unittest.main()
