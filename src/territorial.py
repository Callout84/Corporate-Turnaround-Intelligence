"""Exploratory synthetic allocation by Brazil's states, separate from facts.

Each fictitious company receives deterministic weights in integer basis points.
The SQLite view distributes existing monthly financial amounts, never creates
additional company revenue or profit, and never imputes missing amounts.
"""
from __future__ import annotations

from contextlib import closing
from hashlib import sha256
from pathlib import Path
import json
import sqlite3

import pandas as pd

# IBGE numeric UF identifiers + conventional macroregion classification.
# Geometry is a separate Natural Earth public-domain basemap (not IBGE geometry).
UF_DATA = (
    ('RO', 'Rondônia', '11', 'Norte'), ('AC', 'Acre', '12', 'Norte'),
    ('AM', 'Amazonas', '13', 'Norte'), ('RR', 'Roraima', '14', 'Norte'),
    ('PA', 'Pará', '15', 'Norte'), ('AP', 'Amapá', '16', 'Norte'),
    ('TO', 'Tocantins', '17', 'Norte'), ('MA', 'Maranhão', '21', 'Nordeste'),
    ('PI', 'Piauí', '22', 'Nordeste'), ('CE', 'Ceará', '23', 'Nordeste'),
    ('RN', 'Rio Grande do Norte', '24', 'Nordeste'), ('PB', 'Paraíba', '25', 'Nordeste'),
    ('PE', 'Pernambuco', '26', 'Nordeste'), ('AL', 'Alagoas', '27', 'Nordeste'),
    ('SE', 'Sergipe', '28', 'Nordeste'), ('BA', 'Bahia', '29', 'Nordeste'),
    ('MG', 'Minas Gerais', '31', 'Sudeste'), ('ES', 'Espírito Santo', '32', 'Sudeste'),
    ('RJ', 'Rio de Janeiro', '33', 'Sudeste'), ('SP', 'São Paulo', '35', 'Sudeste'),
    ('PR', 'Paraná', '41', 'Sul'), ('SC', 'Santa Catarina', '42', 'Sul'),
    ('RS', 'Rio Grande do Sul', '43', 'Sul'), ('MS', 'Mato Grosso do Sul', '50', 'Centro-Oeste'),
    ('MT', 'Mato Grosso', '51', 'Centro-Oeste'), ('GO', 'Goiás', '52', 'Centro-Oeste'),
    ('DF', 'Distrito Federal', '53', 'Centro-Oeste'),
)
REGIONS = ('Norte', 'Nordeste', 'Centro-Oeste', 'Sudeste', 'Sul')
ALLOCATION_VERSION = 'cti-territorial-v1'
WEIGHT_DENOMINATOR = 10_000


def _score(*args: str) -> int:
    """Cross-platform deterministic ordering; no Python process hash or RNG state."""
    return int.from_bytes(sha256('|'.join((ALLOCATION_VERSION, *args)).encode()).digest()[:8], 'big')


def synthetic_weights(company_id: str) -> list[tuple[str, int]]:
    """A fixed hypothetical operating footprint spanning all five macroregions."""
    selected = [min((uf for uf, _, _, reg in UF_DATA if reg == region),
                    key=lambda uf: (_score(company_id, 'uf', uf), uf)) for region in REGIONS]
    extra = 1 + _score(company_id, 'extra') % 3
    remaining = sorted((uf for uf, *_ in UF_DATA if uf not in selected),
                       key=lambda uf: (_score(company_id, 'extra-uf', uf), uf))
    selected += remaining[:extra]  # 6–8 UFs per fictional business
    raw = {uf: 100 + _score(company_id, 'weight', uf) % 900 for uf in selected}
    total = sum(raw.values())
    points = {uf: n * WEIGHT_DENOMINATOR // total for uf, n in raw.items()}
    residual = WEIGHT_DENOMINATOR - sum(points.values())
    # Largest-remainder method, integer arithmetic; ties broken by UF code.
    ranked = sorted(selected, key=lambda uf: (-(raw[uf] * WEIGHT_DENOMINATOR % total), uf))
    for uf in ranked[:residual]:
        points[uf] += 1
    assert all(n > 0 for n in points.values()) and sum(points.values()) == WEIGHT_DENOMINATOR
    return sorted(points.items())


def install_territorial(conn: sqlite3.Connection) -> None:
    """Add geography tables and analytical views inside caller's transaction.

    Use individual execute statements rather than executescript, which would
    implicitly commit a caller-owned transaction.
    """
    conn.execute("""CREATE TABLE geography (
        uf TEXT PRIMARY KEY NOT NULL, uf_name TEXT NOT NULL,
        code TEXT NOT NULL UNIQUE CHECK(length(code)=2),
        region TEXT NOT NULL CHECK(region IN ('Norte','Nordeste','Centro-Oeste','Sudeste','Sul'))
    ) STRICT""")
    conn.execute("""CREATE TABLE company_geography (
        company_id TEXT NOT NULL REFERENCES companies(company_id),
        uf TEXT NOT NULL REFERENCES geography(uf),
        weight_bps INTEGER NOT NULL CHECK(weight_bps BETWEEN 1 AND 10000),
        PRIMARY KEY(company_id,uf)
    ) STRICT""")
    conn.execute('CREATE INDEX idx_company_geography_uf ON company_geography(uf,company_id)')
    conn.executemany('INSERT INTO geography(uf,uf_name,code,region) VALUES(?,?,?,?)', UF_DATA)
    companies = [row[0] for row in conn.execute('SELECT company_id FROM companies ORDER BY company_id')]
    conn.executemany('INSERT INTO company_geography VALUES(?,?,?)',
                     ((company_id, uf, weight) for company_id in companies
                      for uf, weight in synthetic_weights(company_id)))
    conn.execute("""CREATE VIEW v_company_geography AS
      SELECT a.company_id,c.company_name,c.sector,g.uf,g.uf_name,g.code,g.region,
             a.weight_bps, a.weight_bps / 10000.0 AS weight
      FROM company_geography a JOIN geography g USING(uf) JOIN companies c USING(company_id)""")
    conn.execute("""CREATE VIEW v_territorial_monthly AS
      SELECT f.company_id,f.sector,f.period,g.uf,g.region,g.weight,
             f.net_revenue*g.weight AS net_revenue,
             f.net_profit*g.weight AS net_profit
      FROM v_financial f JOIN v_company_geography g USING(company_id)""")
    if conn.execute("""SELECT company_id FROM company_geography
        GROUP BY company_id HAVING sum(weight_bps)<>10000 OR count(*) NOT BETWEEN 6 AND 8""").fetchall():
        raise ValueError('Territorial weights failed 100% reconciliation')
    if conn.execute("""SELECT count(*) FROM companies WHERE company_id NOT IN
                       (SELECT company_id FROM company_geography)""").fetchone()[0]:
        raise ValueError('Company missing territorial allocation')
    # Validate null preservation, complete monthly key coverage, and financial amounts.
    mismatch = conn.execute("""WITH allocated AS (
           SELECT company_id,period,sum(net_revenue) AS rev,sum(net_profit) AS profit
           FROM v_territorial_monthly GROUP BY company_id,period
       )
       SELECT COUNT(*) FROM v_financial f LEFT JOIN allocated a USING(company_id,period)
       WHERE a.company_id IS NULL
         OR (a.rev IS NULL) <> (f.net_revenue IS NULL)
         OR (a.profit IS NULL) <> (f.net_profit IS NULL)
         OR abs(a.rev-f.net_revenue)>0.0001 OR abs(a.profit-f.net_profit)>0.0001""").fetchone()[0]
    if mismatch:
        raise ValueError(f'Territorial allocation failed reconciliation for {mismatch} monthly rows')


def enrich_db(path: str | Path) -> None:
    """Install on a validated existing DB snapshot, atomically and idempotently."""
    from src.database import open_db
    with closing(open_db(path, readonly=False)) as conn:
        conn.execute('BEGIN IMMEDIATE')
        try:
            if conn.execute("SELECT 1 FROM sqlite_master WHERE type='view' AND name='v_territorial_monthly'").fetchone():
                conn.rollback()
                return
            install_territorial(conn)
            if conn.execute('PRAGMA foreign_key_check').fetchall():
                raise ValueError('Territorial FK violations')
            if conn.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
                raise ValueError('Territorial integrity validation failed')
            conn.commit()
        except BaseException:
            conn.rollback()
            raise


def load_territorial(path, company_id=None, sector=None, start=None, end=None) -> pd.DataFrame:
    """Return query-derived monthly allocations with optional parameterized filters."""
    from src.database import query_df
    conditions = [('company_id=?', company_id), ('sector=?', sector), ('period>=?', start), ('period<=?', end)]
    bound = [(sql, value) for sql, value in conditions if value is not None]
    sql = 'SELECT company_id,sector,period,uf,region,net_revenue,net_profit,weight FROM v_territorial_monthly'
    if bound:
        sql += ' WHERE ' + ' AND '.join(clause for clause, _ in bound)
    return query_df(path, sql + ' ORDER BY company_id,period,uf', tuple(value for _, value in bound))


def load_geography(path) -> pd.DataFrame:
    from src.database import query_df
    return query_df(path, 'SELECT company_id,uf,region,weight FROM v_company_geography ORDER BY company_id,uf')


def load_geojson(root: str | Path) -> dict:
    """Read vendor-pinned public-domain state boundaries; no network calls."""
    geometry = json.loads((Path(root) / 'assets' / 'brazil_uf.geojson').read_text(encoding='utf-8'))
    expected = {uf: (code, region) for uf, _, code, region in UF_DATA}
    features = geometry.get('features', [])
    actual = {f['properties']['uf']: (f['properties']['code'], f['properties']['region']) for f in features}
    if geometry.get('type') != 'FeatureCollection' or len(features) != 27 or actual != expected:
        raise ValueError('Brazil UF geometry does not match geographic dimension')
    return geometry
