# Importação, exportação e integração analítica · v1.0 pública

**Dados sintéticos — Simulação educacional.** O CTI usa empresas fictícias e não aceita registros privados de empresas reais. O histórico vai de janeiro de 2021 a novembro de 2026 (2026 parcial); 2027 contém previsões e cenários experimentais, não fatos. Valores monetários nominais em BRL; margens e taxas são proporções decimais, salvo unidade explicitada.

## 1. Validação de portabilidade CSV (Python)

Na raiz do pacote, após executar o pipeline ou usando o snapshot já incluído:

```bash
python scripts/validate_import.py data/analytics/monthly.csv
python scripts/validate_import.py data/analytics/monthly.csv --report docs/import_validation.json
# Exemplo de recorte baixado pelo navegador, substitua pelo caminho do arquivo:
python scripts/validate_import.py "cti-recorte.csv" --db data/cti.sqlite
```

O utilitário lê **somente para validação**, sem gravar os dados importados. Ele abre a view `v_analytics` de `data/cti.sqlite` com `mode=ro` e `query_only=ON`. Nem o histórico, nem o banco, nem o CSV fonte são modificados. `--report` é opcional e deve designar outro arquivo. O resultado JSON contém linhas lidas, linhas conciliadas, chaves únicas, cobertura do histórico, contagem de campos e detalhes de até 30 inconsistências. Códigos de saída: `0` conciliado, `1` rejeitado por qualidade, `2` falha de leitura/operação.

Contrato:

- CSV UTF-8, com ou sem BOM; separador vírgula ou ponto e vírgula. Números com ponto decimal (vírgula decimal aceita quando o separador é `;`), sem separadores de milhares ou símbolos de moeda. Preserve precisão original; não salve números arredondados para exibição.
- Cabeçalhos obrigatórios: `company_id`, `period`, `net_revenue`, `net_profit`. Outros campos são opcionais, mas devem existir na view e todos os fornecidos serão conciliados. Chave composta: empresa e período `YYYY-MM`.
- São rejeitados: colunas inexistentes/duplicadas, registros duplicados, chave inválida ou ausente no snapshot, número inválido ou não finito (`NaN`, infinito), diferença de valor, célula indevidamente vazia/ocupada, linha truncada, aspas mal fechadas e arquivo acima de 50 MiB. Vazios opcionais permanecem `NULL`; não são zero. Tolerância numérica de ponto flutuante: absoluta `1e-8`, relativa `1e-12`.
- O histórico completo e recortes são aceitos: cobertura abaixo de 100% em um recorte é normal. O validador compara ao snapshot local; sucesso **não** certifica origem de dados externos nem resultados reais. Não use exportações de `scenarios` ou `forecasts` como histórico.

Evidência do pacote: `docs/import_validation.json` registra a comparação da exportação analítica com o banco de referência. Os testes incluem CSV com BOM, ponto e vírgula, vírgula decimal, duplicidade, alterações, nulos, números inválidos, recortes e proteção contra sobrescrever o banco.

### Premissas de cenário em JSON

O campo de versão do formato `cti-scenario` permanece `1.1` para compatibilidade com a iteração privada. Não é a numeração do lançamento público do dashboard. O arquivo contém apenas premissas locais e a competência-base; não altera o histórico.

## 2. Uso no Excel

**Preferencial:** abra `data/Corporate_Turnaround_Intelligence.xlsx`. A primeira aba `LEIA_ME` explica a natureza educacional, recortes e unidades. As abas de dados vêm filtráveis e a linha de cabeçalho congelada. `monthly` é o histórico analítico; `companies` é o cadastro; `scenarios` e `forecasts` são projeções separadas; `validation`, `diagnostics` e abas de modelos descrevem evidências.

Se preferir CSV, use a importação de texto/CSV da guia Dados (nomes de menus podem variar por idioma e versão), selecione UTF-8 e confira o delimitador na prévia. `company_id` deve ser texto; `period` é texto no arquivo. Para uma coluna de data de calendário, converta `YYYY-MM` em primeiro dia do mês. Use número decimal para valores de moeda e margens, número inteiro para contagens. Defina a localidade conforme separador decimal do CSV; os arquivos originais do CTI usam ponto decimal. Formate margens como percentual na visualização sem multiplicar seu conteúdo por 100. Não transforme vazios em zero. Ao criar recortes ou cópias, mantenha o arquivo original.

Em tabela dinâmica, agregue receitas, despesas e lucros por soma. Calcule margem do grupo com `soma do lucro líquido / soma da receita líquida`, em vez de somar margens. Evite somar saldos patrimoniais (estoques, caixa, endividamento) ao longo do tempo; para evolução mensal, use o saldo de cada mês. Uma comparação anual de 2026 deve explicitar que se trata apenas de janeiro a novembro.

## 3. Modelo sugerido no Power BI Desktop

Importe a pasta de CSVs analíticos ou as abas equivalentes do XLSX em modo Importação. Não foi produzido nem testado um arquivo `.pbix`; o pacote oferece dados, consultas e este guia de integração. Em Power Query, confira o UTF-8/locale, tipos, contagens, chaves únicas e duplicidades antes de carregar. Use tabelas separadas; não una fatos históricos e projeções como se fossem a mesma realidade.

| Tabela / arquivo | Granularidade | Chave de negócio | Papel |
|---|---|---|---|
| `companies` | 1 linha por empresa | `company_id` | dimensão empresa/setor/porte |
| `monthly` | empresa × mês histórico | `company_id`, `period` | fato histórico analítico |
| `scenarios` | empresa × cenário | `company_id`, `scenario` | simulação de recuperação, base em `base_period` |
| `forecasts` | empresa × mês futuro | `company_id`, `period` | previsões, intervalos empíricos |
| `diagnostics` | empresa × mês histórico | `company_id`, `period` | anomalias e agrupamentos experimentais |
| `model_backtest_detail` | split × alvo × modelo × empresa × mês | chaves compostas | evidência de validação, não fato histórico |
| `validation` | split × alvo × modelo | `split`, `target`, `model` | métricas de modelo agregadas |

Relacionamentos: `companies[company_id]` (1) → `monthly[company_id]`, `scenarios[company_id]`, `forecasts[company_id]` e `diagnostics[company_id]` (N). Direção única, da dimensão para os fatos. Crie uma dimensão calendário mensal com meses únicos de 2021 a 2027 e uma coluna `period` no mesmo padrão; calibre separadamente a janela histórica e futura. Relacione o calendário por `period` a `monthly`, `forecasts` e `diagnostics`. Cenários têm `base_period` e não devem ser tratados como fatos mensais; mantenha a relação de calendário inativa ou não a crie. Não crie relacionamento fato-a-fato para mesclar dados no visual; utilize dimensões comuns. Setor e porte podem permanecer na dimensão `companies`.

Exemplos de medidas DAX (nomes de tabelas conforme acima; o separador de argumentos varia pelo locale):

```DAX
Receita Líquida = SUM(monthly[net_revenue])
Lucro Líquido = SUM(monthly[net_profit])
EBITDA = SUM(monthly[ebitda])
Margem Líquida = DIVIDE([Lucro Líquido], [Receita Líquida])
Margem EBITDA = DIVIDE([EBITDA], [Receita Líquida])
Receita Prevista = SUM(forecasts[forecast_revenue])
Lucro Previsto = SUM(forecasts[forecast_profit])
```

A dimensão empresa elimina a necessidade de copiar setor/porte em medidas. Estabeleça filtros exclusivos das medidas históricas e futuras. Não some cenários alternativos: compare conservador, moderado e otimista separadamente. Payback e margens não são medidas somáveis. Margens percentuais devem mostrar `BLANK()` quando a receita é zero ou indisponível. Consulte `docs/finance.md` e `docs/data_dictionary.md` para a lógica e a granularidade.

### Inteligência territorial sintética

Para analisar a distribuição por estado, importe `data/analytics/territorial.csv` (empresa × competência × UF, com receita e resultado alocados) e `data/analytics/geography.csv` (ponte empresa × UF, com pesos). Extraia a dimensão UF da tabela SQLite `geography` ou use a classificação distinta de UF/região. Relacione o fato territorial a empresa, calendário e UF com cardinalidade muitos-para-um. Não some o fato territorial ao histórico principal: são duas representações dos mesmos valores financeiros. Calcule margem a partir das somas e explicite que a alocação é fictícia. O fato territorial não contém ativos, estoque ou dívidas por estado.

## 4. Consulta ao SQLite e exportação pela API local

O banco relacional `data/cti.sqlite` contém dimensões, fatos normalizados, indicadores e cenários. As views `v_financial` (cálculo contábil) e `v_analytics` (histórico completo) permitem consulta reprodutível. Os arquivos `sql/*.sql` trazem consultas parametrizadas: DRE, benchmarking, comparação temporal, análise de perdas, cenários e auditoria patrimonial. Exemplo:

```python
from src.database import query_df
from pathlib import Path

sql = Path('sql/01_monthly_financial.sql').read_text(encoding='utf-8')
resultado = query_df('data/cti.sqlite', sql, {
    'company_id': 'E001', 'start': '2026-01', 'end': '2026-11'
})
resultado.to_csv('recorte_E001.csv', encoding='utf-8-sig', index=False)
```

O backend é local, vinculado a `127.0.0.1`, e consulta o banco em modo somente leitura:

```bash
python backend.py --port 8000
```

No navegador, teste `http://127.0.0.1:8000/api/health`, `/api/companies`, `/api/monthly?company=E001&start=2026-01&end=2026-11`, `/api/scenarios?company=E001` e `/api/export.csv?company=E001&start=2026-01&end=2026-11`. Os períodos são validados em `YYYY-MM`; a API rejeita datas inválidas e recorte invertido. O CSV de recorte usa UTF-8/BOM. A versão HTML estática pode exportar seus dados analíticos incorporados, sem backend. Ambos os caminhos de exportação histórica são aceitos pelo validador.

Para testar tudo sem alterar o banco:

```bash
python -m unittest tests.test_import -v
```

Esse conjunto compara CSV × SQLite, testa parâmetros inválidos, consulta as rotas reais HTTP em servidor local com porta efêmera, exporta um recorte e valida todas as suas células, verificando o SHA-256 do SQLite antes/depois. Não expõe servidor publicamente e não comunica dados a terceiros.
