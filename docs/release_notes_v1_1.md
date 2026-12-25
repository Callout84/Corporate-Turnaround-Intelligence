# Corporate Turnaround Intelligence v1.1.0

> Registro histórico da versão privada anterior; não descreve o primeiro lançamento público.

**Dados sintéticos — simulação educacional.** Atualização de apresentação, experiência e sensibilidade; versão privada, sem publicação.

## Novo

- Paleta definitiva: fundo `#0B1120`, superfícies `#151F30`, contorno `#26374B`, receita `#38BDF8`, lucro `#10B981`, prejuízo `#F87171`, atenção `#FBBF24`, projeções `#A78BFA`.
- Navegação lateral com expansão/recolhimento em desktop e drawer para tablet e celular, mantendo acesso aos 12 módulos.
- Heatmap mensal de receita líquida, lucro líquido e margem líquida, baseado no recorte histórico. Dezembro/2026 permanece ausente (não é zero).
- Indicadores adicionais no simulador para margens, custos e ponto de equilíbrio operacional antes de depreciação/juros. Gap positivo indica falta de receita líquida sob as hipóteses; gap negativo indica folga. Não representa garantia de lucro líquido ou solvência.
- Importação/validação local de CSV sintético para conferência, sem inclusão de fatos ao SQLite e sem alterar a base histórica.
- Arquivo JSON local de cenário (13 parâmetros e metadados de empresa/base) para salvar e recuperar premissas; rejeição de formato incompatível e valores fora dos limites, sem persistência dos dados históricos.
- Checkpoint `--reuse-models`, que somente reutiliza resultados quando verifica configuração, métricas, arquivos de código e evidências. `--reuse-data` segue disponível.

## Preservado

O piloto contém as mesmas 20 empresas fictícias, 10 setores, 71 competências (1.420 registros mensais), 60 cenários de sensibilidade e 240 projeções 2027. A série encerra em novembro/2026. As hipóteses da versão 1.0, o SQLite, os CSVs e os cálculos financeiros e estatísticos permanecem rastreáveis. A versão 1.1 foi preparada em cópia separada, sem alterações aos projetos anteriores.

## Evidências

Consulte o [relatório de validação](validation_report.md), [QA estático](browser_qa.json), [QA SQLite](backend_qa.json), [metadados do GIF](demo_metadata.json) e [metodologia financeira](finance.md) para as verificações efetivamente executadas. As validações computacionais não substituem avaliação com dados reais ou auditoria contábil.
