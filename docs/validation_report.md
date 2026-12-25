# Relatório de validação — v1.0 pública (25/12/2026)

**Dados sintéticos — simulação educacional.** Este relatório verifica integridade,
consistência computacional e experiência de uso. Não certifica resultados
de empresas reais, nem valida previsões para o mercado.

## Escopo e preservação

- Checkpoint da última versão privada preservado antes das alterações.
- 20 empresas fictícias em 10 setores; 1.420 registros financeiros de 71 meses
  (jan/2021–nov/2026). Dezembro de 2026 está fora da base, não é zero.
- Os dados financeiros originais, o histórico de 2021–2026 e as evidências de
  modelos existentes foram preservados. Arquivos CSV históricos e métricas de
  modelo comparados diretamente ao checkpoint, sem alteração.
- Dimensão territorial adicionada como hipótese de rateio reproduzível,
  independente das finanças: 27 UFs, cinco macrorregiões, 138 pesos de empresas,
  9.798 alocações empresa–período–UF. Os contornos são Natural Earth, domínio público.
  A mesma alocação é aplicada à receita e ao resultado; não representa
  matriz, filial, participação de mercado nem rentabilidade estadual real.
- 60 cenários de recuperação e 240 projeções experimentais mensais de 2027;
  histórico, projeções e sensibilidades são mantidos separados.
- O pipeline recomputa os indicadores a partir do SQLite e gera o snapshot
  estático para execução offline. As evidências de modelagem e dados limpos
  validados foram reaproveitados via checkpoints; a execução completa de
  integração com cache levou 5,69 s neste ambiente (não é promessa de desempenho).

## Identidade e experiência executiva

A imagem de referência fornecida serviu para orientar a estrutura visual,
não como fonte de dados; nenhuma interface ou valores ilustrativos foram
copiados. A paleta aplica fundo #0B1120, painéis #151F30, bordas #26374B,
receita #38BDF8, lucro #10B981, prejuízo #F87171, atenção #FBBF24,
projeções #A78BFA. A grade executiva em 1920×1080 exibe quatro KPIs
com sparklines, tendência, waterfall, pressão de custos, mapa e simulador
rápido no primeiro viewport. O menu recolhível dá acesso a 13 módulos.
A legenda sintética permanece visível.

A auditoria encontrou excesso de altura e KPI de prejuízo quebrando no
primeiro layout Full HD. A compactação corrigiu a distribuição sem reduzir
precisão monetária. A verificação final repetiu a leitura de nove elementos
acima da dobra, sem rolagem; não foi feito teste de compreensão cronometrado
com participantes reais. Desktop adicional 1280×720, tablet 768×1024
e celular 390×844 foram exercitados sem overflow horizontal ou KPI cortada.

## Verificações efetivamente realizadas

| Grupo | Resultado |
|---|---|
| Pytest | 73 testes e 82 subtestes aprovados; duas advertências não fatais de dependências, zero falhas |
| JavaScript / Node | 6 testes de sazonalidade e 23 verificações de cenários JSON, aprovados |
| Chromium offline | 44 verificações aprovadas, zero falhas/erros JS |
| Chromium SQLite local | 45 verificações aprovadas, zero falhas/erros JS |
| Semântica dos KPIs e DRE nas 20 empresas | 240 conferências de valor, cor e status; 10 perdas e 10 lucros mensais; zero discrepância |
| SQLite: fórmulas independentes | 21 × 1.420 = 29.820 valores; diferenças absolutas máximas de zero nas fórmulas e 29.820 valores também confrontados com o payload |
| SQL: territorial | 1.420 chaves empresa–período × 2 valores (receita/resultado) = 2.840 reconciliações |
| SQL: evidências de ML | 6.080 linhas de avaliação conciliadas com o histórico; 48 valores MAE/RMSE/MAE normalizado em 16 grupos, recalculados |
| CSV de histórico | 126.380 campos (1.420 × 89) conciliados com SQLite somente leitura, zero divergências |
| Paridade de simulação | 60 × 15 = 900 valores JS × Python; erro monetário máximo R$ 0 e erro máximo de margem < 5 × 10⁻¹³ |
| GIF e PNG | Captura real: 1920×1080, 174 quadros, 14,5 s, 12 fps, 3.864.786 bytes, verificado com FFprobe e inspeção de quadros |

Os fluxos de navegador incluem todos os **13 módulos**, seleção empresa/setor/período,
restauração, legenda principal, 10 alternâncias de legendas de série única,
legenda territorial agrupada, tooltip, zoom por arraste e redefinição dos eixos,
exportação PNG/CSV, ranking em oito ordenações, mapa filtrado de UF/region,
heatmap de 213 valores e três ausências de dez/2026, navegação teclado/toque,
importação de CSV correto e rejeição de erro/duplicidade, importação/exportação
de JSON e rejeição de cinco arquivos incompatíveis, simulador rápido e avançado
sincronizados com o período selecionado, e comparação de projeções.

O teste do backend SQLite inicialmente tentou interagir com um gráfico
enquanto a atualização assíncrona da consulta substituía o DOM. A automação
foi corrigida para aguardar a consulta correspondente à chave exata de
empresa/período e a conclusão dos gráficos Plotly antes de interagir,
sem relaxar a verificação do tooltip. A bateria local foi repetida.

O navegador offline bloqueou origens externas, validando a independência de
CDNs e serviços de mapas. No backend, verificou modo SQLite, API e exportação
de recorte. A publicação e a verificação pública são etapas separadas, fora
desta bateria local; o endereço público deve ser validado independentemente.

## Interpretação e limitações

A Vértice Lojas fictícia registra em novembro/2026 receita de R$ 2.191.147,47,
prejuízo de R$ 410.572,93 e margem −18,7%. O cenário moderado gera melhoria
mensal de R$ 207.766,24 mas ainda resulta em prejuízo de R$ 202.806,69.
O ponto de equilíbrio é de EBITDA, não lucro líquido/caixa zero.
Investimentos iniciais são separados do custo recorrente; uma redução
simulada dos juros não implica redução automática da dívida principal.

O Ridge foi selecionado em janelas temporais de desenvolvimento para receita
e lucro, comparado com referências ingênuas e Random Forest.
No holdout previamente reservado (jan–nov/2026; 220 observações por alvo),
o MAE foi R$ 137.478,56 para receita e R$ 109.310,70 para lucro.
As coberturas empíricas observadas (91,4% e 83,2%) não são garantias
de cobertura futura. A faixa é exploratória, calculada em resíduos
sintéticos; o modelo não representa mercado real.

Google Colab: notebook estruturalmente válido, execução efetiva do pipeline
em Python local (não em sessão Colab). Planilhas XLSX/CSV e estrutura
documentada para Power BI; não há arquivo PBIX nativo. Backend é local
e de leitura; a entrega HTML não depende de Python ativo.
O importador CSV verifica o recorte conhecido, não adiciona registros; JSON
de cenários restaura parâmetros locais e não modifica o histórico.

## Evidências reproduzíveis

- [pytest_result.txt](pytest_result.txt), [test_sazonalidade_result.txt](test_sazonalidade_result.txt),
  [test_scenario_io_result.txt](test_scenario_io_result.txt)
- [browser_qa.json](browser_qa.json), [backend_qa.json](backend_qa.json),
  [semantic_colors_qa.json](semantic_colors_qa.json), [zoom_qa.json](zoom_qa.json)
- [sqlite_qa.json](sqlite_qa.json), [import_validation.json](import_validation.json)
- [responsive_qa_notes.md](responsive_qa_notes.md), [demo_metadata.json](demo_metadata.json)
- [Metodologia territorial](territorial.md), [Modelos](models.md), [Finanças](finance.md)

SHA-256 do HTML final testado:
`e0de0a23a91ce61fd329dc5a80801400c84efb739d911cf9a94fc5dc3bf9b1ea`.

## Verificação do GitHub Pages

Em 25/12/2026, o site público respondeu HTTP 200 em uma sessão sem autenticação. A verificação adicional registrou **7/7 grupos aprovados**, sem erros JavaScript: HTML idêntico aos bytes testados, filtros, gráficos (inclusive 27 UFs), legenda, CSV, simuladores, responsividade móvel e imagens públicas. A capa e o GIF foram recuperados por HTTPS e decodificados no navegador. [Evidência da sessão pública](public_pages_qa.json).

Endereço: https://callout84.github.io/Corporate-Turnaround-Intelligence/
