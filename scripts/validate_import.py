"""Validate a CTI historical analytical CSV against a read-only SQLite snapshot.

No data are imported into SQLite. This validates portability of a known synthetic
export (full history or filters), not authenticity, quality or consent of real data.
"""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import closing
import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
import sqlite3
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / 'data' / 'cti.sqlite'
REQUIRED = ('company_id', 'period', 'net_revenue', 'net_profit')
ABS_TOL = 1e-8
REL_TOL = 1e-12
MAX_BYTES = 50 * 1024 * 1024
MAX_ISSUE_EXAMPLES = 30
NUMERIC = re.compile(r'^[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?$')
PERIOD = re.compile(r'^20[0-9]{2}-(?:0[1-9]|1[0-2])$')


def _parse_number(raw: str, delimiter: str) -> float:
    """Support decimal point and, in semicolon CSV, decimal comma. No thousands separators."""
    value = raw.strip()
    if delimiter == ';' and ',' in value and '.' not in value:
        value = value.replace(',', '.')
    if not NUMERIC.fullmatch(value):
        raise ValueError('Formato numérico inválido')
    number = float(value)
    if not math.isfinite(number):
        raise ValueError('Valor não finito')
    return number


def _reference(db_path: Path) -> tuple[dict[tuple[str, str], dict[str, Any]], dict[str, str]]:
    """Read only the synthetic fact/indicator view. Never create or write SQLite files."""
    uri = db_path.resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as conn:
        conn.execute('PRAGMA query_only=ON')
        conn.row_factory = sqlite3.Row
        cursor = conn.execute('SELECT * FROM v_analytics')
        columns = [column[0] for column in cursor.description]
        rows: dict[tuple[str, str], dict[str, Any]] = {}
        column_types: dict[str, str] = dict.fromkeys(columns, 'null')
        for row in cursor:
            record = dict(row)
            key = (record['company_id'], record['period'])
            if key in rows:
                raise ValueError('Banco de referência contém chaves duplicadas')
            rows[key] = record
            for col, val in record.items():
                if val is not None:
                    kind = 'number' if isinstance(val, (int, float)) else 'text'
                    if column_types[col] not in ('null', kind):
                        raise ValueError(f'Tipo heterogêneo no banco de referência: {col}')
                    column_types[col] = kind
    if not rows:
        raise ValueError('Banco de referência sem histórico')
    return rows, column_types


def _header(stream) -> tuple[str, list[str]]:
    first_line = stream.readline()
    if not first_line:
        raise ValueError('CSV vazio')
    stream.seek(0)
    candidates = []
    for delimiter in (',', ';'):
        try:
            fields = next(csv.reader([first_line], delimiter=delimiter, strict=True))
        except csv.Error:
            continue
        headings = [field.strip() for field in fields]
        score = sum(col in headings for col in REQUIRED)
        candidates.append((score, len(headings), delimiter, headings))
    if not candidates:
        raise ValueError('Cabeçalho CSV malformado')
    score, _, delimiter, headings = max(candidates)
    return delimiter, headings


def validate_import(csv_path: str | Path, db_path: str | Path = DEFAULT_DB) -> dict:
    """Return machine-readable validation report; report errors, never mutate source or DB.

    Accepted CSVs are a projection/subset of `v_analytics`, include at least REQUIRED,
    and reconcile all provided columns. Missing optional values must match SQLite NULL.
    """
    csv_path, db_path = Path(csv_path), Path(db_path)
    if csv_path.stat().st_size > MAX_BYTES:
        raise ValueError(f'Arquivo maior que o limite de {MAX_BYTES // (1024**2)} MiB')
    reference, types = _reference(db_path)
    errors = Counter()
    examples = []
    seen: set[tuple[str, str]] = set()
    matched_keys: set[tuple[str, str]] = set()
    rows_read = rows_validated = compared_fields = 0
    delimiter = ','
    columns: list[str] = []

    def issue(code: str, line: int | None, column: str | None, message: str) -> None:
        errors[code] += 1
        if len(examples) < MAX_ISSUE_EXAMPLES:
            examples.append({'code': code, 'line': line, 'column': column, 'message': message})

    with csv_path.open('r', encoding='utf-8-sig', newline='') as stream:
        try:
            delimiter, columns = _header(stream)
        except (csv.Error, ValueError) as err:
            issue('invalid_header', 1, None, str(err))
        if not errors:
            for col, n in Counter(columns).items():
                if not col or n != 1:
                    issue('duplicate_or_empty_column', 1, col, 'Cabeçalho vazio ou repetido')
                elif col not in types:
                    issue('unknown_column', 1, col, 'Coluna ausente da view analítica de referência')
            for col in REQUIRED:
                if col not in columns:
                    issue('missing_column', 1, col, 'Coluna obrigatória ausente')
        if not errors:
            reader = csv.reader(stream, delimiter=delimiter, strict=True)
            next(reader)  # verified header
            try:
                for fields in reader:
                    line = reader.line_num
                    rows_read += 1
                    if len(fields) != len(columns):
                        issue('row_width', line, None, 'Número de células diferente do cabeçalho')
                        continue
                    record = dict(zip(columns, fields))
                    cp = (record['company_id'].strip(), record['period'].strip())
                    if not cp[0] or not PERIOD.fullmatch(cp[1]):
                        issue('invalid_key', line, 'company_id/period', 'Use identificador e mês YYYY-MM válidos')
                        continue
                    if cp in seen:
                        issue('duplicate_key', line, 'company_id/period', 'Chave empresa/mês duplicada')
                        continue
                    seen.add(cp)
                    if cp not in reference:
                        issue('unknown_key', line, 'company_id/period', 'Chave não pertence ao histórico sintético do banco')
                        continue
                    matched_keys.add(cp)
                    expected = reference[cp]
                    valid = True
                    for col, raw in record.items():
                        value = raw.strip() if col in ('company_id','period') or types[col] != 'text' else raw
                        ref = expected[col]
                        # A blank field is a missing value, never coerced to zero.
                        if value == '':
                            if col in REQUIRED or ref is not None:
                                issue('unexpected_null', line, col, 'Campo obrigatório ou preenchido no banco está vazio')
                                valid = False
                            else:
                                compared_fields += 1
                            continue
                        if ref is None:
                            issue('unexpected_value', line, col, 'Campo deve permanecer vazio conforme SQLite')
                            valid = False
                            continue
                        if types[col] == 'number':
                            try:
                                parsed = _parse_number(value, delimiter)
                            except ValueError:
                                issue('invalid_number', line, col, 'Número inválido, não finito ou separador de milhares')
                                valid = False
                                continue
                            if not math.isclose(parsed, ref, rel_tol=REL_TOL, abs_tol=ABS_TOL):
                                issue('value_mismatch', line, col, 'Número divergente do banco de referência')
                                valid = False
                                continue
                        elif value != ref:
                            issue('value_mismatch', line, col, 'Texto divergente do banco de referência')
                            valid = False
                            continue
                        compared_fields += 1
                    if valid:
                        rows_validated += 1
            except csv.Error:
                issue('malformed_csv', reader.line_num, None, 'CSV truncado ou aspas inválidas')
            if rows_read == 0 and not errors:
                issue('empty_data', 1, None, 'CSV sem linhas históricas')

    report = {
        'status': 'invalid' if errors else 'ok',
        'natureza': 'Dados sintéticos — Simulação educacional',
        'validated_at_utc': datetime.now(timezone.utc).isoformat(),
        'connection_mode': 'sqlite_read_only',
        'database_modified': False,
        'file': csv_path.name,
        'separator': delimiter,
        'required_columns': list(REQUIRED),
        'columns_checked': len(columns),
        'rows_read': rows_read,
        'rows_validated': rows_validated,
        'matched_unique_keys': len(matched_keys),
        'reference_rows': len(reference),
        'coverage_pct': round(100 * len(matched_keys) / len(reference), 6),
        'compared_matching_fields': compared_fields,
        'numeric_tolerance': {'absolute': ABS_TOL, 'relative': REL_TOL},
        'error_count': sum(errors.values()),
        'errors_by_code': dict(errors),
        'issue_examples': examples,
        'note': 'Compara o CSV ao snapshot local; não importa nem altera dados. Recortes são aceitos. Não valida dados de empresas reais.',
    }
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path, help='CSV analítico histórico/recorte gerado pelo CTI')
    parser.add_argument('--db', type=Path, default=DEFAULT_DB, help='Banco de referência (somente leitura)')
    parser.add_argument('--report', type=Path, help='Gravar relatório JSON opcional em arquivo SEPARADO')
    args = parser.parse_args(argv)
    try:
        if args.report:
            if args.report.resolve() in (args.csv.resolve(), args.db.resolve()):
                raise ValueError('Relatório não pode sobrescrever o CSV ou SQLite de origem')
            for source in (args.csv, args.db):
                if args.report.exists() and source.exists() and args.report.samefile(source):
                    raise ValueError('Relatório não pode sobrescrever a origem por link')
        report = validate_import(args.csv, args.db)
        output = json.dumps(report, ensure_ascii=False, indent=2)
        if args.report:
            args.report.write_text(output + '\n', encoding='utf-8')
        print(output)
        return 0 if report['status'] == 'ok' else 1
    except (OSError, sqlite3.Error, UnicodeError, ValueError) as exc:
        print(json.dumps({'status':'error','error':str(exc), 'natureza':'Dados sintéticos — Simulação educacional'}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
