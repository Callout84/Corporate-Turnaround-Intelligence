# Inteligência financeira e simulador de recuperação

**Dados sintéticos — Simulação educacional.** Todas as empresas e operações são fictícias, geradas para ilustrar técnicas de análise. O modelo não é aconselhamento contábil, financeiro, tributário ou de investimento, nem pretende representar as práticas ou resultados de empresas reais.

## 1. Indicadores e convenções

As linhas são mensais, em reais nominais (R$). As receitas e custos são fluxos do mês; estoque, caixa e demais itens patrimoniais representam saldos ao fim do mês. Não se somam saldos patrimoniais de meses distintos. Margens, retornos e variações são **frações decimais** nos arquivos analíticos (0,10 = 10%); a interface as formata como percentuais. Valores monetários são mantidos em R$; os cálculos usam ponto flutuante e a exibição arredonda valores conforme a unidade.

| Campo | Fórmula / interpretação |
|---|---|
| `net_revenue` | Receita bruta − devoluções − tributos incidentes sobre vendas. |
| `cogs` | Custos variáveis (produção ou mercadorias) + logística + perdas de estoque. |
| `gross_profit` | Receita líquida − COGS. |
| `opex` | Custos fixos + folha de pagamento + despesas administrativas; não inclui depreciação, juros nem imposto sobre resultado. |
| `ebitda` | Lucro bruto − OPEX. Indicador contábil simplificado antes de juros, impostos sobre resultado, depreciação/amortização; **não equivale ao caixa gerado**. Não há amortização separada na base. |
| `ebit` | EBITDA − depreciação. Lucro operacional. |
| `ebt` | EBIT − juros/encargos financeiros. Resultado antes de tributos sobre lucro. |
| `net_profit` | EBT − imposto sobre resultado. |
| `gross_margin`, `operating_margin`, `ebitda_margin`, `net_margin` | Lucro bruto, EBIT, EBITDA ou lucro líquido dividido pela receita líquida, respectivamente. |
| `current_assets` | Estoques + contas a receber + caixa + outros ativos circulantes. |
| `assets` | Ativos circulantes + não circulantes. |
| `total_debt` | Passivo circulante + dívida de longo prazo. Nome técnico do campo mantido por compatibilidade; representa **passivos totais**, não apenas dívida financeira. |
| `debt_ratio` | Passivos totais / ativos totais. |
| `balance_difference` | Ativos − passivos − patrimônio líquido; deve ser próximo de zero (tolerância de centavos). |
| `current_ratio` | Ativos circulantes / passivos circulantes. |
| `working_capital` | Ativos circulantes − passivos circulantes, capital de giro líquido. |
| `roe` | Lucro líquido mensal / patrimônio líquido médio entre fim do mês anterior e fim do mês atual. Não anualizado; indisponível sem mês anterior observado ou se um patrimônio for não positivo. |
| `roa` | Lucro líquido mensal / ativos totais médios entre fim do mês anterior e fim do mês atual. Não anualizado; indisponível sem mês anterior observado. |
| `operational_cash_flow` | Fluxo de caixa operacional informado pelo gerador sintético; não se confunde com lucro ou EBITDA. |
| `break_even` | OPEX / margem bruta, ponto de equilíbrio **operacional antes da depreciação e juros**, em receita líquida. COGS é tratado como variável em relação ao volume e OPEX como fixo; se a margem bruta for nula ou negativa, não há ponto de equilíbrio finito sob essa hipótese. |
| `inventory_turnover` | COGS do mês / estoque médio entre início e fim do mês. Giro mensal, não anualizado; logística e perdas tornam este giro uma aproximação do custo de mercadorias. |
| `mom_growth`, `yoy_growth` | Variação relativa da receita líquida vs. mês anterior, ou vs. mesmo mês do ano anterior. Não se pula períodos ausentes. |
| `revenue_change_mom/yoy`, `profit_change_mom/yoy` | Diferença monetária do período comparável; variação percentual de lucro não é usada, pois troca de sinal pode criar resultados enganosos. |
| `cumulative_profit`, `cumulative_revenue` | Acumulados desde início da série de cada empresa, independentemente do recorte de exibição. |
| `ytd_profit`, `ytd_revenue` | Acumulados no ano calendário até o período. Em 2026, o histórico sintético termina em novembro (ano parcial). |
| `cogs_share`, `opex_share`, `*_share` | Análise vertical: cada item de custo dividido pela receita líquida. |
| `financial_status` | “Lucro” (resultado > R$ 0,005), “Prejuízo” (< −R$ 0,005), “Equilíbrio” (entre ambos) ou “Sem dados”. |

Denominadores não positivos, ausentes, e períodos comparáveis não observados produzem nulo, nunca zero artificial. Quando o painel agrega vários meses, a margem do período é a razão entre somas dos respectivos fluxos (e não a média simples das margens). Indicadores de estoque ou balanço devem usar o último mês do recorte ou método equivalente e explicitado.

## 2. Diagnóstico de fatores

O algoritmo compara o peso de cada item de custo (em % da receita líquida) com a mediana do grupo de empresas sintéticas do mesmo período. A primeira referência é setor e porte, desde que haja pelo menos duas observações (incluindo a empresa avaliada); caso contrário, utiliza o setor, se houver pelo menos duas. O campo `peer_scope` informa o grupo efetivo; `peer_count` informa quantas outras empresas há no grupo. `peer_net_margin`, `peer_ebitda_margin` e `peer_gross_margin` guardam as medianas de margem.

`driver` é o item com maior excesso de participação frente ao grupo, e `driver_gap` é esse excesso proporcional multiplicado pela receita líquida (R$). Na ausência de excessos positivos, usa-se o maior item monetário de custo, com excesso igual a zero. Na ausência de comparáveis, informa-se o maior item de custo, mas `driver_gap` permanece nulo. `driver_basis` esclarece qual procedimento foi usado. Inclui devoluções, tributos sobre vendas, custos de produção, logística, perdas, custos fixos, folha, administração, depreciação e juros.

Trata-se de **sinal diagnóstico** (associação/participação contábil), não causalidade, nem valor necessariamente economizável. Um custo acima da mediana pode resultar de estratégia, estrutura, escala, localização ou qualidade superior. A amostra setorial do piloto é pequena; portanto a referência tem caráter exclusivamente didático. A escolha do maior fator não identifica automaticamente a causa principal de prejuízo em uma empresa real.

## 3. Profit Recovery Simulator

Os 60 cenários de referência do SQLite usam a última observação mensal disponível de cada empresa (novembro de 2026 no piloto). No simulador interativo, a base é a última competência disponível dentro do intervalo ativo; alterar o período recalcula a sensibilidade sem alterar o histórico. Três cenários determinísticos alteram premissas em conjunto e representam o resultado mensal **em regime**, após implantação. Não são probabilidades, intervalos de confiança ou previsões estatísticas; estas últimas têm implementação e documentação próprias. O usuário pode modificar os fatores em separado.

| Entrada | Conservador | Moderado | Otimista |
|---|---:|---:|---:|
| Demanda (volume) | +1,5% | +4% | +8,5% |
| Preço | +1% | +2,5% | +4% |
| Redução de custo unitário de produção | 2,5% | 6% | 12% |
| Redução administrativa | 2,5% | 6% | 10% |
| Redução logística unitária | 2,5% | 6% | 11% |
| Redução unitária de perdas de estoque | 8% | 15% | 25% |
| Redução relativa da inadimplência | 10% | 20% | 35% |
| Redução de juros/encargos | 4% | 9% | 15% |
| Ganho de produtividade | 2% | 5% | 10% |
| Retenção adicional (pontos percentuais) | +0,5 pp | +1,5 pp | +2,5 pp |
| Custo pontual de implantação (% receita líquida base) | 4% | 10% | 20% |
| Custo mensal recorrente (% receita líquida base) | 0,5% | 1,2% | 2,5% |
| Tempo presumido até regime | 3 meses | 6 meses | 9 meses |
| Risco qualitativo | Menor | Intermediário | Elevado |

**Todas essas premissas são fictícias**, uniformes na amostra para facilitar comparação. Não correspondem a elasticidades, alíquotas, prazos ou preços observados no Brasil.

### Motor de cálculo (Python e interface)

1. O volume é multiplicado por `max(0, 1 + crescimento_demanda + retenção_incremental − 0,35 × mudança_preço)`. A retenção incremental é limitada ao complemento da taxa de retenção original. A elasticidade fictícia de 0,35 reduz o volume quando o preço cresce. O efeito da retenção presume demanda incremental proporcional; não foi estimado empiricamente.
2. Receita bruta = receita bruta base × fator volume × (1 + mudança preço). A proporção original de tributos sobre vendas e devoluções é mantida; acresce-se à proporção de devoluções `0,10 × max(0, redução_custo_unitário − 0,08)` como exemplo de penalidade de qualidade quando o corte ultrapassa 8%.
3. Receita líquida = receita bruta projetada × (1 − proporção de devoluções − proporção de tributos). O custo projetado de produção, logística e perdas = respectivos custos de base × (1 − redução proporcional) × fator volume.
4. OPEX = custos fixos base + folha base / (1 + ganho produtividade) + despesa administrativa base × (1 − redução administrativa) + custo mensal da implantação. O ganho de produtividade presume economia operacional realizável e não implica demissões. Nem todo ganho de produtividade se converte em economia de folha numa empresa real.
5. EBITDA = receita líquida projetada − COGS projetado − OPEX projetado. EBT = EBITDA − depreciação base − juros base × (1 − redução juros). Assume-se renegociação das taxas/encargos sem amortização de principal, sem reequilibrar passivos ou caixa. A dívida e seus credores não são modelados prospectivamente pelo simulador.
6. Taxa fictícia sobre resultado = imposto sobre lucro base / EBT base, limitada a [0,1], se EBT base for positivo; se não, assume-se 24%. Aplica-se apenas a EBT projetado positivo. Não representa regra tributária brasileira.
7. Lucro líquido projetado = EBT projetado − tributo projetado. `profit_delta` = lucro líquido em regime − lucro líquido base. `intervention_cost` é desembolso pontual separado (receita líquida base × taxa de implantação). A mensalidade de implantação já está descontada no lucro em regime.
8. `payback_months` = tempo até regime + teto(custo pontual / melhoria mensal do lucro) se a melhora exceder meio centavo, senão indisponível. É **proxy contábil**, não cálculo de retorno financeiro descontado: não simula fluxo durante a implantação, reinvestimento nem custo de oportunidade.
9. `recovery_months` é o tempo presumido de implantação se o resultado base for não positivo e o resultado em regime for positivo; zero se a empresa já é lucrativa e o cenário a mantém lucrativa; nulo caso não haja lucro positivo. Não representa recuperação acumulada de prejuízos históricos.
10. `cash_default_recovery` = receita líquida projetada × taxa de inadimplência base × redução relativa de inadimplência. É **proxy separado** de potencial recebimento em caixa, não contabilizado novamente no lucro; não modela vencimentos, provisões ou recuperabilidade.

### Riscos e limitações

- Preço pode reduzir demanda mais que suposto; a retenção depende de qualidade, atendimento e mercado.
- Redução de custos pode gerar devoluções, atrasos, ruptura de estoque, perda de qualidade, capacidade produtiva ou vendas. Apenas uma penalidade fictícia de devoluções foi quantificada; não se estimam efeitos humanos, trabalhistas nem ambientais.
- Ganho de produtividade, negociação de juros e recuperação de inadimplência dependem de viabilidade operacional, credores, qualidade do cliente e contratos.
- A implantação exige caixa e capacidade de execução. Um lucro projetado positivo não garante liquidez, solvência, recuperação do patrimônio ou retorno do investimento. Prazos fictícios e custos são informados como premissas, não medidos.
- Sem dados reais, não é válido aplicar os resultados a uma empresa do mundo real ou comunicar melhorias como economia efetiva.

### Indicadores adicionais do simulador — v1.1

A versão 1.1 preserva as três premissas e todos os cálculos anteriores. Acrescenta indicadores que se recalculam após cada alteração dos controles do cenário:

| Campo | Significado / fórmula |
|---|---|
| `base_margin`, `projected_margin` | Respectivamente, lucro líquido base / receita líquida base e lucro líquido projetado / receita líquida projetada. |
| `margin_delta` | Margem líquida projetada − margem líquida base, em frações decimais (multiplique por 100 para obter pontos percentuais, não variação relativa). |
| `base_gross_margin`, `projected_gross_margin` | Margens brutas, respectivas receitas líquidas menos COGS, dividido pela receita líquida. |
| `base_break_even`, `projected_break_even` | Receita líquida mensal de equilíbrio **EBITDA = 0** na base e no cenário: OPEX / margem bruta. OPEX do cenário inclui o custo mensal de implantação. |
| `base_gap_to_break_even`, `gap_to_break_even` | Ponto de equilíbrio − receita líquida base ou projetada: positivo indica receita faltante; negativo indica folga de receita; zero indica equilíbrio operacional. |
| `break_even_delta` | Ponto de equilíbrio projetado − ponto de equilíbrio base, em R$/mês. Negativo representa redução da receita mensal exigida para equilíbrio operacional. |
| `projected_cogs`, `projected_opex` | Custos variáveis e despesas operacionais do cenário, para conferência da DRE e do ponto de equilíbrio. |

O ponto de equilíbrio assume margem bruta constante em relação à receita e OPEX fixo a partir da operação simulada; não implica lucro líquido ou caixa positivo (depreciação, juros, tributos, investimentos ou vencimentos devem ser considerados separadamente). Quando a margem bruta é não positiva ou a receita líquida é zero, o ponto de equilíbrio é **indisponível** (nulo). A margem líquida projetada também é indisponível se a receita líquida projetada for zero ou negativa; não se apresenta zero artificial.

**Investimentos e recuperação:** `intervention_cost` é o investimento/desembolso inicial único necessário para a intervenção simulada, calculado como percentual da receita líquida base. `monthly_intervention_cost` é o custo recorrente mensal adicional já abatido da DRE projetada. Não se soma o investimento inicial ao custo recorrente nem se desconta novamente o recorrente do lucro em regime. Esses valores são premissas experimentais, não orçamentos aprovados ou despesas contabilizadas em empresas reais. O payback continua sendo uma aproximação contábil; o cenário não garante disponibilidade de caixa, solvência ou redução do passivo. A redução de juros indica exclusivamente o efeito presumido de renegociação de encargos; **não reduz automaticamente o saldo devedor registrado no balanço**.
