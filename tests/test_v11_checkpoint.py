"""Checks the portable checkpoints and enhanced scenario payload."""
from pathlib import Path
import hashlib,json,unittest
import pandas as pd
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data'; ANALYTICS=DATA/'analytics'
def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
class CheckpointTests(unittest.TestCase):
    def test_cached_models_have_matching_evidence_and_seed(self):
        c=json.loads((DATA/'model_checkpoint.json').read_text())
        payload=json.loads((ANALYTICS/'payload.json').read_text())
        self.assertEqual(c['signature']['seed'],payload['meta']['seed'])
        self.assertEqual(c['signature']['model_sha256'],digest(ROOT/'src/models.py'))
        for fname,h in c['files'].items():
            with self.subTest(file=fname): self.assertEqual(digest(ANALYTICS/fname),h)
    def test_enhanced_scenario_metrics_sqlite_payload_and_csv(self):
        import sqlite3
        s=pd.read_csv(ANALYTICS/'scenarios.csv')
        with sqlite3.connect(DATA/'cti.sqlite') as c:
            db=pd.read_sql_query("SELECT company_id,scenario,projected_margin,projected_break_even,gap_to_break_even FROM scenarios",c)
        m=s.merge(db,on=['company_id','scenario'],suffixes=('_csv','_db'),validate='one_to_one')
        self.assertEqual(len(m),60)
        for field in ['projected_margin','projected_break_even','gap_to_break_even']:
            np.testing.assert_allclose(m[field+'_csv'],m[field+'_db'],rtol=1e-10,atol=.05,equal_nan=True)
        np.testing.assert_allclose(s.projected_margin,s.projected_net_profit/s.projected_net_revenue,rtol=1e-10,atol=1e-12,equal_nan=True)
    def test_portable_release_has_enhanced_payload(self):
        p=json.loads((ANALYTICS/'payload.json').read_text())
        self.assertEqual(p['meta']['version'],'1.0.0')
        self.assertEqual(p['meta']['release'],'primeira versão pública')
        self.assertEqual(p['meta']['source'],'SQLite')
        self.assertEqual(len(p['scenarios']),60)
        self.assertEqual(len(p['forecasts']),240)
        for row in p['scenarios']:
            for k in ('projected_margin','projected_break_even','gap_to_break_even','intervention_cost'):
                self.assertIn(k,row)
if __name__=='__main__': unittest.main()
