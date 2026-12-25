"""Synthetic territorial extension: validate database, geometry and conservation."""
from contextlib import closing
from pathlib import Path
import math
import tempfile
import unittest

import pandas as pd
from src.database import build_db, open_db, query_df
from src.territorial import (UF_DATA, REGIONS, synthetic_weights, install_territorial,
                             enrich_db, load_territorial, load_geography, load_geojson)
from tests.test_database import fixture

ROOT = Path(__file__).resolve().parents[1]
REG_BY_UF = {uf: reg for uf, _, _, reg in UF_DATA}


class TestTerritorial(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / 'data.sqlite'
        self.frames = fixture()
        build_db(self.path, *self.frames)
        enrich_db(self.path)

    def tearDown(self):
        self.temp.cleanup()

    def test_weights_are_integer_and_deterministic(self):
        for company in ['C001','C002', *[f'E{i:03d}' for i in range(1,21)]]:
            with self.subTest(company=company):
                weights = synthetic_weights(company)
                self.assertEqual(weights, synthetic_weights(company))
                self.assertTrue(6 <= len(weights) <= 8)
                self.assertEqual(len(weights), len({uf for uf, _ in weights}))
                self.assertEqual(sum(bps for _, bps in weights), 10_000)
                self.assertTrue(all(isinstance(bps,int) and bps>0 for _, bps in weights))
                self.assertEqual({REG_BY_UF[uf] for uf,_ in weights},set(REGIONS))

    def test_geometry_all_states_and_closed_rings(self):
        geometry = load_geojson(ROOT)
        self.assertEqual(geometry['metadata']['license'],'Public Domain')
        self.assertEqual(len(geometry['features']),27)
        for feature in geometry['features']:
            g = feature['geometry']
            self.assertIn(g['type'], ('Polygon','MultiPolygon'))
            polys = [g['coordinates']] if g['type']=='Polygon' else g['coordinates']
            for poly in polys:
                for ring in poly:
                    self.assertGreaterEqual(len({tuple(pt) for pt in ring}), 3)
                    self.assertEqual(ring[0],ring[-1])
                    self.assertTrue(all(len(pt)==2 and -75<=pt[0]<=-27 and -35<=pt[1]<=7 and
                                        math.isfinite(pt[0]) and math.isfinite(pt[1]) for pt in ring))

    def test_monthly_reconciliation_and_filters(self):
        allocated=load_territorial(self.path)
        self.assertEqual(len(allocated),2*sum(len(synthetic_weights(c)) for c in ('C001','C002')))
        actual=allocated.groupby(['company_id','period'])[['net_revenue','net_profit']].sum()
        expected=query_df(self.path,'SELECT company_id,period,net_revenue,net_profit FROM v_financial').set_index(['company_id','period']).sort_index()
        pd.testing.assert_frame_equal(actual.sort_index(),expected,check_exact=False,atol=1e-7,rtol=0)
        filtered=load_territorial(self.path,company_id='C002',sector='Varejo',start='2026-01',end='2026-01')
        self.assertEqual(set(filtered.company_id), {'C002'})
        self.assertEqual(set(filtered.period), {'2026-01'})
        self.assertTrue(load_territorial(self.path,company_id="' OR 1=1 --").empty)

    def test_sql_query_summary_and_weights(self):
        sql=(ROOT/'sql/07_territorial_summary.sql').read_text()
        summary=query_df(self.path,sql,{'company_id':'C001','sector':'Varejo','start':'2025-12','end':'2026-01'})
        self.assertEqual(len(summary),len(synthetic_weights('C001')))
        self.assertAlmostEqual(summary.net_revenue.sum(),1700.)
        self.assertAlmostEqual(summary.net_profit.sum(),144.)
        self.assertTrue(all(summary.months==2))
        self.assertTrue(all(summary.companies==1))
        weights=load_geography(self.path)
        self.assertEqual(len(weights),sum(len(synthetic_weights(c)) for c in ('C001','C002')))
        for _, total in weights.groupby('company_id').weight.sum().items():
            self.assertAlmostEqual(total,1.)

    def test_integrity_and_idempotence(self):
        before=self.path.read_bytes()
        enrich_db(self.path)
        self.assertEqual(before,self.path.read_bytes())
        with closing(open_db(self.path)) as conn:
            self.assertEqual(conn.execute('PRAGMA integrity_check').fetchall(), [('ok',)])
            self.assertEqual(conn.execute('PRAGMA foreign_key_check').fetchall(), [])
            self.assertEqual(conn.execute('SELECT count(*) FROM geography').fetchone()[0],27)

    def test_null_amounts_remain_null(self):
        companies, monthly, metrics, scenarios, audit=self.frames
        monthly=monthly.copy()
        monthly.loc[0,'gross_revenue']=None
        build_db(self.path,companies,monthly,metrics,scenarios,audit)
        enrich_db(self.path)
        missing=load_territorial(self.path,company_id='C001',start='2025-12',end='2025-12')
        self.assertTrue(missing.net_revenue.isna().all())
        self.assertTrue(missing.net_profit.isna().all())

    def test_transaction_respects_rollback(self):
        companies,monthly,metrics,scenarios,audit=self.frames
        build_db(self.path,companies,monthly,metrics,scenarios,audit)
        with closing(open_db(self.path,readonly=False)) as conn:
            conn.execute('BEGIN IMMEDIATE')
            install_territorial(conn)
            self.assertTrue(conn.in_transaction)
            conn.rollback()
            self.assertIsNone(conn.execute("SELECT name FROM sqlite_master WHERE name='geography'").fetchone())


class TestBundledTerritorial(unittest.TestCase):
    """Reconcile packaged 1,420 historical rows and deterministic definition."""
    def test_full_database_reconciliation(self):
        p=ROOT/'data/cti.sqlite'
        territory=load_territorial(p)
        financial=query_df(p,'SELECT company_id,period,net_revenue,net_profit FROM v_financial')
        grouped=territory.groupby(['company_id','period'],as_index=False)[['net_revenue','net_profit']].sum()
        actual=grouped.sort_values(['company_id','period']).reset_index(drop=True)
        expected=financial.sort_values(['company_id','period']).reset_index(drop=True)
        pd.testing.assert_frame_equal(actual,expected,check_exact=False,atol=1e-6,rtol=0)
        self.assertEqual(len(set(territory.uf)), 27)
        self.assertEqual(len(territory.groupby(['company_id','period','uf'])),len(territory))
        self.assertTrue((territory.weight>0).all())
        weight_sums=territory.groupby(['company_id','period']).weight.sum()
        self.assertTrue((weight_sums.sub(1.).abs()<1e-12).all())


if __name__=='__main__':
    unittest.main()
