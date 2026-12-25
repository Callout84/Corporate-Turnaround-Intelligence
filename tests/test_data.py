import tempfile
import unittest
from pathlib import Path
import numpy as np
import pandas as pd
from src.data_engineering import generate,inject_faults,clean,validate,run_data

class TestDataEngineering(unittest.TestCase):
    def test_reproducibility_and_seed(self):
        a,b=generate(42)
        c,d=generate(42)
        pd.testing.assert_frame_equal(a,c)
        pd.testing.assert_frame_equal(b,d)
        self.assertFalse(b.equals(generate(43)[1]))

    def test_coverage_and_uniqueness(self):
        a,b=generate(42)
        self.assertEqual(a.sector.nunique(),10)
        self.assertEqual(len(a),20)
        self.assertEqual(len(b),1420)
        self.assertEqual(b.period.min(),"2021-01")
        self.assertEqual(b.period.max(),"2026-11")
        self.assertEqual(len(b[b.period.str[:4]=="2026"]),220)
        self.assertEqual(b.duplicated(["company_id","period"]).sum(),0)
        validate(a,b)

    def test_reconciliation_and_fault_recovery(self):
        a,truth=generate(42)
        raw,aux=inject_faults(truth,42)
        self.assertEqual(len(raw),1432)
        b,audit,changes=clean(raw,a,aux)
        pd.testing.assert_frame_equal(b,truth,check_dtype=False)
        counts=audit.set_index("issue")["count"].to_dict()
        self.assertEqual(counts["duplicidades exatas"],12)
        self.assertEqual(counts["valores ausentes"],10)
        self.assertEqual(counts["chaves órfãs"],4)
        self.assertEqual(counts["outliers e inconsistências"],5)
        self.assertEqual(len(changes),42)

    def test_no_silent_fill(self):
        a,b=generate(42)
        raw,aux=inject_faults(b,42)
        with self.assertRaisesRegex(ValueError,"Extrato auxiliar ausente"):
            clean(raw,a,aux.iloc[1:])

    def test_balance_and_gross_revenue(self):
        _,m=generate(42)
        assets=m.cash+m.inventory+m.receivables+m.other_current_assets+m.noncurrent_assets
        rhs=m.current_liabilities+m.long_term_debt+m.equity
        np.testing.assert_allclose(assets,rhs,atol=.011,rtol=0)
        np.testing.assert_allclose(m.gross_revenue,m.units_sold*m.price,atol=.011,rtol=0)
        self.assertTrue((m.inventory_begin>0).all())

    def test_inventory_continuity(self):
        _,m=generate(42)
        prev=m.groupby("company_id").inventory.shift()
        self.assertTrue(np.allclose(m.loc[prev.notna(),"inventory_begin"],prev.dropna(),atol=.011,rtol=0))

    def test_pipeline_outputs(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            a,b,audit=run_data(42,p)
            for rel in ["raw/companies.csv","raw/monthly_raw.csv","raw/recovery_extract.csv","treated/companies.csv",
                        "treated/monthly.csv","treated/audit.csv","treated/transformation_log.csv","treated/quality_report.json"]:
                self.assertTrue((p/rel).is_file(),rel)
            loaded=pd.read_csv(p/"treated/monthly.csv")
            pd.testing.assert_frame_equal(loaded,b,check_dtype=False)
            self.assertEqual(int(b.isna().sum().sum()),0)
