# Engenharia de dados e qualidade

**Dados sintéticos — simulação educacional.** Não foram usados CNPJs, pessoas, transações de empresas reais, preços de mercado nem observações econômicas externas. Os nomes têm sufixo "(fictícia)" para deixar isso explícito.

## Universo

São 20 empresas, duas por cada um dos dez setores, com 71 observações mensais por empresa, de janeiro de 2021 a novembro de 2026 (1.420 registros). Dezembro de 2026 não foi gerado: o ano é parcial (jan–nov). O exemplo controla as premissas por setor, porte e calendário, usando semente NumPy configurável (42 por padrão do pipeline). Não é uma amostra representativa da economia brasileira.

| Setor | Características modeladas |
|---|---|
| Varejo | Estoque relevante, sazonalidade de fim de ano, custo de mercadoria. |
| Supermercados | Insumos/mercadorias com proporção maior, estoques e perdas. |
| Indústria | Maior tíquete, estoques e ativos fixos. |
| Logística | Participação logística maior, estoques pequenos. |
| Tecnologia | Folha de pagamento mais relevante, estoque e logística baixos. |
| Construção civil | Tíquete elevado e maior capital empatado em estoques. |
| Alimentação | Tíquete baixo, perdas e sazonalidade ilustrativas. |
| Comércio eletrônico | Logística, devoluções e sazonalidade de fim de ano. |
| Agronegócio | Sazonalidade ilustrativa, estoques e desperdício maiores. |
| Farmácias | Estoque e custos de mercadoria relevantes. |

Em cada setor, a empresa de porte médio sofre pressão gradual após o 24º mês: menores vendas, maiores custos proporcionais, perdas, inadimplência e pressão de dívida. O par de grande porte tem crescimento moderado. Esses mecanismos são escolhas didáticas; não significam que porte seja causal nem que empresas grandes tenham necessariamente melhor desempenho. Variação aleatória e sazonalidade evitam trajetórias idênticas.

## Zonas de dados

1. **Bruta**: cadastro mestre, extração mensal com falhas injetadas e extrato de contingência contendo apenas os valores necessários à recuperação.
2. **Tratada**: cadastro, série mensal ordenada e consistente, auditoria, log de transformação por célula/registro e relatório de qualidade.
3. **Analítica**: calculada pelos módulos seguintes a partir da série tratada; os dados brutos não são usados nos KPIs.

Campos monetários em R$ nominais simulados, arredondados a centavos. Taxas em proporção (0 a 1). O estoque e as demais contas patrimoniais são saldos de fim do mês; o estoque inicial usa o estoque final anterior. Não somar saldos patrimoniais mensais como receitas.

## Reconciliação

Receita bruta = unidades vendidas × preço. Devoluções e tributos de vendas são deduções, não despesas adicionais. Custos variáveis, logísticos e perdas de estoque compõem os custos de venda nesta abstração; custos fixos, folha e administração compõem despesas operacionais, sem dupla contagem. Despesas financeiras, depreciação e imposto de renda têm linhas distintas. O imposto de renda é alíquota sintética aplicada apenas a lucro tributável positivo, não uma simulação da legislação tributária brasileira.

Ativos totais = caixa + estoque + recebíveis + outros ativos circulantes + ativos não circulantes. Passivos + patrimônio líquido = passivo circulante + dívida de longo prazo + patrimônio líquido; o patrimônio é apurado como residual para reconciliar a identidade contábil.

Fluxo de caixa operacional (CFO) pelo método indireto, simplificado: lucro líquido + depreciação - variações do estoque, recebíveis e outros ativos circulantes + variação do passivo circulante. A simplificação trata o passivo circulante como operacional para esse cálculo; não equivale a uma DFC real e completa. O saldo de caixa é uma premissa independente de solvência/liquidez, com aportes e distribuições residuais implícitos não detalhados. Não interprete a diferença entre caixa inicial e final como CFO, nem use essa base para inferir dividendos/financiamentos observados.

Clientes, fornecedores e produtividade são indicadores aproximados mensais, não entidades ou cadastros pessoais. Produtividade = unidades / estimativa de equivalentes de equipe (folha / R$ 5.500), apenas um índice experimental. Inadimplência e retenção são proporções simuladas, sem coortes ou contratos reais.

## Qualidade e rastreabilidade

A extração inicial contém deliberadamente 12 duplicidades exatas, 6 formatos de data MM/YYYY, 5 valores monetários em texto, 10 células ausentes, 4 chaves órfãs e 5 outliers de receita (15 vezes o valor original). O pipeline remove duplicidades idênticas (mantendo cópia válida), padroniza datas e números, detecta chave órfã contra cadastro mestre e identifica outlier de receita quando ela diverge em mais de 5% do produto unidades × preço. Como este vínculo é exato por construção, o método tem significado apenas neste esquema sintético: não é um detector de outliers estatístico geral.

As correções de nulos, chaves e outliers exigem extrato de contingência, por source_id e campo. Trata-se de uma simulação de fonte redundante confiável, não uma imputação inferida de dados reais. Sem extrato correspondente, a execução falha; **não há conversão silenciosa de ausentes em zero**. O log contém valores anterior/posterior, identificador, campo e causa. Depois da reconciliação, o pipeline verifica cobertura por empresa, chave composta, integridade referencial, tipos, valores faltantes e finitos, taxas válidas, não negatividade (exceto CFO e patrimônio), igualdade contábil e receita.

Arquivos: data/raw/companies.csv, data/raw/monthly_raw.csv, data/raw/recovery_extract.csv, data/treated/companies.csv, data/treated/monthly.csv, data/treated/audit.csv, data/treated/transformation_log.csv, data/treated/quality_report.json. Todos são regeneráveis com a mesma semente.
