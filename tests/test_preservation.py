"""Regressão da base publicada privadamente em v1.0 (seed 42).

Não depende da presença de um checkout v1.0, não regenera os dados e
aceita finais de linha LF ou CRLF. Outras seeds continuam validando
qualidade/cobertura, não os digests específicos da base seed 42.
"""
from hashlib import sha256
from pathlib import Path
import json
import unittest
import pandas as pd
from src.data_engineering import validate, PERIODS

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data"
BASELINE={
    "raw/companies.csv":"cc24cac3715f143cc498f07d787d0181548b273820cce8dfc58f9131ed2116d9",
    "raw/monthly_raw.csv":"c4c7b92aab95c0e824588c650f320b48dfa4c925ed0911550bc7e2484532475a",
    "raw/recovery_extract.csv":"74dd85bb5d020b95d4be73a0c10aa4c3e956154987033210b2e6c4e087b9a1d3",
    "treated/audit.csv":"7d5c03e2f857e7ac955d7da3bd37c66bda3770d9f41d389800b69e8f419a1a0f",
    "treated/companies.csv":"cc24cac3715f143cc498f07d787d0181548b273820cce8dfc58f9131ed2116d9",
    "treated/monthly.csv":"049da725282c638e565e59cef525aacac42373b00f8a051d5a89bcec809fc4c4",
    "treated/quality_report.json":"97e85ded5c2b11cba2dc8b0eb1852ac6b0b7653dc5fe4195821428ba8bd8e433",
    "treated/transformation_log.csv":"0c7d897c6448e9232a4d38ecca97bd994213278c9fb75d3500d2b2c969a3525d",
}

def canonical_digest(path):
    """Hash de bytes normalizados apenas quanto ao final de linha."""
    return sha256(path.read_bytes().replace(b"\r\n",b"\n")).hexdigest()

class TestCheckpointPreservation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=json.loads((DATA/"treated/quality_report.json").read_text(encoding="utf-8"))
        cls.checkpoint=json.loads((DATA/"data_checkpoint.json").read_text(encoding="utf-8"))
        cls.companies=pd.read_csv(DATA/"treated/companies.csv")
        cls.monthly=pd.read_csv(DATA/"treated/monthly.csv")
        cls.audit=pd.read_csv(DATA/"treated/audit.csv")
        cls.raw=pd.read_csv(DATA/"raw/monthly_raw.csv",low_memory=False)

    def test_checkpoint_seed_agrees_with_quality_report(self):
        self.assertEqual(self.checkpoint["signature"]["seed"],self.report["seed"])
        self.assertIsInstance(self.report["seed"],int)

    def test_seed42_preserves_raw_and_treated_canonical_bytes(self):
        if self.report["seed"]!=42:
            self.skipTest("Hashes de v1.0 aplicáveis apenas à seed 42; testes de qualidade seguem ativos.")
        for rel,expected in BASELINE.items():
            with self.subTest(path=rel):
                self.assertEqual(canonical_digest(DATA/rel),expected)

    def test_coverage_and_accounting_integrity(self):
        validate(self.companies,self.monthly)
        self.assertEqual(len(self.raw),1432)
        self.assertEqual(len(self.monthly),1420)
        self.assertEqual(self.companies.sector.nunique(),10)
        self.assertTrue((self.monthly.groupby("company_id").period.nunique()==71).all())
        self.assertEqual(self.monthly.period.min(),"2021-01")
        self.assertEqual(self.monthly.period.max(),"2026-11")
        self.assertTrue((self.monthly[self.monthly.period.str.startswith("2026")].groupby("company_id").size()==11).all())
        self.assertNotIn("2026-12",set(self.monthly.period))
        self.assertEqual(len(PERIODS),71)

    def test_data_quality_contract_and_audit(self):
        self.assertEqual(int(self.monthly.isna().sum().sum()),0)
        self.assertEqual(self.monthly.duplicated(["company_id","period"]).sum(),0)
        audit=self.audit.set_index("issue")["count"].to_dict()
        self.assertEqual(audit["valores ausentes"],10)
        self.assertEqual(audit["recuperação de valores"],19)
        self.assertEqual(audit["duplicidades exatas"],12)
        self.assertEqual(audit["chaves órfãs"],4)
        self.assertEqual(audit["outliers e inconsistências"],5)
        self.assertIn("Sem imputação por zero",set(self.audit.detail))
        self.assertEqual(self.report["nulos_remanescentes"],0)
        self.assertEqual(self.report["duplicidades_remanescentes"],0)

    def test_no_geography_in_historical_source(self):
        # A fonte histórica não contempla localização de empresas. A dimensão
        # territorial sintética deve permanecer separada e reconciliada.
        self.assertEqual(set(self.companies.columns),{"company_id","company_name","sector","size"})
        forbidden={"uf","estado","municipio","município","city","state","country","region",
                   "regiao","região","latitude","longitude","lat","lon","cep","ibge","country_code",
                   "endereco","endereço","geography","location","geolocation"}
        self.assertTrue(forbidden.isdisjoint({x.casefold() for x in self.monthly.columns}))
