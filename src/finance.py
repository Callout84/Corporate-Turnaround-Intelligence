"""Demonstrative monthly financial metrics and deterministic recovery scenarios.

All inputs and results represent fictitious companies. The scenario engine is
a sensitivity simulation, not a forecast or a recommendation about a real firm.
"""
from __future__ import annotations

from math import ceil
from typing import Mapping

import numpy as np
import pandas as pd


MONEY_COLUMNS = (
    "gross_revenue", "returns", "sales_tax", "variable_cost", "logistic_cost",
    "inventory_loss", "fixed_cost", "payroll", "admin_cost", "depreciation",
    "interest", "income_tax", "inventory", "inventory_begin", "receivables",
    "cash", "other_current_assets", "noncurrent_assets", "current_liabilities",
    "long_term_debt", "equity", "operational_cash_flow", "investment",
)
OPERATING_DRIVER_LABELS = {
    "returns": "Devoluções",
    "sales_tax": "Tributos sobre vendas",
    "variable_cost": "Custos de produção/mercadorias",
    "logistic_cost": "Logística",
    "inventory_loss": "Perdas de estoque",
    "fixed_cost": "Custos fixos",
    "payroll": "Folha de pagamento",
    "admin_cost": "Despesas administrativas",
    "depreciation": "Depreciação",
    "interest": "Juros/encargos financeiros",
}
# Monthly interventions and cost assumptions. The conservative scenario is less
# ambitious (and less expensive); optimistic assumes more operational changes.
PRESETS = {
    "conservador": {
        "demand_growth": .015, "price_change": .01,
        "production_cost_reduction": .025, "admin_reduction": .025,
        "logistic_reduction": .025, "inventory_loss_reduction": .08,
        "default_reduction": .10, "interest_reduction": .04,
        "productivity_gain": .02, "retention_gain": .005,
        "upfront_rate": .04, "monthly_cost_rate": .005,
        "ramp_months": 3, "risk": "Menor",
    },
    "moderado": {
        "demand_growth": .04, "price_change": .025,
        "production_cost_reduction": .06, "admin_reduction": .06,
        "logistic_reduction": .06, "inventory_loss_reduction": .15,
        "default_reduction": .20, "interest_reduction": .09,
        "productivity_gain": .05, "retention_gain": .015,
        "upfront_rate": .10, "monthly_cost_rate": .012,
        "ramp_months": 6, "risk": "Intermediário",
    },
    "otimista": {
        "demand_growth": .085, "price_change": .04,
        "production_cost_reduction": .12, "admin_reduction": .10,
        "logistic_reduction": .11, "inventory_loss_reduction": .25,
        "default_reduction": .35, "interest_reduction": .15,
        "productivity_gain": .10, "retention_gain": .025,
        "upfront_rate": .20, "monthly_cost_rate": .025,
        "ramp_months": 9, "risk": "Elevado",
    },
}


def safe_divide(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    """Return missing values for a non-positive or missing denominator.

    A negative or zero equity denominator must not be interpreted as a valid ROE.
    """
    return numerator.div(denominator.where(denominator.gt(0))).replace(
        [np.inf, -np.inf], np.nan
    )


def _past_value(frame: pd.DataFrame, column: str, months: int) -> pd.Series:
    """Look up the exact previous monthly observation, never bridge a gap."""
    idx = pd.MultiIndex.from_arrays([frame["company_id"], frame["_period"]])
    lookup = pd.Series(frame[column].to_numpy(), index=idx)
    past = pd.MultiIndex.from_arrays([frame["company_id"], frame["_period"] - months])
    return pd.Series(lookup.reindex(past).to_numpy(), index=frame.index)


def _add_peer_diagnostics(df: pd.DataFrame) -> pd.DataFrame:
    """Flag the largest cost ratio excess vs a same-period synthetic cohort.

    The comparator first seeks peers in both size and sector. Sectors in this
    pilot may contain only two entities, so a sector-only fallback is explicit.
    No difference is a causal estimate and a singleton does not have a benchmark.
    """
    by_sector_size = ["period", "sector", "size"]
    by_sector = ["period", "sector"]
    sector_size_count = df.groupby(by_sector_size, dropna=False)["company_id"].transform("size")
    sector_count = df.groupby(by_sector, dropna=False)["company_id"].transform("size")
    specific = sector_size_count.ge(2)
    count = sector_size_count.where(specific, sector_count)
    df["peer_count"] = count.astype(int) - 1
    df["peer_scope"] = np.select(
        [specific, sector_count.ge(2)], ["Setor e porte", "Setor"], default="Sem comparável"
    )

    ratio_cols = []
    gaps = []
    for field in OPERATING_DRIVER_LABELS:
        ratio = f"{field}_share"
        df[ratio] = safe_divide(df[field], df["net_revenue"])
        ratio_cols.append(ratio)
        by_size_median = df.groupby(by_sector_size, dropna=False)[ratio].transform("median")
        by_sector_median = df.groupby(by_sector, dropna=False)[ratio].transform("median")
        median = by_size_median.where(specific, by_sector_median).where(count.ge(2))
        gaps.append((df[ratio] - median).rename(field))

    for field in ("net_margin", "ebitda_margin", "gross_margin"):
        specific_median = df.groupby(by_sector_size, dropna=False)[field].transform("median")
        generic_median = df.groupby(by_sector, dropna=False)[field].transform("median")
        df[f"peer_{field}"] = specific_median.where(specific, generic_median).where(count.ge(2))

    gap_frame = pd.concat(gaps, axis=1)
    labels, bases, amounts = [], [], []
    cost_fields = list(OPERATING_DRIVER_LABELS)
    for i, row in gap_frame.iterrows():
        valid = row.dropna()
        if not valid.empty and valid.max() > 1e-10:
            field = valid.idxmax()
            labels.append(OPERATING_DRIVER_LABELS[field])
            amounts.append(float(valid[field] * df.at[i, "net_revenue"]))
            bases.append("Maior excesso proporcional ante mediana do grupo")
        else:
            vals = df.loc[i, cost_fields].astype(float).dropna()
            labels.append(OPERATING_DRIVER_LABELS[vals.idxmax()] if not vals.empty else "Sem dados")
            amounts.append(np.nan if valid.empty else 0.0)
            bases.append("Maior item de custo; excesso sobre referência não identificado")
    df["driver"] = labels
    df["driver_basis"] = bases
    df["driver_gap"] = amounts
    return df


def compute_metrics(monthly: pd.DataFrame, companies: pd.DataFrame) -> pd.DataFrame:
    """Calculate accounting identities and diagnostics for company-month rows."""
    required = {"company_id", "period", *MONEY_COLUMNS, "default_rate", "retention_rate"}
    missing = required.difference(monthly.columns)
    if missing:
        raise ValueError(f"monthly sem colunas financeiras: {sorted(missing)}")
    if monthly.duplicated(["company_id", "period"]).any():
        raise ValueError("Chave empresa-período duplicada")
    df = monthly.copy()
    # Keep company descriptors from the authoritative company master.
    master_fields = ["company_id", "company_name", "sector", "size"]
    df = df.drop(columns=[c for c in master_fields[1:] if c in df.columns])
    df = df.merge(companies[master_fields], on="company_id", how="left", validate="many_to_one")
    if df[master_fields[1:]].isna().any().any():
        raise ValueError("Empresa sem cadastro completo")
    if df.empty:
        raise ValueError("Série financeira vazia")
    df["_period"] = pd.PeriodIndex(df["period"].astype(str), freq="M")
    df = df.sort_values(["company_id", "_period"]).reset_index(drop=True)

    df["net_revenue"] = df["gross_revenue"] - df["returns"] - df["sales_tax"]
    df["cogs"] = df["variable_cost"] + df["logistic_cost"] + df["inventory_loss"]
    df["gross_profit"] = df["net_revenue"] - df["cogs"]
    df["opex"] = df["fixed_cost"] + df["payroll"] + df["admin_cost"]
    df["ebitda"] = df["gross_profit"] - df["opex"]
    df["ebit"] = df["ebitda"] - df["depreciation"]
    df["ebt"] = df["ebit"] - df["interest"]
    df["net_profit"] = df["ebt"] - df["income_tax"]

    for output, numerator in (
        ("gross_margin", "gross_profit"), ("operating_margin", "ebit"),
        ("ebitda_margin", "ebitda"), ("net_margin", "net_profit"),
        ("cogs_share", "cogs"), ("opex_share", "opex"),
    ):
        df[output] = safe_divide(df[numerator], df["net_revenue"])

    df["current_assets"] = df["inventory"] + df["receivables"] + df["cash"] + df["other_current_assets"]
    df["assets"] = df["current_assets"] + df["noncurrent_assets"]
    # Historical field name: total_debt = total liabilities, not exclusively loans.
    df["total_debt"] = df["current_liabilities"] + df["long_term_debt"]
    df["working_capital"] = df["current_assets"] - df["current_liabilities"]
    df["current_ratio"] = safe_divide(df["current_assets"], df["current_liabilities"])
    df["debt_ratio"] = safe_divide(df["total_debt"], df["assets"])
    df["balance_difference"] = df["assets"] - df["total_debt"] - df["equity"]
    prior_equity = _past_value(df, "equity", 1)
    avg_equity = ((df["equity"] + prior_equity) / 2).where(
        df["equity"].gt(0) & prior_equity.gt(0)
    )
    avg_assets = (df["assets"] + _past_value(df, "assets", 1)) / 2
    df["roe"] = safe_divide(df["net_profit"], avg_equity)
    df["roa"] = safe_divide(df["net_profit"], avg_assets)
    df["break_even"] = safe_divide(df["opex"], df["gross_margin"])
    df["inventory_turnover"] = safe_divide(df["cogs"], (df["inventory"] + df["inventory_begin"]) / 2)

    for months, suffix in [(1, "mom"), (12, "yoy")]:
        prior_rev = _past_value(df, "net_revenue", months)
        prior_profit = _past_value(df, "net_profit", months)
        df[f"{suffix}_growth"] = safe_divide(df["net_revenue"] - prior_rev, prior_rev)
        df[f"profit_change_{suffix}"] = df["net_profit"] - prior_profit
        df[f"revenue_change_{suffix}"] = df["net_revenue"] - prior_rev

    company_groups = df.groupby("company_id", sort=False)
    df["cumulative_profit"] = company_groups["net_profit"].cumsum()
    df["cumulative_revenue"] = company_groups["net_revenue"].cumsum()
    annual_groups = df.groupby(["company_id", df["_period"].dt.year])
    df["ytd_profit"] = annual_groups["net_profit"].cumsum()
    df["ytd_revenue"] = annual_groups["net_revenue"].cumsum()
    df["financial_status"] = np.select(
        [df["net_profit"].gt(.005), df["net_profit"].lt(-.005), df["net_profit"].notna()],
        ["Lucro", "Prejuízo", "Equilíbrio"], default="Sem dados"
    )

    df = _add_peer_diagnostics(df)
    return df.drop(columns="_period")


def simulate_scenario(base: Mapping, parameters: Mapping) -> dict:
    """Simulate a fully implemented monthly run-rate and separate cost/cash proxy.

    Inputs are fractions, not percentages. The 0.35 elasticity and default tax
    rate of 24% are fictional assumptions, not market or legal facts.
    """
    p = parameters
    f = lambda key: float(base[key])
    k = lambda key: float(p[key])
    if f("gross_revenue") <= 0 or f("net_revenue") <= 0:
        raise ValueError("Simulador requer receita bruta e líquida positivas")
    for key in ("production_cost_reduction", "admin_reduction", "logistic_reduction",
                "inventory_loss_reduction", "default_reduction", "interest_reduction",
                "retention_gain"):
        if not 0 <= k(key) <= 1:
            raise ValueError(f"{key} deve estar entre zero e um")
    if k("price_change") <= -1 or k("productivity_gain") < 0:
        raise ValueError("Preço final deve ser positivo, ganho de produtividade não negativo")
    if min(k("upfront_rate"), k("monthly_cost_rate"), k("ramp_months")) < 0:
        raise ValueError("Custos e prazo devem ser não negativos")

    retention_effect = min(k("retention_gain"), max(0.0, 1 - f("retention_rate")))
    volume_factor = max(0.0, 1 + k("demand_growth") + retention_effect - .35 * k("price_change"))
    gross = f("gross_revenue") * volume_factor * (1 + k("price_change"))
    return_ratio = f("returns") / f("gross_revenue") + max(0, k("production_cost_reduction") - .08) * .10
    projected_net_revenue = gross * (1 - return_ratio - f("sales_tax") / f("gross_revenue"))
    cogs = volume_factor * (
        f("variable_cost") * (1 - k("production_cost_reduction"))
        + f("logistic_cost") * (1 - k("logistic_reduction"))
        + f("inventory_loss") * (1 - k("inventory_loss_reduction"))
    )
    recurring_cost = f("net_revenue") * k("monthly_cost_rate")
    opex = f("fixed_cost") + f("payroll") / (1 + k("productivity_gain")) + f("admin_cost") * (1 - k("admin_reduction")) + recurring_cost
    ebitda = projected_net_revenue - cogs - opex
    projected_ebt = ebitda - f("depreciation") - f("interest") * (1 - k("interest_reduction"))
    tax_rate = min(max(f("income_tax") / f("ebt"), 0), 1) if f("ebt") > 0 else .24
    projected_profit = projected_ebt - max(0, projected_ebt) * tax_rate
    upfront = f("net_revenue") * k("upfront_rate")
    delta = projected_profit - f("net_profit")
    ramp = int(k("ramp_months"))

    # Additional v1.1 diagnostics: no change to previously calculated results.
    # Margins are decimal fractions; the break-even is monthly net revenue
    # needed to reach EBITDA = 0 under the fixed-variable cost assumption.
    base_margin = f("net_profit") / f("net_revenue")
    projected_margin = projected_profit / projected_net_revenue if projected_net_revenue > 0 else None
    base_cogs = f("variable_cost") + f("logistic_cost") + f("inventory_loss")
    base_opex = f("fixed_cost") + f("payroll") + f("admin_cost")
    base_gross_margin = (f("net_revenue") - base_cogs) / f("net_revenue")
    projected_gross_margin = (
        (projected_net_revenue - cogs) / projected_net_revenue if projected_net_revenue > 0 else None
    )
    base_break_even = base_opex / base_gross_margin if base_gross_margin > 0 else None
    projected_break_even = (
        opex / projected_gross_margin
        if projected_gross_margin is not None and projected_gross_margin > 0 else None
    )
    # Positive gap: revenue shortfall; negative gap: revenue headroom.
    gap_to_break_even = (
        projected_break_even - projected_net_revenue if projected_break_even is not None else None
    )
    base_gap_to_break_even = base_break_even - f("net_revenue") if base_break_even is not None else None
    return {
        "base_period": str(base["period"]),
        "base_net_profit": f("net_profit"),
        "projected_net_profit": projected_profit,
        "profit_delta": delta,
        "base_net_revenue": f("net_revenue"),
        "projected_net_revenue": projected_net_revenue,
        "projected_gross_revenue": gross,
        "projected_ebitda": ebitda,
        "projected_ebt": projected_ebt,
        "intervention_cost": upfront,
        "monthly_intervention_cost": recurring_cost,
        "payback_months": ramp + ceil(upfront / delta) if delta > .005 else None,
        "recovery_months": (ramp if f("net_profit") <= 0 else 0) if projected_profit > .005 else None,
        "cash_default_recovery": projected_net_revenue * f("default_rate") * k("default_reduction"),
        "volume_factor": volume_factor,
        "base_margin": base_margin,
        "projected_margin": projected_margin,
        "margin_delta": projected_margin - base_margin if projected_margin is not None else None,
        "base_gross_margin": base_gross_margin,
        "projected_gross_margin": projected_gross_margin,
        "base_break_even": base_break_even,
        "projected_break_even": projected_break_even,
        "gap_to_break_even": gap_to_break_even,
        "base_gap_to_break_even": base_gap_to_break_even,
        "break_even_delta": (
            projected_break_even - base_break_even
            if projected_break_even is not None and base_break_even is not None else None
        ),
        "projected_cogs": cogs,
        "projected_opex": opex,
        **{name: val for name, val in p.items()},
    }


def build_scenarios(metrics: pd.DataFrame) -> pd.DataFrame:
    """Produce three independent sensitivity scenarios for each latest monthly row."""
    latest_rows = metrics.sort_values("period").groupby("company_id", as_index=False).tail(1)
    output = []
    for _, base in latest_rows.sort_values("company_id").iterrows():
        for scenario, params in PRESETS.items():
            output.append({
                "company_id": base["company_id"],
                "scenario": scenario,
                **simulate_scenario(base, params),
            })
    return pd.DataFrame(output)
