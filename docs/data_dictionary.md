# Dicionário de dados — CTI

> Dados sintéticos. Não há informações de empresas, clientes ou fornecedores reais.

## Convenções

- **Granularidade histórica:** uma linha por empresa e mês, de 2021-01 a 2026-11. A chave composta é `company_id + period`; `period` usa o padrão `YYYY-MM`. Dezembro de 2026 não foi observado.
- **Unidades monetárias:** R$ nominais sintéticos. Não representam demonstrações contábeis reais. Custos e despesas aparecem como valores de magnitude positiva e são subtraídos nas fórmulas de resultado, salvo indicadores expressamente assinados.
- **Taxas e razões:** valores decimais em tabelas analíticas, como 0,1 = 10% quando percentual; em gráficos podem ser formatadas como porcentagem.
- **Nulos:** valor não disponível/indefinido. Uma divisão com denominador inválido não deve ser interpretada como zero.
- **Estoques, disponibilidades, obrigações e patrimônio:** saldos de fim de mês, não somáveis automaticamente entre meses.
- **Receitas, despesas e resultado:** fluxos do mês, em geral agregáveis quando se respeitam as chaves e os períodos.

## Empresas — `companies.csv`

| Campo | Significado | Unidade |
|---|---|---|
| company_id | Identificador estável da empresa fictícia | Texto |
| company_name | Nome fictício | Texto |
| sector | Setor econômico simulado | Categoria |
| size | Porte simulado | Categoria |

## Fatos mensais e indicadores — `monthly.csv`

| Campo | Significado | Unidade |
|---|---|---|
| company_id, company_name, sector, size | Identificação da empresa | Texto/categoria |
| period | Competência mensal | YYYY-MM |
| gross_revenue | Receita bruta | R$ |
| returns | Devoluções/deduções comerciais | R$ |
| sales_tax | Tributos incidentes em vendas | R$ |
| variable_cost | Custo variável associado à operação | R$ |
| logistic_cost | Custo logístico | R$ |
| inventory_loss | Perda ou desperdício de estoque | R$ |
| fixed_cost | Custo fixo operacional | R$ |
| payroll | Folha de pagamento | R$ |
| admin_cost | Despesas administrativas | R$ |
| depreciation | Depreciação | R$ |
| interest | Despesas de juros | R$ |
| income_tax | Tributos sobre lucro | R$ |
| inventory | Estoque final | R$ |
| inventory_begin | Estoque inicial | R$ |
| receivables | Contas a receber | R$ |
| cash | Disponibilidades | R$ |
| other_current_assets | Outros ativos circulantes | R$ |
| noncurrent_assets | Ativos não circulantes | R$ |
| current_liabilities | Passivos circulantes | R$ |
| long_term_debt | Dívida de longo prazo | R$ |
| equity | Patrimônio líquido, possivelmente negativo | R$ |
| operational_cash_flow | Fluxo de caixa operacional simulado, possivelmente negativo | R$ |
| investment | Investimento simulado | R$ |
| customers | Quantidade simulada de clientes | Contagem |
| suppliers | Quantidade simulada de fornecedores | Contagem |
| default_rate | Taxa de inadimplência simulada | Razão |
| retention_rate | Taxa de retenção simulada | Razão |
| units_sold | Volume de vendas simulado | Unidades |
| price | Preço médio simulado | R$/unidade |
| productivity | Índice de produtividade simulado | Índice |
| net_revenue | Receita líquida | R$ |
| cogs | Custos diretos: variáveis + logística + perdas | R$ |
| opex | Gastos operacionais: fixos + folha + administração | R$ |
| gross_profit | Lucro bruto | R$ |
| ebitda | Resultado antes de juros, tributos sobre lucro, depreciação e amortização (quando aplicável) | R$ |
| ebit | Resultado operacional após depreciação | R$ |
| ebt | Resultado antes de tributos sobre lucro | R$ |
| net_profit | Lucro/prejuízo líquido | R$ |
| gross_margin | Lucro bruto / receita líquida | Razão |
| ebitda_margin | EBITDA / receita líquida | Razão |
| operating_margin | EBIT / receita líquida | Razão |
| net_margin | Lucro líquido / receita líquida | Razão |
| roe | Retorno sobre patrimônio líquido | Razão |
| roa | Retorno sobre ativos | Razão |
| current_ratio | Liquidez corrente | Razão |
| working_capital | Capital de giro | R$ |
| debt_ratio | Razão de endividamento | Razão |
| break_even | Ponto de equilíbrio estimado | R$ |
| inventory_turnover | Giro de estoque | Razão |
| mom_growth | Variação mensal de receita | Razão |
| yoy_growth | Variação anual de receita (mesmo mês anterior) | Razão |
| cumulative_profit | Lucro líquido acumulado na série | R$ |
| driver | Fator descritivo de atenção identificado pela regra diagnóstica | Categoria |
| driver_gap | Excesso proporcional de custo ante pares multiplicado pela receita líquida | R$ |
| financial_status | Classificação sintética de situação financeira | Categoria |
| assets | Ativos totais | R$ |
| total_debt | Passivo circulante + dívida de longo prazo; representa passivos totais, não só dívida financeira | R$ |
| current_assets | Ativos circulantes | R$ |
| cogs_share | Custos diretos / receita líquida | Razão |
| opex_share | Despesas operacionais / receita líquida | Razão |
| balance_difference | Ativos − passivos − patrimônio; deve ser próximo de zero | R$ |
| profit_change_mom, profit_change_yoy | Diferença monetária de lucro vs. mês anterior/mesmo mês do ano anterior | R$ |
| revenue_change_mom, revenue_change_yoy | Diferença monetária de receita vs. mês anterior/mesmo mês do ano anterior | R$ |
| cumulative_revenue | Receita líquida acumulada desde o início da série | R$ |
| ytd_profit, ytd_revenue | Lucro líquido e receita líquida acumulados no ano calendário | R$ |
| peer_count | Número de outras empresas comparáveis no grupo efetivo | Contagem |
| peer_scope | Referência de comparação: setor e porte ou setor | Categoria |
| returns_share, sales_tax_share | Participação de devoluções e tributos sobre vendas na receita líquida | Razão |
| variable_cost_share, logistic_cost_share, inventory_loss_share | Participação dos componentes de custos diretos na receita líquida | Razão |
| fixed_cost_share, payroll_share, admin_cost_share | Participação dos componentes de despesas na receita líquida | Razão |
| depreciation_share, interest_share | Depreciação e juros em relação à receita líquida | Razão |
| peer_net_margin, peer_ebitda_margin, peer_gross_margin | Medianas das respectivas margens do grupo | Razão |
| driver_basis | Critério efetivo de seleção do fator de atenção | Texto |

O denominador, a janela e as fórmulas de cada indicador financeiro estão especificados na [metodologia financeira](finance.md); as taxas não devem ser somadas nem agregadas por média simples na ausência de justificativa.

## Cenários — `scenarios.csv`

Por empresa e tipo de cenário, os campos de entrada representam variações aplicadas à situação base. Colunas principais:

| Campo | Significado | Unidade |
|---|---|---|
| company_id | Identificador da empresa | Texto |
| scenario | Conservador, moderado ou otimista | Categoria |
| base_period | Último mês que fundamenta a sensibilidade | YYYY-MM |
| base_net_profit | Lucro líquido de referência | R$ |
| projected_net_profit | Lucro mensal estimado se válidas as premissas | R$ |
| profit_delta | Diferença estimada frente à base | R$ |
| base_net_revenue | Receita líquida de referência | R$ |
| projected_net_revenue | Receita líquida estimada | R$ |
| intervention_cost | Custo pontual estimado | R$ |
| monthly_intervention_cost | Custo recorrente estimado | R$ |
| payback_months | Prazo estimado de retorno, quando calculável | Meses |
| ramp_months | Período assumido para implantação | Meses |
| recovery_months | Prazo estimado de recuperação, quando calculável | Meses |
| risk | Indicação qualitativa de risco das hipóteses | Categoria |
| base_margin, projected_margin | Margem líquida da base e margem líquida estimada | Razão |
| margin_delta | Diferença de margem projetada menos base, em fração (0,01 = 1 p.p.) | Razão |
| base_gross_margin, projected_gross_margin | Margens brutas da base e estimada | Razão |
| base_break_even, projected_break_even | Pontos de equilíbrio operacionais antes da depreciação e juros na base e cenário | R$ |
| gap_to_break_even, base_gap_to_break_even | Ponto de equilíbrio menos receita líquida estimada/base; positivo = falta, negativo = folga | R$ |
| break_even_delta | Diferença entre ponto de equilíbrio projetado e de referência | R$ |
| projected_cogs, projected_opex | Custos diretos e despesas operacionais projetados | R$ |
| cash_default_recovery | Proxy de recuperação de caixa associada à inadimplência, separada do lucro | R$ |
| projected_gross_revenue, projected_ebitda, projected_ebt | Receita bruta, EBITDA e resultado antes dos tributos sobre lucro estimados | R$ |
| volume_factor | Fator de volume após as hipóteses de demanda, retenção e preço | Razão |
| demand_growth, price_change | Variação assumida de demanda e preço | Razão |
| production_cost_reduction, admin_reduction, logistic_reduction, inventory_loss_reduction | Reduções assumidas de custos unitários, despesas administrativas, logística e perdas | Razão |
| default_reduction, interest_reduction | Reduções relativas de inadimplência e de juros, respectivamente | Razão |
| productivity_gain | Ganho assumido de produtividade | Razão |
| retention_gain | Retenção incremental (0,01 = 1 ponto percentual) | Razão |
| upfront_rate, monthly_cost_rate | Custo pontual e recorrente da intervenção em relação à receita líquida base | Razão |

Veja [metodologia financeira](finance.md) para os coeficientes, custos, simplificações e impactos adversos possíveis. Recuperação projetada não equivale a solvência comprovada.

## Projeções — `forecasts.csv`

| Campo | Significado | Unidade |
|---|---|---|
| company_id | Identificador da empresa | Texto |
| period | Competência do cenário estatístico | YYYY-MM |
| forecast_revenue | Estimativa de receita líquida mensal | R$ |
| forecast_profit | Estimativa de lucro líquido mensal | R$ |
| revenue_low, revenue_high | Limites empíricos estimados de receita, quando disponíveis | R$ |
| profit_low, profit_high | Limites empíricos estimados de lucro, quando disponíveis | R$ |
| model | Descrição dos métodos selecionados por alvo | Texto |
| revenue_model, profit_model | Método selecionado para receita líquida/lucro líquido | Categoria |
| cutoff | Última competência disponível no treinamento | YYYY-MM |
| horizon | Distância em meses desde o corte (2 a 13 para 2027) | Meses |

## Validação — `validation.csv`

| Campo | Significado | Unidade |
|---|---|---|
| split | Partição de avaliação (desenvolvimento ou teste temporal) | Categoria |
| target | Alvo: receita ou lucro | Categoria |
| model | Método avaliado | Categoria |
| mae, rmse | Erro absoluto médio e raiz do erro quadrático médio | R$ |
| normalized_mae | MAE normalizado pela receita média recente da empresa na janela de treino (não é MAPE) | Razão |
| n_predictions | Quantidade de previsões comparadas | Contagem |
| selected | Indicação de seleção do método pelo desenvolvimento | Booleano |
| train_cutoff | Cortes de treinamento efetivos | Texto |
| empirical_band_coverage | Cobertura histórica no holdout para método selecionado | Razão |

## Diagnóstico exploratório — `diagnostics.csv`

| Campo | Significado | Unidade |
|---|---|---|
| company_id, period | Identificação da empresa e competência | Texto/AAAA-MM |
| net_margin | Margem líquida | Razão |
| cost_ratio | Proporção combinada de custos e despesas sobre receita | Razão |
| revenue_growth | Variação mensal da receita | Razão |
| anomaly_score | Escore retrospectivo de atipicidade (maior = mais atípico) | Escore |
| is_anomaly | Sinal para revisão descritiva, não fraude ou erro de dados | Booleano |
| cluster | Grupo exploratório atribuído por K-Means | Categoria |
| cluster_label | Rótulo do grupo por margem relativa | Categoria |
| risk_profile | Perfil descritivo pelo sinal da margem média recente; não é rating de crédito | Categoria |
| cluster_silhouette | Coeficiente de separação dos grupos | Escore |

Veja [metodologia de modelagem](models.md); uma métrica calculada em dados sintéticos não mede desempenho real. Os CSVs de detalhe (backtest, calibração, explicabilidade e Monte Carlo) complementam a evidência metodológica.

## Auditoria — `audit.csv`

| Campo | Significado |
|---|---|
| stage | Etapa do tratamento/validação |
| issue | Ocorrência identificada |
| count | Contagem afetada |
| action | Ação registrada |
| detail | Informação contextual |

## Integridade e rastreabilidade

`data/raw/` contém o material sintético antes do tratamento; `data/treated/` contém dados limpos. Os arquivos analíticos são derivados pelo pipeline, e o manifesto identifica os arquivos e a configuração da execução. O SQLite é uma representação relacional das chaves, fatos e resultados. As tabelas devem ser ligadas pela chave de empresa e período (evitar unir apenas pelo nome ou apenas pelo mês).

## Colunas auxiliares da view SQLite

O backend exporta a view analítica com as 89 colunas comuns à exportação estática e 22 colunas auxiliares (111 colunas no piloto). Isso preserva a rastreabilidade e permite conciliar a representação relacional com a camada analítica.

- `year`, `month`: componentes inteiros da competência mensal, úteis para filtros e agrupamentos SQL.
- `total_assets`, `total_liabilities`: ativos e passivos totais calculados pela view; correspondem a `assets` e `total_debt` quando comparadas as duas representações.
- As 18 colunas com prefixo `metric_` guardam calculados ou atributos redundantes da tabela de indicadores, distinguindo-os dos campos homônimos da view financeira. Para agregações de negócio, use a coluna principal sem prefixo; não some versões redundantes. São campos de comparação: `metric_balance_difference`, `metric_cogs`, `metric_company_name`, `metric_current_assets`, `metric_current_ratio`, `metric_debt_ratio`, `metric_ebit`, `metric_ebitda`, `metric_gross_margin`, `metric_gross_profit`, `metric_net_margin`, `metric_net_profit`, `metric_net_revenue`, `metric_operating_margin`, `metric_opex`, `metric_sector`, `metric_size`, `metric_working_capital`.
