"""Public release: dashboard, API and report snapshot share one SQLite source."""
import json
from pathlib import Path
import sqlite3
import unittest
import pandas as pd
import numpy as np
from src.database import load_dashboard_monthly, query_df

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / 'data/cti.sqlite'
ANALYTICS = ROOT / 'data/analytics'

class TestPublicSQLite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = json.loads((ANALYTICS/'payload.json').read_text('utf-8'))

    def test_canonical_static_and_backend_schema(self):
        sql = load_dashboard_monthly(DB)
        static = pd.DataFrame(self.payload['monthly'])
        self.assertListEqual(list(sql), list(static))
        self.assertEqual(len(sql), 1420)
        pd.testing.assert_frame_equal(
            sql, static, check_dtype=False, check_exact=False,
            rtol=1e-9, atol=1e-7)
        filtered = load_dashboard_monthly(DB, company_id=sql.iloc[0]['company_id'],
                                          start='2026-01', end='2026-11')
        self.assertEqual(len(filtered), 11)
        self.assertEqual(len(load_dashboard_monthly(DB, company_id="' OR 1=1 --")), 0)

    def test_recalculate_dre_from_fact_tables(self):
        sql = load_dashboard_monthly(DB)
        result = sql.gross_revenue - sql.returns - sql.sales_tax - sql.variable_cost - sql.logistic_cost - sql.inventory_loss - sql.fixed_cost - sql.payroll - sql.admin_cost - sql.depreciation - sql.interest - sql.income_tax
        np.testing.assert_allclose(sql.net_profit, result, rtol=1e-10, atol=1e-7)
        np.testing.assert_allclose(sql.net_margin, sql.net_profit / sql.net_revenue, atol=1e-12)

    def test_forecasts_and_model_evidence_persisted(self):
        pairs = [('forecasts','model_forecasts'),('validation','model_validation'),
                 ('diagnostics','model_diagnostics'),('monte_carlo','monte_carlo_2027')]
        for payload_key, table in pairs:
            with self.subTest(table=table):
                sql = query_df(DB, f'SELECT * FROM {table} ORDER BY rowid')
                payload = pd.DataFrame(self.payload[payload_key])
                self.assertEqual(len(sql), len(payload))
                pd.testing.assert_frame_equal(sql, payload, check_dtype=False, check_exact=False,
                                              atol=1e-7, rtol=1e-9)
        self.assertTrue(all(row['period'].startswith('2027-') for row in self.payload['forecasts']))

    def test_manifest_source_and_territorial_reconciliation(self):
        manifest = json.loads((ROOT/'data/pipeline_manifest.json').read_text('utf-8'))
        self.assertIn('SQLite', manifest['stages']['financeiro']['source'])
        self.assertEqual(self.payload['meta']['source'], 'SQLite')
        geographic = pd.DataFrame(self.payload['territorial'])
        sql = query_df(DB, 'SELECT * FROM v_territorial_monthly ORDER BY company_id,period,uf')
        geographic = geographic.sort_values(['company_id','period','uf']).reset_index(drop=True)
        pd.testing.assert_frame_equal(sql, geographic[sql.columns],check_dtype=False,check_exact=False,
                                      atol=1e-7,rtol=1e-9)
        sums = geographic.groupby(['company_id','period'])[['net_revenue','net_profit']].sum().reset_index()
        original=load_dashboard_monthly(DB)[['company_id','period','net_revenue','net_profit']]
        pd.testing.assert_frame_equal(sums, original, check_exact=False, atol=1e-7,rtol=1e-9)

if __name__=='__main__': unittest.main()
