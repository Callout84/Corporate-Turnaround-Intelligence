import tempfile
import unittest
from pathlib import Path
import numpy as np
import pandas as pd
from src.models import (run_models, _check_input, _predict, _periods, _evaluation,
                        _choose, _summarize, DEV_ORIGINS)


class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rng = np.random.default_rng(42)
        rows=[]
        for co in ["A", "B", "C", "D"]:
            for i,p in enumerate(_periods("2021-01","2026-11")):
                rev=50000+i*250+4000*np.sin(i/12*2*np.pi)+rng.normal(0,200)
                profit=rev*.03+(ord(co)-66)*1200+rng.normal(0,170)
                rows.append({"company_id":co,"period":p,"net_revenue":rev,"net_profit":profit,
                             "cogs":rev*.63,"opex":rev*.3})
        cls.metrics=pd.DataFrame(rows)
        cls.tmp=tempfile.TemporaryDirectory()
        cls.forecasts, cls.validation, cls.diagnostics=run_models(cls.metrics,42,Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_forecast_dates_bounds(self):
        f=self.forecasts
        self.assertEqual(len(f),48)
        self.assertEqual(set(f.period),set(_periods("2027-01","2027-12")))
        self.assertEqual(set(f.horizon),set(range(2,14)))
        for target in ["revenue","profit"]:
            self.assertTrue((f[target+"_low"]<=f["forecast_"+target]).all())
            self.assertTrue((f["forecast_"+target]<=f[target+"_high"]).all())

    def test_validation_separate(self):
        v=self.validation
        self.assertEqual(len(v),16)
        self.assertEqual(len(v[v.selected]),4)
        h=v[v.split=="holdout"]
        self.assertTrue((h.n_predictions==44).all())
        self.assertTrue((h.mae>=0).all())
        self.assertTrue((h.rmse>=h.mae-1e-9).all())
        self.assertTrue(h[h.selected].empirical_band_coverage.between(0,1).all())

    def test_development_unchanged_when_future_altered(self):
        data=_check_input(self.metrics)
        a=_choose(_summarize(_evaluation(data,DEV_ORIGINS,"desenvolvimento",42)))
        future=data.copy()
        future.loc[future.period>="2025-01","net_profit"]+=1000000
        b=_choose(_summarize(_evaluation(future,DEV_ORIGINS,"desenvolvimento",42)))
        self.assertEqual(a,b)

    def test_duplicates_raises(self):
        with self.assertRaises(ValueError):
            _check_input(pd.concat([self.metrics,self.metrics.iloc[:1]]))

    def test_diagnostics(self):
        self.assertEqual(len(self.diagnostics),len(self.metrics))
        self.assertTrue(self.diagnostics.is_anomaly.any())
        self.assertTrue(self.diagnostics.anomaly_score.notna().all())
        self.assertTrue(self.diagnostics.groupby("company_id").cluster.nunique().eq(1).all())

    def test_explanation(self):
        e=pd.read_csv(Path(self.tmp.name)/"model_explainability.csv")
        self.assertEqual(e.groupby(["company_id","target"]).ngroups,8)
        self.assertTrue(e.interpretation.notna().all())
        self.assertTrue(e.cutoff.eq("2026-11").all())

    def test_monte_carlo(self):
        m=pd.read_csv(Path(self.tmp.name)/"monte_carlo_2027.csv")
        self.assertEqual(len(m),4)
        self.assertTrue((m.n_draws==2000).all())
        self.assertTrue(m.fraction_draws_negative_profit.between(0,1).all())
        for t in ("revenue","profit"):
            self.assertTrue((m[f"annual_{t}_p10"]<=m[f"annual_{t}_p50"]).all())
            self.assertTrue((m[f"annual_{t}_p50"]<=m[f"annual_{t}_p90"]).all())

    def test_artifacts(self):
        for name in ["forecasts", "model_validation","model_diagnostics",
                     "model_backtest_detail","model_band_calibration","monte_carlo_2027","model_explainability"]:
            self.assertTrue((Path(self.tmp.name)/(name+".csv")).is_file())

if __name__=="__main__":
    unittest.main()
