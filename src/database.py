"""SQLite persistence for Corporate Turnaround Intelligence.

Historical facts are split by analytical domain; calculated DRE values remain
views. A full rebuild validates keys and FK integrity, then atomically replaces
an existing database, so a failed build cannot corrupt a validated checkpoint.
"""
from __future__ import annotations

from contextlib import closing
from datetime import date, datetime
from pathlib import Path
import math
import numbers
import os
import re
import sqlite3
import tempfile
from typing import Callable

import pandas as pd
from pandas.api.types import is_numeric_dtype, is_bool_dtype

KEY = ("company_id", "period")
COMPANY_COLUMNS = ("company_id", "company_name", "sector", "size")
AUDIT_COLUMNS = ("stage", "issue", "count", "action", "detail")
# Each table shares the foreign key (company_id, period); facts are stored once.
FACT_TABLES = {
    "revenues": ("gross_revenue", "returns", "sales_tax", "units_sold", "price"),
    "costs": ("variable_cost", "logistic_cost", "inventory_loss"),
    "expenses": ("fixed_cost", "payroll", "admin_cost", "depreciation", "interest", "income_tax"),
    "inventories": ("inventory", "inventory_begin"),
    "customers": ("customers", "suppliers", "default_rate", "retention_rate", "productivity"),
    "balance_cash": ("receivables", "cash", "other_current_assets", "noncurrent_assets", "current_liabilities", "long_term_debt", "equity", "operational_cash_flow", "investment"),
}
MONTHLY_COLUMNS = (*KEY, *(c for columns in FACT_TABLES.values() for c in columns))
DERIVED = (
    "net_revenue", "cogs", "gross_profit", "opex", "ebitda", "ebit", "net_profit",
    "gross_margin", "operating_margin", "net_margin", "current_assets", "total_assets",
    "total_liabilities", "working_capital", "current_ratio", "debt_ratio",
    "balance_difference",
)


def ident(value: str) -> str:
    """Safely quote SQLite identifiers created from local analytical columns."""
    if not isinstance(value, str) or not value or "\x00" in value:
        raise ValueError(f"Invalid SQLite column name: {value!r}")
    return '"' + value.replace('"', '""') + '"'


def _require(frame: pd.DataFrame, columns: tuple[str, ...], name: str) -> None:
    if not isinstance(frame, pd.DataFrame):
        raise TypeError(f"{name} must be a pandas DataFrame")
    if len(set(str(c).casefold() for c in frame.columns)) != len(frame.columns):
        raise ValueError(f"{name}: repeated or case-insensitively colliding column names")
    missing = set(columns) - set(frame.columns)
    if missing:
        raise ValueError(f"{name}: missing columns: {sorted(missing)}")


def _unique(frame: pd.DataFrame, keys: tuple[str, ...], name: str) -> None:
    if frame[list(keys)].isna().any().any() or frame.duplicated(list(keys)).any():
        raise ValueError(f"{name}: missing or duplicate keys {keys}")


def _keys(frame: pd.DataFrame, keys: tuple[str, ...]) -> set[tuple]:
    return set(frame.loc[:, list(keys)].itertuples(index=False, name=None))


def _as_sql(value):
    """Convert pandas/NumPy scalars; missing values remain NULL, never zero."""
    if value is None or pd.isna(value):
        return None
    if isinstance(value, (bool, numbers.Integral)):
        return int(value)
    if isinstance(value, numbers.Real):
        value = float(value)
        if not math.isfinite(value):
            raise ValueError("Non-finite values cannot enter SQLite")
        return value
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, str):
        return value
    # Decimal values should be explicit numeric, not silently serialized text.
    if isinstance(value, numbers.Number):
        result = float(value)
        if not math.isfinite(result):
            raise ValueError("Non-finite values cannot enter SQLite")
        return result
    raise TypeError(f"Unsupported scalar type: {type(value).__name__}")


def _insert(conn: sqlite3.Connection, table: str, frame: pd.DataFrame, columns: tuple[str, ...]) -> None:
    if frame.empty:
        return
    sql = f"INSERT INTO {ident(table)} ({', '.join(map(ident, columns))}) VALUES ({', '.join('?' for _ in columns)})"
    conn.executemany(sql, (tuple(_as_sql(v) for v in row) for row in frame.loc[:, list(columns)].itertuples(index=False, name=None)))


def _sql_type(series: pd.Series) -> str:
    if is_bool_dtype(series.dtype):
        return "INTEGER"
    if is_numeric_dtype(series.dtype):
        return "REAL"
    # Some nullable columns have object dtype but hold entirely numeric data.
    values = series.dropna()
    if not values.empty and all(isinstance(x, numbers.Real) for x in values):
        return "REAL"
    return "TEXT"


def _validate(companies, monthly, metrics, scenarios, audit) -> None:
    for frame, cols, name in (
        (companies, COMPANY_COLUMNS, "companies"), (monthly, MONTHLY_COLUMNS, "monthly"),
        (metrics, KEY, "metrics"), (scenarios, ("company_id", "scenario"), "scenarios"),
        (audit, AUDIT_COLUMNS, "audit"),
    ):
        _require(frame, cols, name)
    for frame, keys, name in ((companies, ("company_id",), "companies"), (monthly, KEY, "monthly"),
                             (metrics, KEY, "metrics"), (scenarios, ("company_id", "scenario"), "scenarios")):
        _unique(frame, keys, name)
    if companies.empty or monthly.empty:
        raise ValueError("Companies and monthly facts cannot be empty")
    if companies[list(COMPANY_COLUMNS)].isna().any().any():
        raise ValueError("Required company attributes cannot be NULL")
    company_ids = set(companies["company_id"])
    for frame, name in ((monthly, "monthly"), (metrics, "metrics"), (scenarios, "scenarios")):
        if not set(frame["company_id"]).issubset(company_ids):
            raise ValueError(f"{name}: unknown company_id")
    if _keys(metrics, KEY) != _keys(monthly, KEY):
        raise ValueError("metrics and monthly must cover exactly the same company-period keys")
    valid_period = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
    if not all(isinstance(p, str) and valid_period.fullmatch(p) for p in monthly["period"]):
        raise ValueError("Expected periods YYYY-MM, e.g. 2026-11")
    for column in MONTHLY_COLUMNS[2:]:
        # The ETL may explicitly retain NULLs when a value is genuinely unknown.
        vals = monthly[column].dropna()
        if not all(isinstance(v, numbers.Real) and math.isfinite(float(v)) for v in vals):
            raise ValueError(f"monthly: invalid non-numeric or non-finite value in {column}")


def _create_schema(conn: sqlite3.Connection, metrics: pd.DataFrame, scenarios: pd.DataFrame) -> tuple[tuple[str, ...], tuple[str, ...]]:
    conn.execute("CREATE TABLE sectors (sector TEXT PRIMARY KEY NOT NULL) STRICT")
    conn.execute("""CREATE TABLE companies (
        company_id TEXT PRIMARY KEY NOT NULL, company_name TEXT NOT NULL,
        sector TEXT NOT NULL REFERENCES sectors(sector), size TEXT NOT NULL
    ) STRICT""")
    conn.execute("""CREATE TABLE periods (
        period TEXT PRIMARY KEY NOT NULL CHECK(length(period)=7),
        year INTEGER NOT NULL, month INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12)
    ) STRICT""")
    conn.execute("CREATE INDEX idx_companies_sector ON companies(sector, size)")
    for table, columns in FACT_TABLES.items():
        definitions = ', '.join(f'{ident(c)} REAL' for c in columns)
        conn.execute(f"""CREATE TABLE {ident(table)} (
          company_id TEXT NOT NULL REFERENCES companies(company_id),
          period TEXT NOT NULL REFERENCES periods(period), {definitions},
          PRIMARY KEY (company_id, period)
        ) STRICT""")
        conn.execute(f"CREATE INDEX {ident('idx_'+table+'_period')} ON {ident(table)}(period, company_id)")
    # Non-redundant additional analytics are preserved dynamically for evolving models.
    excluded = {x.casefold() for x in MONTHLY_COLUMNS}
    metric_cols = tuple(c for c in metrics.columns if str(c).casefold() not in excluded)
    metric_defs = ''.join(f", {ident(c)} {_sql_type(metrics[c])}" for c in metric_cols)
    # Composite FK additionally prevents indicators from referring to a nonexistent fact.
    conn.execute(f"""CREATE TABLE indicators (
         company_id TEXT NOT NULL, period TEXT NOT NULL {metric_defs},
         PRIMARY KEY (company_id, period),
         FOREIGN KEY(company_id, period) REFERENCES revenues(company_id, period)
       ) STRICT""")
    conn.execute("CREATE INDEX idx_indicators_period ON indicators(period, company_id)")
    scenario_cols = tuple(c for c in scenarios.columns if c not in ("company_id", "scenario"))
    scenario_defs = ''.join(f", {ident(c)} {_sql_type(scenarios[c])}" for c in scenario_cols)
    conn.execute(f"""CREATE TABLE scenarios (
        company_id TEXT NOT NULL REFERENCES companies(company_id), scenario TEXT NOT NULL {scenario_defs},
        PRIMARY KEY(company_id, scenario)
    ) STRICT""")
    conn.execute("""CREATE TABLE audit_log (
       audit_id INTEGER PRIMARY KEY, stage TEXT NOT NULL, issue TEXT NOT NULL,
       count INTEGER NOT NULL CHECK(count>=0), action TEXT NOT NULL, detail TEXT
    ) STRICT""")
    # Rounding is intentionally deferred to the presentation layer.
    conn.execute("""CREATE VIEW v_company_sector AS
      SELECT c.company_id, c.company_name, s.sector, c.size FROM companies c
      JOIN sectors s USING(sector)""")
    def fcols(table, alias):
        return ', '.join(f'{alias}.{ident(c)}' for c in FACT_TABLES[table])
    facts = ', '.join(fcols(t, a) for t, a in zip(FACT_TABLES, ['r','co','e','i','cu','b']))
    conn.execute(f"""CREATE VIEW v_financial AS
      WITH facts AS (
        SELECT r.company_id, r.period, c.company_name, c.sector, c.size, p.year, p.month, {facts}
        FROM revenues r
        JOIN companies c USING(company_id)
        JOIN periods p USING(period)
        JOIN costs co USING(company_id,period)
        JOIN expenses e USING(company_id,period)
        JOIN inventories i USING(company_id,period)
        JOIN customers cu USING(company_id,period)
        JOIN balance_cash b USING(company_id,period)
      ), parts AS (
        SELECT facts.*,
          gross_revenue - returns - sales_tax AS net_revenue,
          variable_cost + logistic_cost + inventory_loss AS cogs,
          fixed_cost + payroll + admin_cost AS opex,
          inventory + receivables + cash + other_current_assets AS current_assets,
          current_liabilities + long_term_debt AS total_liabilities
        FROM facts
      ), gross AS (
        SELECT parts.*, net_revenue - cogs AS gross_profit,
          net_revenue - cogs - opex AS ebitda,
          current_assets + noncurrent_assets AS total_assets,
          current_assets - current_liabilities AS working_capital
        FROM parts
      ), operating AS (
        SELECT gross.*, ebitda-depreciation AS ebit FROM gross
      ), profit AS (
        SELECT operating.*, ebit-interest-income_tax AS net_profit FROM operating
      )
      SELECT profit.*,
        gross_profit / NULLIF(net_revenue,0) AS gross_margin,
        ebit / NULLIF(net_revenue,0) AS operating_margin,
        net_profit / NULLIF(net_revenue,0) AS net_margin,
        current_assets / NULLIF(current_liabilities,0) AS current_ratio,
        total_liabilities / NULLIF(total_assets,0) AS debt_ratio,
        total_assets - total_liabilities - equity AS balance_difference
      FROM profit""")
    # Use dynamically calculated historical facts by default; alias colliding model
    # or derived columns instead of hiding either version.
    view_cols = {name.casefold() for name in (*MONTHLY_COLUMNS, *DERIVED, "company_name", "sector", "size", "year", "month")}
    extras = []
    for col in metric_cols:
        alias = col if col.casefold() not in view_cols else f"metric_{col}"
        while alias.casefold() in view_cols:
            alias = f"metric_{alias}"
        view_cols.add(alias.casefold())
        extras.append(f", i.{ident(col)} AS {ident(alias)}")
    conn.execute(f"CREATE VIEW v_analytics AS SELECT f.*{''.join(extras)} FROM v_financial f JOIN indicators i USING(company_id,period)")
    return metric_cols, scenario_cols


def open_db(path: str | Path, readonly: bool = True) -> sqlite3.Connection:
    """Connection with foreign keys enabled; default to existing read-only database."""
    path = Path(path).resolve()
    if readonly:
        conn = sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)
        conn.execute("PRAGMA query_only=ON")
    else:
        conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys=ON")
    if conn.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
        conn.close()
        raise RuntimeError("Unable to enable SQLite foreign keys")
    return conn


def build_db(path: str | Path, companies: pd.DataFrame, monthly: pd.DataFrame,
             metrics: pd.DataFrame, scenarios: pd.DataFrame, audit: pd.DataFrame,
             finalize: Callable[[sqlite3.Connection], None] | None = None) -> None:
    """Create a validated SQLite snapshot. Never replaces previous DB on failure."""
    _validate(companies, monthly, metrics, scenarios, audit)
    path = Path(path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, fname = tempfile.mkstemp(dir=path.parent, prefix=path.stem + '.', suffix='.sqlite.tmp')
    os.close(fd)
    tmp = Path(fname)
    try:
        with closing(open_db(tmp, readonly=False)) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                metric_cols, scenario_cols = _create_schema(conn, metrics, scenarios)
                sectors = companies[["sector"]].drop_duplicates().sort_values("sector")
                period_values = sorted(monthly["period"].unique())
                periods = pd.DataFrame({"period": period_values, "year": [int(p[:4]) for p in period_values],
                                        "month": [int(p[-2:]) for p in period_values]})
                _insert(conn, "sectors", sectors, ("sector",))
                _insert(conn, "companies", companies, COMPANY_COLUMNS)
                _insert(conn, "periods", periods, ("period", "year", "month"))
                for table, cols in FACT_TABLES.items():
                    _insert(conn, table, monthly, (*KEY, *cols))
                _insert(conn, "indicators", metrics, (*KEY, *metric_cols))
                _insert(conn, "scenarios", scenarios, ("company_id", "scenario", *scenario_cols))
                _insert(conn, "audit_log", audit, AUDIT_COLUMNS)
                if finalize is not None:
                    finalize(conn)
                if conn.execute("PRAGMA foreign_key_check").fetchall():
                    raise ValueError("Foreign-key violations in database")
                if conn.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise ValueError("SQLite integrity check failed")
                for tbl, expected in {**{t:len(monthly) for t in (*FACT_TABLES, "v_financial", "v_analytics")},
                                      "indicators":len(metrics), "scenarios":len(scenarios),
                                      "companies":len(companies), "sectors":len(sectors),
                                      "periods":len(periods), "audit_log": len(audit)}.items():
                    actual = conn.execute(f"SELECT COUNT(*) FROM {ident(tbl)}").fetchone()[0]
                    if actual != expected:
                        raise ValueError(f"{tbl}: expected {expected} rows, received {actual}")
                conn.commit()
            except BaseException:
                conn.rollback()
                raise
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def query_df(path: str | Path, sql: str, params: tuple | dict = ()) -> pd.DataFrame:
    """Run a parameterized SELECT against a read-only connection."""
    with closing(open_db(path)) as conn:
        return pd.read_sql_query(sql, conn, params=params)


def load_financial(path: str | Path, company_id: str | None = None, sector: str | None = None,
                   start: str | None = None, end: str | None = None) -> pd.DataFrame:
    """Convenience query for backend filters. Inputs are bound, not concatenated."""
    filters = [("company_id = ?", company_id), ("sector = ?", sector), ("period >= ?", start), ("period <= ?", end)]
    conditions = [clause for clause, value in filters if value is not None]
    values = tuple(value for clause, value in filters if value is not None)
    sql = "SELECT * FROM v_analytics" + (" WHERE " + " AND ".join(conditions) if conditions else "")
    return query_df(path, sql+" ORDER BY company_id, period", values)


def install_analytical_snapshot(conn: sqlite3.Connection, historical_columns: list[str],
                                model_frames: dict[str, pd.DataFrame]) -> None:
    """Expose an exact ordered dashboard contract and persist model outputs in SQLite.

    Historical core DRE values come from v_financial via v_analytics; additional
    Python metrics are computed using SQLite facts before writing indicators.
    Forecast/model outputs are separate tables, never historical observations.
    """
    existing = {row[1] for row in conn.execute("PRAGMA table_info(v_analytics)")}
    if not set(historical_columns).issubset(existing):
        raise ValueError("Dashboard source missing required historical columns")
    columns = ", ".join(map(ident, historical_columns))
    conn.execute(f"CREATE VIEW v_dashboard_monthly AS SELECT {columns} FROM v_analytics")
    for name, frame in model_frames.items():
        if frame.empty or not frame.columns.is_unique:
            raise ValueError(f"Empty/invalid analytical model table {name}")
        defs = ", ".join(f"{ident(c)} {_sql_type(frame[c])}" for c in frame)
        conn.execute(f"CREATE TABLE {ident(name)} ({defs}) STRICT")
        _insert(conn, name, frame, tuple(frame.columns))
        if conn.execute(f"SELECT COUNT(*) FROM {ident(name)}").fetchone()[0] != len(frame):
            raise ValueError(f"Invalid row count for model table {name}")


def load_dashboard_monthly(path: str | Path, company_id: str | None = None,
                           sector: str | None = None, start: str | None = None,
                           end: str | None = None) -> pd.DataFrame:
    """Canonical historical export shared by static dashboard and local API."""
    filters = [("company_id = ?", company_id), ("sector = ?", sector),
               ("period >= ?", start), ("period <= ?", end)]
    conditions = [clause for clause, value in filters if value is not None]
    values = tuple(value for clause, value in filters if value is not None)
    sql = "SELECT * FROM v_dashboard_monthly"
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    return query_df(path, sql + " ORDER BY company_id, period", values)
