# Inteligência territorial — simulação educacional

## Propósito e limites

A análise territorial mostra **como os valores sintéticos existentes seriam distribuídos sob uma hipótese fictícia de presença empresarial**. As 20 empresas são fictícias. Nenhuma demonstração financeira, sede, filial, participação comercial, indicador econômico estadual ou posição de mercado real foi extraída de uma empresa ou fonte regional.

Os estados e macrorregiões são dimensões geográficas de referência. A distribuição é totalmente sintética, **não representa distribuição efetiva de vendas ou custos**. Use o mapa para praticar filtros, concentração geográfica, integração SQL e visualização. Não interprete o percentual de alocação como participação de mercado, risco geográfico ou oportunidade comercial real.

## Geração reproduzível

`src/territorial.py` mantém a classificação das 27 UFs nas cinco grandes regiões. Cada identificador fictício tem um footprint de 6 a 8 UFs: seleciona-se uma UF de cada região, mais 1–3 UFs sem repetição, usando ordenações determinísticas por SHA-256 do identificador da empresa, UF, propósito e versão fixa `cti-territorial-v1`.

São derivados pesos inteiros iniciais entre 100 e 999, normalizados em 10.000 pontos-base pelo método dos maiores restos. O desempate usa a sigla da UF. A soma é **exatamente 100%**; todos os pesos utilizados são positivos. A parametrização é fixa no tempo, independente da semente financeira e não utiliza os valores da imagem de referência.

Para cada empresa-período, no SQLite:

- Receita líquida alocada = receita líquida original calculada em `v_financial` × peso decimal da UF.
- Resultado líquido alocado = resultado líquido original × peso decimal da UF.
- Participação de receita = soma da receita alocada na UF/região ÷ soma da receita alocada no mesmo recorte.
- Margem ponderada (se apresentada) = soma dos resultados ÷ soma das receitas; denominador zero retorna valor nulo.

A mesma proporção de rateio é aplicada à receita e ao resultado; portanto **uma empresa tem a mesma margem implícita em todas as suas UFs** num determinado período. O mapa não estima margens estaduais independentes. A UF ausente na lista de alocação da empresa significa que ela não tem atuação simulada naquela UF; dados financeiros originalmente ausentes continuam nulos, não viram zero. Não se cria histórico em dezembro/2026, que está fora da base; tampouco se imputam projeções regionais 2027.

## Modelo SQLite, CSV e Excel

| Objeto | Granularidade | Campo / uso |
|---|---|---|
| `geography` | UF | `uf` PK, `uf_name`, `code` identificador numérico, `region` |
| `company_geography` | empresa × UF | `company_id`, `uf` (PK/FK), `weight_bps` inteiro > 0 |
| `v_company_geography` | empresa × UF | dimensões, `weight_bps`, `weight` decimal |
| `v_territorial_monthly` | empresa × período × UF | `company_id`, `sector`, `period`, `uf`, `region`, `net_revenue`, `net_profit`, `weight` |
| `sql/07_territorial_summary.sql` | UF no recorte | agregação parametrizada com contagens de empresas e meses |

No produto final, a dimensão tem 27 UFs; a ponte tem 138 pesos em 20 empresas; a visão mensal de 2021-01 a 2026-11 tem 9.798 alocações, que reconciliam com as 1.420 linhas financeiras originais. Os totais territoriais não são receitas ou lucros adicionais. No Power BI, use as alocações como fato separado, com relações muitos-para-um para dimensões; não faça junção que replique a receita original para cada estado. As medidas de margem devem usar DIVIDE(SUM(resultado), SUM(receita)), jamais soma de percentuais.

## Geometria cartográfica

A geometria verdadeira dos limites estaduais utiliza **Natural Earth, Admin 1 – States, Provinces, 1:10m**, de domínio público. Foi selecionado somente o Brasil e reduzida a precisão das coordenadas a quatro casas decimais, conservando as estruturas de polígonos/multipolígonos. Adicionaram-se siglas, nomes, códigos e macrorregiões. Cartografia generalizada para visualização interativa educacional, não indicada a levantamentos legais ou análise de precisão.

- [Termos de uso do Natural Earth (domínio público)](https://www.naturalearthdata.com/about/terms-of-use/).
- [Fonte GeoJSON fixada em commit](https://github.com/nvkelso/natural-earth-vector/blob/ca96624a56bd078437bca8184e78163e5039ad19/geojson/ne_10m_admin_1_states_provinces.geojson).
- Subconjunto brasileiro versionado em `assets/brazil_uf.geojson`, contendo as 27 feições, com metadados de procedência dentro do GeoJSON.
- `python scripts/vendor_geography.py` restaura a partir da fonte fixada, quando houver internet. A compilação normal do HTML lê o GeoJSON já incluído no projeto, sem buscar dados geográficos externos, sem token e sem serviço de mapas ativo.

Crédito cartográfico: **Made with Natural Earth**. Valores do mapa: rateio sintético do CTI, sem associação financeira com Natural Earth.

## Validações realizadas

- 27 UFs únicas, classificação em todas as 5 regiões e anéis de polígonos fechados, com coordenadas finitas no recorte brasileiro.
- Pesos em pontos-base inteiros, não negativos (estritamente positivos nas UFs selecionadas), total 10.000 por empresa, reproduzíveis.
- Chaves externas e integridade do SQLite, ausência de duplicidades empresa–período–UF, cobertura dos 27 estados na base, filtro parametrizado.
- Reconciliação SQL dos valores mensais com a DRE central; a soma dos pesos por mês é 1. Pequenas diferenças de arredondamento binário são verificadas com tolerância muito inferior a um centavo; arredondamento de apresentação não altera os fatos.
- Ausências de valores preservadas; instalação transacional e reversível, sem alteração dos registros brutos.
- Testes unitários e de integração do módulo estão em `tests/test_territorial.py`.

