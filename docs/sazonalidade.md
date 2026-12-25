# Heatmap de sazonalidade descritiva

**Dados sintéticos — simulação educacional.** O mapa de calor usa exclusivamente
linhas da empresa e do intervalo selecionados, mantendo janeiro–dezembro em cada linha
anual. As células representam valores mensais em R$ nominais (receita líquida e lucro
líquido) ou razão decimal, apresentada como percentual (margem líquida). A cor da
receita vai de azul escuro a azul claro; para lucro e margem, a escala divergente é
simétrica em torno de zero (vermelho para valores negativos e verde para positivos).
A legenda numérica e o tooltip permitem interpretar valores sem depender só da cor.

Células sem observação ou fora do recorte são `null`, não zero; em particular,
dezembro/2026 não faz parte da base e não recebe valor imputado. Um lucro igual a zero
continua uma observação válida. O tooltip informa empresa, indicador, período, valor,
unidade, variação absoluta contra o mês imediatamente anterior e o mesmo mês do ano
anterior, quando presentes no recorte. Para margem, as diferenças são expressas em
pontos percentuais (p.p.), não como crescimento relativo. Comparações ausentes recebem
“n/d no recorte”. Meses ausentes não geram tooltip. A escala de cores é calculada por
empresa, indicador e recorte: comparar intensidade de cor entre recortes distintos
não equivale a comparar magnitudes.

O gráfico não realiza decomposição sazonal, teste de significância ou inferência
causal. Padrões do calendário são exploratórios e refletem premissas artificiais do
gerador e outras variações da série. Tendência, efeito de escala e eventos não são
separados. Os dados de 2026 são parciais; o mapa não transforma ausência em previsão.
Projeções de 2027, Monte Carlo e indicadores de validação da v1.0 seguem independentes.

## Integração e teste
`frontend/sazonalidade.js` define `CTISeasonality.build(rows, options)`,
retornando `data` (trace Heatmap Plotly), `layout` e `statistics`. As linhas devem
ser de uma única empresa, sem duplicidades por período. Use:

```js
const heatmap = CTISeasonality.build(historical(), {
  metric:'net_revenue',
  companyName: company().company_name,
  from: state.from,
  to: state.to
});
plot('heatmap', heatmap.data, heatmap.layout);
```

A função independe de Plotly na construção do trace, não modifica os dados originais
nem lê APIs externas. Execute `node --test tests/test_sazonalidade.js` para validar
matriz, tipos, escala, tooltip, máscara e correspondência com o payload integral.
