import unittest

import numpy as np
import pandas as pd

from src.finance import PRESETS, build_scenarios, compute_metrics, simulate_scenario


def _fixture():
    company = pd.DataFrame([
        {"company_id": "F1", "company_name": "Empresa Fictícia Um", "sector": "Piloto", "size": "Médio"},
        {"company_id": "F2", "company_name": "Empresa Fictícia Dois", "sector": "Piloto", "size": "Médio"},
    ])
    rows = []
    for id_ in ["F1", "F2"]:
        for period in ["2025-01", "2025-02", "2026-01", "2026-02"]:
            row = {
                "company_id": id_, "period": period, "gross_revenue": 1000.,
                "returns": 20., "sales_tax": 80., "variable_cost": 400.,
                "logistic_cost": 50., "inventory_loss": 10., "fixed_cost": 100.,
                "payroll": 120., "admin_cost": 80., "depreciation": 25.,
                "interest": 30., "income_tax": 17., "inventory": 150.,
                "inventory_begin": 100., "receivables": 100., "cash": 100.,
                "other_current_assets": 50., "noncurrent_assets": 600.,
                "current_liabilities": 200., "long_term_debt": 300.,
                "equity": 500., "operational_cash_flow": 100., "investment": 10.,
                "customers": 12, "suppliers": 4, "default_rate": .03, "retention_rate": .8,
                "units_sold": 10, "price": 100., "productivity": 100.,
            }
            if period.startswith("2026"):
                row["gross_revenue"] *= 1.1
            if id_ == "F2":
                row["variable_cost"] = 550.
                row["income_tax"] = 0.
            rows.append(row)
    return pd.DataFrame(rows), company


class FinanceTests(unittest.TestCase):
    def setUp(self):
        self.raw, self.companies = _fixture()
        self.metrics = compute_metrics(self.raw, self.companies)
        self.base = self.metrics.iloc[0]

    def test_accounting_identity(self):
        b = self.base
        self.assertAlmostEqual(b["net_revenue"], 900.)
        self.assertAlmostEqual(b["cogs"], 460.)
        self.assertAlmostEqual(b["gross_profit"], 440.)
        self.assertAlmostEqual(b["opex"], 300.)
        self.assertAlmostEqual(b["ebitda"], 140.)
        self.assertAlmostEqual(b["ebit"], 115.)
        self.assertAlmostEqual(b["ebt"], 85.)
        self.assertAlmostEqual(b["net_profit"], 68.)
        self.assertAlmostEqual(b["net_margin"], 68 / 900)
        self.assertAlmostEqual(b["assets"], 1000.)
        self.assertAlmostEqual(b["balance_difference"], 0.)
        self.assertAlmostEqual(b["current_ratio"], 2.)
        self.assertAlmostEqual(b["debt_ratio"], .5)
        self.assertAlmostEqual(b["working_capital"], 200.)
        self.assertAlmostEqual(b["break_even"], 300. / (440 / 900))
        self.assertAlmostEqual(b["inventory_turnover"], 460. / 125)

    def test_returns_and_missing_denominator(self):
        self.assertTrue(np.isnan(self.base["roe"]))
        self.assertTrue(np.isnan(self.base["roa"]))
        self.assertAlmostEqual(self.metrics.iloc[1]["roe"], .136)
        self.assertAlmostEqual(self.metrics.iloc[1]["roa"], .068)
        raw = self.raw.copy()
        raw.loc[0, "net_revenue"] = 0
        raw.loc[0, "gross_revenue"] = 100
        raw.loc[1, "current_liabilities"] = 0
        raw.loc[1, "equity"] = -100
        result = compute_metrics(raw, self.companies)
        self.assertTrue(np.isnan(result.iloc[0]["gross_margin"]))
        self.assertTrue(np.isnan(result.iloc[1]["current_ratio"]))
        self.assertTrue(np.isnan(result.iloc[1]["roe"]))

    def test_growth_exact_month_and_year(self):
        b = self.metrics.loc[(self.metrics.company_id.eq("F1")) & self.metrics.period.eq("2026-01")].iloc[0]
        self.assertTrue(np.isnan(b["mom_growth"]))
        self.assertAlmostEqual(b["yoy_growth"], 100 / 900)
        self.assertAlmostEqual(b["cumulative_profit"], 2 * 68 + b["net_profit"])
        self.assertAlmostEqual(b["ytd_profit"], b["net_profit"])

    def test_peer_diagnostic(self):
        f2 = self.metrics.loc[self.metrics.company_id.eq("F2")].iloc[0]
        self.assertEqual(f2["peer_scope"], "Setor e porte")
        self.assertEqual(f2["peer_count"], 1)
        self.assertEqual(f2["driver"], "Custos de produção/mercadorias")
        self.assertAlmostEqual(f2["driver_gap"], 75.)
        self.assertEqual(f2["financial_status"], "Prejuízo")

    def test_duplicate_keys_raise(self):
        with self.assertRaises(ValueError):
            compute_metrics(pd.concat([self.raw, self.raw.iloc[[0]]]), self.companies)

    def test_scenario_zero_actions_preserve_profit(self):
        params = {k: 0 for k in PRESETS["moderado"] if k != "risk"}
        params["risk"] = "Teste"
        no_action = simulate_scenario(self.base, params)
        self.assertAlmostEqual(no_action["projected_net_revenue"], self.base["net_revenue"])
        self.assertAlmostEqual(no_action["projected_net_profit"], self.base["net_profit"])
        self.assertAlmostEqual(no_action["profit_delta"], 0., places=10)
        self.assertIsNone(no_action["payback_months"])
        self.assertEqual(no_action["recovery_months"], 0)

    def test_default_only_changes_cash_proxy(self):
        params = PRESETS["conservador"].copy()
        params["default_reduction"] = 0
        without = simulate_scenario(self.base, params)
        params["default_reduction"] = .2
        with_default = simulate_scenario(self.base, params)
        self.assertAlmostEqual(without["projected_net_profit"], with_default["projected_net_profit"])
        self.assertGreater(with_default["cash_default_recovery"], 0)
        self.assertEqual(without["cash_default_recovery"], 0)

    def test_scenarios_use_latest_and_are_deterministic(self):
        a = build_scenarios(self.metrics)
        b = build_scenarios(self.metrics)
        pd.testing.assert_frame_equal(a, b)
        self.assertEqual(len(a), 6)
        self.assertEqual(set(a["base_period"]), {"2026-02"})
        self.assertEqual(set(a["scenario"]), set(PRESETS))
        self.assertTrue(np.allclose(a["profit_delta"], a["projected_net_profit"] - a["base_net_profit"]))
        self.assertTrue((a["intervention_cost"] > 0).all())

    def test_scenario_margins_and_break_even(self):
        s = simulate_scenario(self.base, PRESETS["moderado"])
        self.assertAlmostEqual(s["base_margin"], self.base["net_margin"])
        self.assertAlmostEqual(s["projected_margin"], s["projected_net_profit"] / s["projected_net_revenue"])
        self.assertAlmostEqual(s["margin_delta"], s["projected_margin"] - s["base_margin"])
        self.assertAlmostEqual(s["base_break_even"], self.base["break_even"])
        projected_gross_margin = (s["projected_net_revenue"] - s["projected_cogs"]) / s["projected_net_revenue"]
        self.assertAlmostEqual(s["projected_gross_margin"], projected_gross_margin)
        self.assertAlmostEqual(s["projected_break_even"], s["projected_opex"] / projected_gross_margin)
        self.assertAlmostEqual(s["gap_to_break_even"], s["projected_break_even"] - s["projected_net_revenue"])
        self.assertAlmostEqual(s["base_gap_to_break_even"], s["base_break_even"] - s["base_net_revenue"])
        self.assertAlmostEqual(s["break_even_delta"], s["projected_break_even"] - s["base_break_even"])
        self.assertAlmostEqual(s["intervention_cost"], self.base["net_revenue"] * PRESETS["moderado"]["upfront_rate"])
        self.assertAlmostEqual(s["monthly_intervention_cost"], self.base["net_revenue"] * PRESETS["moderado"]["monthly_cost_rate"])

    def test_break_even_unavailable_at_nonpositive_margin(self):
        base = self.base.copy()
        base["variable_cost"] = 1000.
        params = {k: 0 for k in PRESETS["moderado"] if k != "risk"}
        s = simulate_scenario(base, params)
        self.assertLess(s["projected_gross_margin"], 0)
        self.assertIsNone(s["base_break_even"])
        self.assertIsNone(s["projected_break_even"])
        self.assertIsNone(s["base_gap_to_break_even"])
        self.assertIsNone(s["gap_to_break_even"])
        self.assertIsNone(s["break_even_delta"])

    def test_zero_projected_revenue_has_no_margin(self):
        params = PRESETS["moderado"].copy()
        params["demand_growth"] = -2
        s = simulate_scenario(self.base, params)
        self.assertEqual(s["volume_factor"], 0)
        self.assertEqual(s["projected_net_revenue"], 0)
        self.assertIsNone(s["projected_margin"])
        self.assertIsNone(s["projected_gross_margin"])
        self.assertIsNone(s["projected_break_even"])
        self.assertIsNone(s["margin_delta"])
        self.assertIsNone(s["gap_to_break_even"])

    def test_invalid_input(self):
        params = PRESETS["conservador"].copy()
        params["default_reduction"] = 1.1
        with self.assertRaises(ValueError):
            simulate_scenario(self.base, params)


if __name__ == "__main__":
    unittest.main()
