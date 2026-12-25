# Corporate Turnaround Intelligence · v1.0

![Capa do projeto](assets/cover.png)

**Inteligência empresarial para diagnóstico financeiro e recuperação de negócios fictícios.**

> **Dados sintéticos — Simulação educacional.** Empresas, operações e resultados são fictícios. Nenhum indicador representa uma empresa real. As projeções não são previsões de mercado nem recomendações de investimento, crédito ou gestão.

[**Abrir dashboard interativo**](https://callout84.github.io/Corporate-Turnaround-Intelligence/) · [Metodologia e qualidade](#metodologia-e-qualidade) · [Reproduzir o projeto](#reproduzir-o-projeto)

![Demonstração real do dashboard](assets/demo.gif)

## O problema

Como identificar uma empresa em dificuldade, entender a pressão de custos e comparar o impacto potencial de intervenções? O projeto reúne engenharia de dados, análise financeira, BI, estatística e modelagem experimental em uma aplicação interativa.

| Universo sintético | Escopo |
|---|---:|
| Empresas fictícias | 20 |
| Setores econômicos brasileiros simulados | 10 |
| Histórico | Jan/2021–Nov/2026 |
| Registros empresa × mês | 1.420 |
| Cenários de recuperação de referência | 60 |
| Projeções mensais experimentais para 2027 | 240 |
| UFs de referência cartográfica | 27 |
| Alocações territoriais empresa × UF × mês | 9.798 |

A geração utiliza semente 42. Dezembro de 2026 está indisponível, não zerado. A dimensão territorial usa alocações fictícias reproduzíveis por UF; não representa presença empresarial real nem participação econômica observada no Brasil. As mesmas participações fixas rateiam receitas e resultado (não inferem diferenças reais de margem por UF). Geometria: [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/), domínio público.

## O dashboard

- **Visão executiva:** receita, despesas/encargos líquidos, lucro ou prejuízo, margem, tendências e pontos de atenção.
- **Finanças e eficiência:** formação do resultado (waterfall), composição de custos, sazonalidade, rentabilidade, estoques, endividamento e benchmarking.
- **Regiões:** distribuição simulada de receitas e resultado por UF/região, com filtros sincronizados.
- **Recuperação:** 13 premissas ajustáveis, cenários conservador, moderado e otimista, impacto, investimento, margem e ponto de equilíbrio EBITDA.
- **Projeções e governança:** modelos experimentais para 2027, limites empíricos, validação temporal, rastreabilidade, exportações e avisos.

A interface dark usa cores semânticas consistentes, navegação recolhível, Plotly e layout responsivo, com foco na leitura executiva em Full HD. A versão estática incorpora os dados consultados do SQLite durante a construção e pode ser aberta offline, sem CDN ou servidor Python. O modo backend local utiliza SQLite em leitura.

## Exemplo de interpretação

Em novembro de 2026, a Vértice Lojas (fictícia) apresenta receita líquida de R$ 2,19 milhões, prejuízo de R$ 410,57 mil e margem de −18,7%. A produção/mercadorias é o maior fator de excesso proporcional de custo em relação ao comparável setorial.

O cenário moderado de referência estima melhora de R$ 207,77 mil mensais, mas a empresa ainda teria prejuízo de R$ 202,81 mil. A recuperação não é garantida. A sensibilidade inclui custo recorrente e investimento inicial.

## Tecnologias e arquitetura

Python · Pandas · NumPy · SQL · SQLite · Google Colab · Scikit-learn · Plotly · Excel · estrutura Power BI · HTML5 · CSS3 · JavaScript · Pytest.

`Geração sintética → tratamento auditável → SQLite → análise financeira e modelos → snapshots analíticos → HTML/Excel/CSV`

| Arquivo ou pasta | Papel |
|---|---|
| [index.html](index.html) | Dashboard estático |
| [Notebook Colab](Corporate_Turnaround_Intelligence_Colab.ipynb) | Reprodução e exploração |
| [run.py](run.py), [src/](src/) | Pipeline, finanças e modelos |
| [data/cti.sqlite](data/cti.sqlite) | Base relacional central |
| [sql/](sql/) | Consultas SQL documentadas |
| [data/](data/) | Dados brutos, tratados, analíticos e Excel |
| [frontend/](frontend/), [backend.py](backend.py) | Fontes e API local |
| [tests/](tests/), [scripts/](scripts/) | Testes, auditoria e automação |
| [docs/](docs/) | Metodologia, dicionário e evidências |
| [assets/](assets/) | Capa, GIF e screenshots |

## Reproduzir o projeto

Extraia o ZIP completo ou clone o repositório. Abra `index.html` para utilizar diretamente o dashboard. Para reconstruir o projeto com Python 3.10+:

```bash
python -m pip install -r requirements.txt
python run.py --seed 42 --reuse-data --reuse-models
python -m pytest -q
```

Para recalcular integralmente, execute `python run.py --seed 42`. Os checkpoints verificam a semente, código e evidências para reutilizar dados e modelos, sem alterar a origem sintética.

Modo local conectado ao SQLite:

```bash
python backend.py
```

Abra `http://127.0.0.1:8000/`. O servidor é local e de leitura, não infraestrutura de produção. O notebook Colab contém instruções para disponibilizar o ZIP e executar o pipeline. A planilha Excel e os CSVs seguem a modelagem documentada de integração com Power BI (não há arquivo PBIX nesta entrega).

## Metodologia e qualidade

- [Engenharia de dados](docs/data_engineering.md) e [dicionário](docs/data_dictionary.md).
- [Metodologia financeira](docs/finance.md) e [metodologia territorial](docs/territorial.md).
- [Modelos e validação temporal](docs/models.md).
- [Importação, exportação e Power BI](docs/importacao_integracao.md).
- [Relatório de validação da versão](docs/validation_report.md) e [verificação pública do GitHub Pages](docs/public_pages_qa.json).

A margem do período é lucro dividido por receita, não a média das margens mensais. O ponto de equilíbrio EBITDA não significa lucro líquido zero nem equilíbrio de caixa. O diagnóstico não estabelece causalidade. Os intervalos exploratórios e as métricas obtidas na base artificial não validam desempenho futuro de empresas reais.

## Autor e transparência sobre IA

**Hewerson Francelino**, estudante iniciante de Data Science na Alura, em transição de carreira, ainda sem ensino superior e com intenção de ingressar futuramente na faculdade.

Idealizei o projeto e defini seus objetivos e requisitos. Utilizei inteligência artificial para auxiliar na automatização, desenvolvimento, tratamento de dados, análises, revisão de código, testes e documentação. Este trabalho documenta minha evolução profissional e uso responsável da IA; não representa domínio profissional de todas as tecnologias utilizadas.
