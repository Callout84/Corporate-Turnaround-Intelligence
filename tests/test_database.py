"""Unit tests with small synthetic fixtures; no project data needed."""
from pathlib import Path
from contextlib import closing
import sqlite3
import tempfile
import unittest

import pandas as pd
from src.database import build_db, load_financial, open_db, query_df, MONTHLY_COLUMNS


def fixture():
    companies = pd.DataFrame([{'company_id':'C001','company_name':'Alfa Exemplo','sector':'Varejo','size':'Média'},
                              {'company_id':'C002','company_name':'Beta Exemplo','sector':'Varejo','size':'Média'}])
    amounts = dict(gross_revenue=1000, returns=50, sales_tax=100, variable_cost=400, logistic_cost=40,
                   inventory_loss=10, fixed_cost=100, payroll=120, admin_cost=60, depreciation=20,
                   interest=10, income_tax=18, inventory=200, inventory_begin=180, receivables=100,
                   cash=100, other_current_assets=0, noncurrent_assets=600, current_liabilities=300,
                   long_term_debt=200, equity=500, operational_cash_flow=100, investment=50,
                   customers=200, suppliers=15, default_rate=.02, retention_rate=.8, units_sold=100,
                   price=10, productivity=1.2)
    monthly = pd.DataFrame([dict(company_id=c, period=p, **amounts) for c in ('C001','C002') for p in ('2025-12','2026-01')])
    metrics = monthly[['company_id','period']].copy()
    metrics['net_profit'] = 72.
    metrics['driver'] = 'custos'
    metrics['roe'] = .144
    scenarios = pd.DataFrame([{'company_id':c,'scenario':s,'base_net_profit':72.,'payback_months':None}
                              for c in ('C001','C002') for s in ('Conservador','Otimista')])
    audit = pd.DataFrame([{'stage':'clean','issue':'duplicates','count':2,'action':'remove','detail':'fixture'}])
    return companies, monthly, metrics, scenarios, audit


class TestSQLite(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / 'data.sqlite'
        self.frames = fixture()
        build_db(self.path, *self.frames)

    def tearDown(self):
        self.temp.cleanup()

    def test_integrity_and_counts(self):
        with closing(open_db(self.path)) as conn:
            self.assertEqual(conn.execute('PRAGMA integrity_check').fetchall(), [('ok',)])
            self.assertEqual(conn.execute('PRAGMA foreign_key_check').fetchall(), [])
            self.assertEqual(conn.execute('PRAGMA foreign_keys').fetchone(), (1,))
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM v_financial').fetchone(), (4,))
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM scenarios').fetchone(), (4,))
            self.assertTrue(conn.execute('PRAGMA index_list(revenues)').fetchall())

    def test_financial_view(self):
        r = load_financial(self.path, company_id='C001', start='2026-01', end='2026-01').iloc[0]
        expected = dict(net_revenue=850, cogs=450, gross_profit=400, opex=280, ebitda=120,
                        ebit=100, net_profit=72, total_assets=1000, total_liabilities=500,
                        working_capital=100, balance_difference=0, metric_net_profit=72,
                        current_ratio=400/300, debt_ratio=.5, gross_margin=400/850, net_margin=72/850)
        for name, value in expected.items():
            with self.subTest(name=name):
                self.assertAlmostEqual(r[name], value)
        self.assertEqual(r['driver'], 'custos')

    def test_parameter_binding_and_read_only(self):
        self.assertTrue(load_financial(self.path, company_id="' OR 1=1 --").empty)
        self.assertEqual(len(load_financial(self.path, sector='Varejo')), 4)
        with closing(open_db(self.path)) as conn:
            with self.assertRaises(sqlite3.OperationalError):
                conn.execute('DELETE FROM revenues')

    def test_fk_enforced(self):
        with closing(open_db(self.path, readonly=False)) as conn:
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("INSERT INTO scenarios(company_id,scenario) VALUES('UNKNOWN','Fake')")
            conn.rollback()
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("INSERT INTO indicators(company_id,period) VALUES('C001','2026-02')")
            conn.rollback()

    def test_duplicate_rejected_and_old_db_preserved(self):
        company, monthly, metrics, scenarios, audit = self.frames
        original = self.path.read_bytes()
        duplicate = pd.concat([monthly, monthly.iloc[[0]]], ignore_index=True)
        with self.assertRaises(ValueError):
            build_db(self.path, company, duplicate, metrics, scenarios, audit)
        self.assertEqual(original, self.path.read_bytes())

    def test_transaction_failure_preserves_old_db(self):
        company, monthly, metrics, scenarios, audit = self.frames
        original = self.path.read_bytes()
        bad = audit.assign(count=-1)  # CHECK constraint fails after fact inserts
        with self.assertRaises(sqlite3.IntegrityError):
            build_db(self.path, company, monthly, metrics, scenarios, bad)
        self.assertEqual(original, self.path.read_bytes())

    def test_null_preserved(self):
        company, monthly, metrics, scenarios, audit = self.frames
        monthly = monthly.copy()
        monthly.loc[0,'gross_revenue'] = None
        build_db(self.path, company, monthly, metrics, scenarios, audit)
        with closing(open_db(self.path)) as conn:
            self.assertEqual(conn.execute("SELECT gross_revenue,net_profit FROM v_financial WHERE company_id='C001' AND period='2025-12'").fetchone(), (None,None))
            self.assertIsNone(conn.execute('SELECT payback_months FROM scenarios LIMIT 1').fetchone()[0])

    def test_queries(self):
        root = Path(__file__).resolve().parents[1] / 'sql'
        params = dict(company_id='C001', sector='Varejo', start='2025-12', end='2026-01')
        for filename in sorted(root.glob('0[1-6]_*.sql')):
            with self.subTest(filename=filename.name):
                df = query_df(self.path, filename.read_text(), params)
                if filename.name.startswith('06'):
                    self.assertTrue(df.empty)
                elif filename.name.startswith('04'):
                    self.assertTrue(df.empty) # fixture has only profits
                else:
                    self.assertFalse(df.empty)
        data = query_df(self.path, (root/'03_time_comparison.sql').read_text(), params)
        self.assertTrue(pd.isna(data.iloc[0]['mom_growth']))
        self.assertAlmostEqual(data.iloc[1]['mom_growth'],0)
        self.assertAlmostEqual(data.iloc[1]['cumulative_profit_selected'],144)


if __name__ == '__main__':
    unittest.main()
