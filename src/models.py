"""Modelos experimentais sobre dados sintéticos; nenhuma inferência de mercado real."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.ensemble import IsolationForest, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

TARGETS = {"revenue": "net_revenue", "profit": "net_profit"}
MODELS = ("sazonal_ingenuo", "ultimo_valor", "ridge", "random_forest")
DEV_ORIGINS = ("2022-11", "2023-11")
CAL_ORIGIN = "2024-11"
HOLDOUT_ORIGIN = "2025-11"
FINAL_ORIGIN = "2026-11"


def _periods(start: str, stop: str) -> list[str]:
    return [str(p) for p in pd.period_range(start, stop, freq="M")]


def _target_periods(origin: str) -> list[str]:
    year = int(origin[:4]) + 1
    return _periods(f"{year}-01", f"{year}-12")


def _date_features(periods) -> np.ndarray:
    p = pd.PeriodIndex(periods, freq="M")
    t = (p.year.to_numpy() - 2021) + (p.month.to_numpy() - 1) / 12
    m = 2 * np.pi * (p.month.to_numpy() - 1) / 12
    return np.column_stack([t, np.sin(m), np.cos(m), np.sin(2*m), np.cos(2*m)])


def _predict(train: pd.DataFrame, periods: list[str], target: str, model: str,
             seed: int) -> np.ndarray:
    """Only date features are used; future financial covariates are never consulted."""
    values = train[TARGETS[target]].to_numpy(float)
    if not len(values):
        raise ValueError("Histórico vazio")
    if model == "ultimo_valor":
        pred = np.repeat(values[-1], len(periods))
    elif model == "sazonal_ingenuo":
        last_month = dict(zip(train.period.str[-2:], values))
        pred = np.array([last_month.get(p[-2:], values[-1]) for p in periods])
    else:
        x = _date_features(train.period)
        if model == "ridge":
            obj = Ridge(alpha=0.1)
        elif model == "random_forest":
            # Fixed, modest complexity. No hyperparameter selection on holdout.
            obj = RandomForestRegressor(n_estimators=45, max_depth=5,
                                        min_samples_leaf=3, random_state=seed, n_jobs=1)
        else:
            raise ValueError(f"Modelo desconhecido: {model}")
        obj.fit(x, values)
        pred = obj.predict(_date_features(periods))
    # A net revenue forecast below zero is not useful in this teaching simulation.
    return np.maximum(pred, 0) if target == "revenue" else pred


def _scale(train: pd.DataFrame) -> float:
    """Scale shared for both targets; avoids division by near-zero profit."""
    return max(float(train.net_revenue.tail(12).abs().mean()), 1.0)


def _check_input(metrics: pd.DataFrame) -> pd.DataFrame:
    required = {"company_id", "period", *TARGETS.values()}
    if required - set(metrics):
        raise ValueError(f"Colunas ausentes: {sorted(required-set(metrics))}")
    data = metrics.copy()
    data["period"] = data.period.astype(str)
    if data.duplicated(["company_id", "period"]).any():
        raise ValueError("Chaves empresa/período duplicadas na série de modelos")
    if data.company_id.isna().any():
        raise ValueError("Empresa ausente")
    for col in TARGETS.values():
        data[col] = pd.to_numeric(data[col], errors="coerce")
        if not np.isfinite(data[col]).all():
            raise ValueError(f"Dados inválidos em {col}")
    expected = set(_periods("2021-01", FINAL_ORIGIN))
    if data.empty or any(set(g.period) != expected for _,g in data.groupby("company_id")):
        raise ValueError("Cada série deve conter todos os meses de 2021-01 a 2026-11, sem futuro")
    return data.sort_values(["company_id", "period"]).reset_index(drop=True)


def _evaluation(data: pd.DataFrame, origins: tuple[str, ...], split: str,
                seed: int, choices: dict[str, str] | None = None) -> pd.DataFrame:
    rows = []
    for origin in origins:
        requested = _target_periods(origin)
        for company, hist in data.groupby("company_id", sort=True):
            train = hist[hist.period <= origin]
            observed = hist[hist.period.isin(requested)]
            if observed.empty:
                continue
            scale = _scale(train)
            for target, col in TARGETS.items():
                candidates = MODELS if choices is None else (choices[target],)
                for model in candidates:
                    pred = _predict(train, observed.period.tolist(), target, model, seed)
                    for p, y, yh in zip(observed.period, observed[col], pred):
                        rows.append({"split": split, "train_cutoff": origin,
                                     "company_id": company, "period": p, "target": target,
                                     "model": model, "actual": float(y), "prediction": float(yh),
                                     "error": float(y-yh), "scale": scale})
    return pd.DataFrame(rows)


def _summarize(evaluated: pd.DataFrame, selected: dict[str, str] | None = None) -> pd.DataFrame:
    rows = []
    for (split, target, model), group in evaluated.groupby(["split", "target", "model"], sort=False):
        error = group.error.to_numpy()
        # Company weighting is equal (all companies have the same date coverage).
        nmae = float(np.mean(np.abs(error) / group.scale.to_numpy()))
        rows.append({"split": split, "target": target, "model": model,
                     "mae": float(np.mean(np.abs(error))),
                     "rmse": float(np.sqrt(np.mean(error**2))),
                     "normalized_mae": nmae, "n_predictions": len(group),
                     "selected": selected.get(target) == model if selected else False,
                     "train_cutoff": ", ".join(sorted(group.train_cutoff.unique())),
                     "empirical_band_coverage": np.nan})
    return pd.DataFrame(rows)


def _choose(summary: pd.DataFrame) -> dict[str, str]:
    result = {}
    for target in TARGETS:
        rows = summary[summary.target == target].set_index("model")
        # Tie-breaker favors simpler models; selection is independent of holdout.
        result[target] = min(MODELS, key=lambda m: (rows.loc[m,"normalized_mae"], MODELS.index(m)))
    return result


def _calibrated_bands(cal: pd.DataFrame) -> dict[str, tuple[float, float]]:
    result = {}
    for target in TARGETS:
        group = cal[cal.target == target]
        residuals = group.error / group.scale
        q10, q90 = np.quantile(residuals, [0.1, 0.9])
        result[target] = (min(float(q10), 0.0), max(float(q90), 0.0))
    return result


def _forecast(data: pd.DataFrame, selected: dict[str,str], bands: dict[str,tuple[float,float]],
              seed: int) -> pd.DataFrame:
    rows = []
    periods = _target_periods(FINAL_ORIGIN)
    for company, train in data.groupby("company_id", sort=True):
        scale = _scale(train)
        pred = {k:_predict(train, periods, k, selected[k], seed) for k in TARGETS}
        for i,p in enumerate(periods):
            yrev, yprofit = pred["revenue"][i], pred["profit"][i]
            rlo, rhi = bands["revenue"]
            plo, phi = bands["profit"]
            rows.append({"company_id": company, "period": p,
                         "forecast_revenue": float(yrev), "forecast_profit": float(yprofit),
                         "revenue_low": float(max(0, yrev+scale*rlo)),
                         "revenue_high": float(yrev+scale*rhi),
                         "profit_low": float(yprofit+scale*plo),
                         "profit_high": float(yprofit+scale*phi),
                         "model": f"Receita: {selected['revenue']} | Lucro: {selected['profit']}",
                         "revenue_model": selected["revenue"], "profit_model": selected["profit"],
                         "cutoff": FINAL_ORIGIN,
                         "horizon": pd.Period(p, "M").ordinal-pd.Period(FINAL_ORIGIN, "M").ordinal})
    return pd.DataFrame(rows)


def _coverage(hold: pd.DataFrame, summary: pd.DataFrame,
              selected: dict[str,str], bands: dict[str,tuple[float,float]]) -> pd.DataFrame:
    for target, model in selected.items():
        g = hold[(hold.target == target) & (hold.model == model)]
        qlo,qhi = bands[target]
        lower,upper = g.prediction + qlo*g.scale, g.prediction + qhi*g.scale
        if target == "revenue":
            lower = lower.clip(lower=0)
        coverage = float(((g.actual >= lower)&(g.actual <= upper)).mean())
        summary.loc[(summary.split=="holdout")&(summary.target==target)&
                    (summary.model==model), "empirical_band_coverage"] = coverage
    return summary


def _diagnostics(data: pd.DataFrame, seed: int) -> pd.DataFrame:
    """Descriptive unsupervised models, not classifiers of business failures."""
    result = data[["company_id","period"]].copy()
    rev = data.net_revenue.replace(0,np.nan)
    result["net_margin"] = data.net_profit / rev
    costs = data.get("cogs", data.net_revenue-data.net_profit) + data.get("opex",0)
    result["cost_ratio"] = costs/rev
    result["revenue_growth"] = data.groupby("company_id",sort=False).net_revenue.pct_change(fill_method=None)
    result["anomaly_score"] = np.nan
    result["is_anomaly"] = False
    columns = ["net_margin","cost_ratio","revenue_growth"]
    for company,g in result.groupby("company_id",sort=False):
        # First missing growth is left blank in output; median only for fitting unsupervised features.
        features = g[columns].replace([np.inf,-np.inf],np.nan)
        features = features.fillna(features.median()).fillna(0)
        x = StandardScaler().fit_transform(features)
        model = IsolationForest(n_estimators=70, contamination=0.05, random_state=seed, n_jobs=1)
        pred = model.fit_predict(x)
        result.loc[g.index,"anomaly_score"] = -model.decision_function(x)
        result.loc[g.index,"is_anomaly"] = pred==-1
    # Recent 12 months: profiles of margin, cost intensity and net revenue volatility.
    recent = result.groupby("company_id",group_keys=False).tail(12)
    profile = recent.groupby("company_id").agg(
        mean_margin=("net_margin","mean"),mean_cost=("cost_ratio","mean"),
        growth_volatility=("revenue_growth","std")).replace([np.inf,-np.inf],np.nan)
    profile = profile.fillna(profile.median()).fillna(0)
    x = StandardScaler().fit_transform(profile)
    scores = []
    for k in range(2, min(4,len(profile)-1)+1):
        model = KMeans(n_clusters=k,n_init=10,random_state=seed)
        labels = model.fit_predict(x)
        if 1 < len(np.unique(labels)) < len(profile):
            scores.append((float(silhouette_score(x,labels)), k, labels))
    if scores:
        score,k,labels = max(scores,key=lambda x:(x[0],-x[1]))
    else:
        score,k,labels = np.nan,1,np.zeros(len(profile),int)
    profile["raw_cluster"] = labels
    # Stable descriptive ordering by mean margin; not an ordinal credit rating.
    order = profile.groupby("raw_cluster").mean_margin.mean().sort_values().index.tolist()
    ranked = {lab:i+1 for i, lab in enumerate(order)}
    profile["cluster"] = profile.raw_cluster.map(ranked)
    profile["cluster_label"] = profile.cluster.map(
        lambda i: (f"Grupo {i} · margem relativa mais baixa" if k>1 and i==1 else
                   f"Grupo {i} · margem relativa mais alta" if k>1 and i==k else
                   f"Grupo {i} · perfil intermediário"))
    profile["risk_profile"] = np.where(profile.mean_margin<0,
        "Margem média negativa (últimos 12 meses)", "Margem média não negativa (últimos 12 meses)")
    for col in ("cluster","cluster_label","risk_profile"):
        result[col] = result.company_id.map(profile[col])
    result["cluster_silhouette"] = score
    return result


def _monte_carlo(forecasts: pd.DataFrame, calibration: pd.DataFrame,
                 data: pd.DataFrame, seed: int, draws: int = 2000) -> pd.DataFrame:
    """Paired-quarter bootstrap on simulated historical residuals, not a probability model."""
    rng = np.random.default_rng(seed)
    cal = calibration.copy()
    cal["scaled_error"] = cal.error/cal.scale
    donors = sorted(cal.company_id.unique())
    residuals = np.empty((len(donors), 12, 2))
    for j, company in enumerate(donors):
        g = cal[cal.company_id==company].pivot(index="period",columns="target",values="scaled_error")
        g = g.sort_index()
        if len(g)!=12 or g[["revenue","profit"]].isna().any().any():
            raise ValueError("Calibração mensal incompleta para bootstrap")
        residuals[j] = g[["revenue","profit"]].to_numpy()
    rows = []
    for company, f in forecasts.groupby("company_id",sort=True):
        f = f.sort_values("period")
        scale = _scale(data[data.company_id==company])
        baseline = f[["forecast_revenue","forecast_profit"]].to_numpy(float)
        errors = np.empty((draws, 12, 2))
        for q in range(4):
            # Keep the two target errors and three monthly errors paired, with
            # quarter/cycle alignment preserved. Draw donors independently by quarter.
            idx = rng.integers(0,len(donors),size=draws)
            errors[:,3*q:3*q+3,:] = residuals[idx,3*q:3*q+3,:]
        samples = baseline[None,:,:] + scale*errors
        samples[:,:,0] = np.maximum(samples[:,:,0],0)
        annual = samples.sum(axis=1)
        row = {"company_id":company,"period":"2027","n_draws":draws,
               "n_donor_companies":len(donors),"block_months":3,
               "fraction_draws_negative_profit":float(np.mean(annual[:,1]<0)),
               "natureza":"Bootstrap exploratório de erros sintéticos; não probabilidade real."}
        for k,target in enumerate(TARGETS):
            row["annual_point_"+target] = float(baseline[:,k].sum())
            for quantile, label in [(0.1,"p10"),(0.5,"p50"),(0.9,"p90")]:
                row[f"annual_{target}_{label}"] = float(np.quantile(annual[:,k],quantile))
        rows.append(row)
    return pd.DataFrame(rows)


def _explain(data: pd.DataFrame, selected: dict[str,str], seed: int) -> pd.DataFrame:
    """Model-specific global explanations of date-only predictions."""
    rows = []
    features = ("time_years","sin_annual","cos_annual","sin_semiannual","cos_semiannual")
    for company, train in data.groupby("company_id",sort=True):
        x = _date_features(train.period)
        for target, model in selected.items():
            y = train[TARGETS[target]].to_numpy()
            common = {"company_id":company,"target":target,"model":model,"cutoff":FINAL_ORIGIN}
            if model=="ridge":
                obj=Ridge(alpha=0.1).fit(x,y)
                for name,val in zip(features,obj.coef_):
                    rows.append({**common,"feature":name,"value":float(val),
                        "unit":"BRL/ano" if name=="time_years" else "BRL por unidade da função periódica",
                        "interpretation":"Coeficiente aditivo; manter demais funções constantes."})
                rows.append({**common,"feature":"intercept","value":float(obj.intercept_),
                             "unit":"BRL","interpretation":"Intercepto matemático, não receita inicial observada."})
            elif model=="random_forest":
                obj=RandomForestRegressor(n_estimators=45,max_depth=5,min_samples_leaf=3,
                                          random_state=seed,n_jobs=1).fit(x,y)
                for name,val in zip(features,obj.feature_importances_):
                    rows.append({**common,"feature":name,"value":float(val),
                        "unit":"proporção","interpretation":"Importância por redução de impureza; não causal."})
            else:
                rows.append({**common,"feature":"reference","value":np.nan,"unit":"",
                    "interpretation":"Último valor conhecido" if model=="ultimo_valor" else
                    "Último valor conhecido no mesmo mês do calendário."})
    return pd.DataFrame(rows)


def run_models(metrics: pd.DataFrame, seed: int, out: Path):
    """Generate 2027 forecasts, holdout metrics and descriptive diagnostics, writing CSV evidence."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    data = _check_input(metrics)
    dev = _evaluation(data, DEV_ORIGINS, "desenvolvimento", seed)
    selected = _choose(_summarize(dev))
    cal = _evaluation(data, (CAL_ORIGIN,), "calibracao", seed, selected)
    bands = _calibrated_bands(cal)
    hold = _evaluation(data, (HOLDOUT_ORIGIN,), "holdout", seed)
    validation = _summarize(pd.concat([dev,hold],ignore_index=True), selected)
    validation = _coverage(hold, validation, selected, bands)
    forecasts = _forecast(data, selected, bands, seed)
    diagnostics = _diagnostics(data, seed)
    monte_carlo = _monte_carlo(forecasts,cal,data,seed)
    monte_carlo.to_csv(out/"monte_carlo_2027.csv",index=False)
    _explain(data,selected,seed).to_csv(out/"model_explainability.csv",index=False)
    forecasts.to_csv(out/"forecasts.csv", index=False)
    validation.to_csv(out/"model_validation.csv", index=False)
    diagnostics.to_csv(out/"model_diagnostics.csv", index=False)
    pd.concat([dev,cal,hold],ignore_index=True).to_csv(out/"model_backtest_detail.csv",index=False)
    pd.DataFrame([{"target":k,"model":selected[k],"q10_scaled_residual":v[0],
                   "q90_scaled_residual":v[1],"calibration_cutoff":CAL_ORIGIN}
                  for k,v in bands.items()]).to_csv(out/"model_band_calibration.csv",index=False)
    return forecasts, validation, diagnostics
