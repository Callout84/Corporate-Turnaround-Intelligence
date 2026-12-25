# Consultas SQLite

O gerador cria `data/cti.sqlite` (ou o caminho fornecido pelo pipeline). Banco com SQLite 3.37+ (`STRICT`), transação explícita, validação de integridade e chaves externas. Todos os valores são **sintéticos e educacionais**, mensais, em reais nominais. Taxas/margens em proporções decimais (0,10 representa 10%).

| Arquivo | Objetivo | Parâmetros SQLite |
|---|---|---|
| `01_monthly_financial.sql` | DRE mensal | `:company_id` (`NULL`=todos), `:start`, `:end` |
| `02_sector_benchmark.sql` | Setor e porte: margem ponderada e ranking | `:sector` (`NULL`=todos), `:start`, `:end` |
| `03_time_comparison.sql` | MoM, YoY e acumulado no filtro | `:company_id`, `:start`, `:end` |
| `04_loss_diagnostics.sql` | Empresas com mês de prejuízo, comparação descritiva | `:start`, `:end` |
| `05_recovery_scenarios.sql` | Cenários experimentais | `:company_id` (`NULL`=todos) |
| `06_balancing_audit.sql` | Violações de reconciliação patrimonial | nenhum |

Exemplo sem interpolação de strings externas:

```python
from pathlib import Path
from src.database import query_df

sql = Path("sql/02_sector_benchmark.sql").read_text(encoding="utf-8")
print(query_df("data/cti.sqlite", sql, {
    "sector": None, "start": "2025-01", "end": "2025-12"
}))
```

## Modelo relacional

`sectors` (PK `sector`) → `companies` (PK `company_id`, FK `sector`); `periods` (PK `period`). As tabelas `revenues`, `costs`, `expenses`, `inventories`, `customers` e `balance_cash` têm PK composta por `company_id,period`, ambas referenciadas às dimensões. Os fatos se referem a uma empresa-período. `indicators` referencia essa chave composta em `revenues` e contém métricas analíticas calculadas pelo pipeline; `scenarios` tem PK composta `company_id,scenario` e referência à empresa. `audit_log` tem chave substituta `audit_id` e histórico de transformações. Cada domínio possui índice de período para consultas filtradas.

`v_financial` recalcula indicadores contábeis a partir dos fatos usando CTEs; `v_analytics` junta os indicadores do pipeline, preservando colunas colidentes com prefixo `metric_`. `v_company_sector` entrega a dimensão de seleção. Divisões com denominador zero retornam `NULL`; ausências não viram zero. Não se devem somar margens nem confundir lucro com caixa. `query_df` e `load_financial` abrem conexão somente para leitura e vinculam parâmetros.

## Inteligência territorial sintética

O arquivo `07_territorial_summary.sql` agrega, por UF e macrorregião, receitas e resultados líquidos alocados no recorte histórico. Parâmetros: `:company_id` e `:sector` (aceitam `NULL` para todos), `:start` e `:end` (AAAA-MM inclusivos).
A dimensão `geography` contém as 27 UFs, seus nomes, códigos e macrorregiões. A ponte `company_geography` associa a empresa fictícia a 6–8 UFs com peso em pontos-base, cuja soma é 10.000 por empresa. `v_company_geography` fornece o peso decimal; `v_territorial_monthly` distribui os valores mensais de `v_financial` pelos pesos.
É um **rateio exploratório sintético**, não contabilidade estadual; a mesma participação incide sobre receita e lucro líquido. Não some fatos originais a valores territorializados e não some margens. Consulte [Metodologia territorial](../docs/territorial.md).
