# Projeções estatísticas e aprendizado de máquina

**Dados sintéticos — simulação educacional.** As previsões não são demonstrações de
desempenho em mercado real, metas, recomendações financeiras ou probabilidades de insolvência.

## Recorte e método

Cada empresa tem uma série mensal de janeiro de 2021 a novembro de 2026 (dezembro
de 2026 ainda não integra a base). Projetamos diretamente **janeiro a dezembro de 2027**,
horizontes 2–13 meses a partir do corte de novembro de 2026. Receita líquida e lucro
líquido são modelados separadamente, em reais nominais.

Candidatos fixados antes da avaliação:

* Último valor observado (referência ingênua).
* Sazonal ingênuo (último valor conhecido para o mesmo mês do calendário, sem acessar o futuro).
* Regressão Ridge (tendência linear e componentes sazonais anuais e semestrais; alfa 0,1).
* Random Forest (45 árvores, profundidade máxima 5, folha mínima de 3 pontos; data
  como única família de preditores). Florestas não extrapolam tendências com naturalidade;
  são uma comparação experimental, não a opção presumidamente superior.

Cada modelo é ajustado por empresa e variável. Nenhum modelo lê valores financeiros futuros.
Não usamos covariáveis que só seriam conhecidas após o corte. Receita projetada é limitada
a zero no piso; lucro pode ser negativo.

## Validação temporal e escolha

| Etapa | Dados disponíveis até | Alvos |
|---|---|---|
| Desenvolvimento 1 | nov/2022 | jan–dez/2023 |
| Desenvolvimento 2 | nov/2023 | jan–dez/2024 |
| Calibração da faixa empírica | nov/2024 | jan–dez/2025 |
| Teste independente (holdout) | nov/2025 | jan–nov/2026 |
| Ajuste final para projeção | nov/2026 | jan–dez/2027 |

Para cada variável, escolhemos o modelo com menor erro absoluto médio normalizado
nas duas janelas de desenvolvimento, com preferência por simplicidade em empates.
A escala de normalização é a média absoluta da receita líquida dos últimos 12 meses
do treino (piso de R$ 1). Isso evita dar peso excessivo às empresas grandes ou dividir
por lucros próximos de zero. Menor erro é melhor. MAE e RMSE agregados estão em reais;
MAE normalizado é uma razão, não MAPE. Cada modelo recebe o teste independente sem
participar da escolha. O holdout tem 11 alvos em vez de 12: dezembro de 2026 está fora da base.

Na etapa de calibração, coletamos resíduos assinados normalizados pela mesma escala.
Os percentis 10 e 90 definem uma **faixa empírica histórica** em torno do ponto previsto,
estendida se necessário para conter o ponto central e com piso zero para receita.
A cobertura observada no holdout é informada somente para os modelos selecionados.
Não é intervalo de confiança, garantia de cobertura futura, nem intervalo contábil
coerente de balanço; os dois alvos são independentes. Não somar limites de empresas
como se fossem intervalo probabilístico agregado.

O pipeline guarda previsão e valor simulado de cada avaliação em
`model_backtest_detail.csv`, métricas em `model_validation.csv`, faixas normalizadas
em `model_band_calibration.csv` e projeções em `forecasts.csv`.

## Explicabilidade (ajuste final)

`model_explainability.csv` identifica empresa, alvo, modelo, atributo, valor, unidade
e interpretação. Na Ridge, o coeficiente de `time_years` representa a mudança
anual aditiva estimada mantendo constantes as funções sazonais; os coeficientes
seno e cosseno anuais/semestrais descrevem padrões periódicos (não efeitos por mês
isoladamente). O intercepto é matemático; não é o faturamento inicial observado.
Para Random Forest eventualmente selecionado, reportamos a importância por
redução de impureza, sem interpretação causal. Modelos ingênuos explicam a
referência histórica diretamente. **Nenhum coeficiente relaciona decisão
administrativa e resultado**: os únicos preditores são funções do calendário.

## Monte Carlo exploratório — ano de 2027

O arquivo `monte_carlo_2027.csv` reúne 2.000 trajetórias anuais por empresa.
Para cada trimestre, sorteamos com reposição uma empresa do conjunto de calibração
de 2025 e mantemos juntos os três resíduos mensais normalizados de receita e lucro.
Isso preserva a dependência observada dentro do trimestre e entre os dois alvos,
mas pressupõe resíduos intercambiáveis entre empresas e independência entre os
trimestres sorteados. Reescalamos com a receita recente da empresa destinatária,
somamos à trajetória mensal pontual e impomos receita não negativa.
Reportamos pontos anuais, percentis 10/50/90 e a fração dos sorteios cujo lucro anual
ficou abaixo de zero. Essa fração descreve apenas o procedimento de reamostragem;
**não é probabilidade de prejuízo real**. Com apenas 20 empresas fictícias e uma
janela de calibração, a diversidade dos erros é limitada. Os percentis anuais
não são a soma das faixas mensais e não são intervalos de confiança.

## Diagnóstico descritivo

Isolation Forest separado por empresa em margem líquida, proporção de custos +
despesas e variação mensal da receita sinaliza aproximadamente 5% dos meses mais
atípicos. Valor maior de anomaly_score indica maior atipicidade; valor acima de zero
sinaliza revisão. Este limite é uma convenção do modelo e **não indica fraude nem falha
de limpeza de dados**. O cálculo é retrospectivo, sobre toda a amostra histórica, e não
é usado pela previsão.

K-Means compara 2–4 grupos quando viável e escolhe maior silhouette (coeficiente de
separação, maior melhor); grupos de empresas usam média da margem líquida, média de
custos/despesas sobre receita e volatilidade de crescimento mensal nos últimos 12
meses. Grupos ordenados pela média de margem não são ratings de crédito. Campo
`risk_profile` descreve apenas o sinal da margem média recente. Ambos os diagnósticos
são exploratórios, ajustados na amostra sintética, e não têm rótulos de falência.
Para o primeiro mês, crescimento fica ausente na exportação; mediana é imputada
apenas dentro do ajuste exploratório.

## Limitações

* As 20 empresas são fictícias; as séries compartilham premissas do gerador, ignorando
  choques reais, inflação futura, legislação e particularidades empresariais.
* Apenas duas origens de desenvolvimento, uma de calibração e uma de teste:
  desempenho histórico e cobertura não bastam para garantir generalização.
* Não há relações causais identificadas nem validação externa.
* Não usamos XGBoost ou redes neurais por falta de benefício demonstrado para uma
  amostra pequena. O simulador de recuperação apresenta sensibilidade por cenário;
  projeções estatísticas e intervenções hipotéticas são módulos distintos.
