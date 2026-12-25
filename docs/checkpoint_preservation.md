# Preservação e rastreabilidade — v1.1

> Nota de lançamento: este documento registra a etapa privada anterior. Na primeira versão pública, uma dimensão de alocação territorial inteiramente sintética foi adicionada separadamente; os dados históricos originais continuam intocados.

## Escopo

A versão 1.1 evolui a apresentação e o simulador de recuperação sem substituir a base histórica da v1.0. Toda a base é sintética, destinada exclusivamente à simulação educacional; não apresenta empresas, dados de mercado nem localizações reais.

O trabalho ocorre em cópia separada da versão anterior. A comparação inicial foi realizada com leitura dos arquivos, sem executar geração de dados na v1.0. O gerador `src/data_engineering.py`, o checkpoint `data/data_checkpoint.json` e os oito arquivos brutos/tratados apresentaram igualdade byte a byte antes da integração da v1.1.

## Base de referência

- Semente: 42; SHA-256 do gerador: `ccfb6c0db84d00fa7f6131a252ca8647f38d46ff85cc4a0407c6c04087de7a36`.
- 20 empresas, 10 setores, 71 meses por empresa, 1.420 registros tratados.
- Janeiro de 2021 a novembro de 2026. **2026 contém 11 meses; dezembro não existe no histórico.** Projeções e cenários de 2027 não são registros históricos.
- 1.432 registros brutos (12 duplicidades deliberadas).
- Nenhum valor ausente ou chave duplicada remanescente na série tratada; 10 células originalmente faltantes e demais defeitos recuperados com extrato sintético de contingência, sem imputar zero.
- As colunas do cadastro são `company_id`, `company_name`, `sector` e `size`. **Não há UF, município, coordenadas ou qualquer dimensão geográfica. Não é válido apresentar um mapa ou inventar distribuição territorial.**
- Ausência de um valor analítico por denominador inválido ou dado não aplicável significa indisponível, nunca zero. Taxas em frações 0–1, contas monetárias em reais nominais sintéticos. Separar fluxos e saldos de fim do mês.

### Digests canônicos da v1.0 (seed 42)

Os hashes abaixo são SHA-256 dos bytes do arquivo, normalizando apenas finais de linha CRLF para LF no teste portátil. Na auditoria inicial os próprios bytes das cópias também eram idênticos.

| Caminho relativo a data/ | SHA-256 |
|---|---|
| raw/companies.csv | cc24cac3715f143cc498f07d787d0181548b273820cce8dfc58f9131ed2116d9 |
| raw/monthly_raw.csv | c4c7b92aab95c0e824588c650f320b48dfa4c925ed0911550bc7e2484532475a |
| raw/recovery_extract.csv | 74dd85bb5d020b95d4be73a0c10aa4c3e956154987033210b2e6c4e087b9a1d3 |
| treated/audit.csv | 7d5c03e2f857e7ac955d7da3bd37c66bda3770d9f41d389800b69e8f419a1a0f |
| treated/companies.csv | cc24cac3715f143cc498f07d787d0181548b273820cce8dfc58f9131ed2116d9 |
| treated/monthly.csv | 049da725282c638e565e59cef525aacac42373b00f8a051d5a89bcec809fc4c4 |
| treated/quality_report.json | 97e85ded5c2b11cba2dc8b0eb1852ac6b0b7653dc5fe4195821428ba8bd8e433 |
| treated/transformation_log.csv | 0c7d897c6448e9232a4d38ecca97bd994213278c9fb75d3500d2b2c969a3525d |

## Regressão

Executar da raiz do projeto:

    python -m unittest discover -s tests -p test_preservation.py -v

Os cinco testes conferem coerência da semente, digests da base distribuída, cobertura e identidade contábil, qualidade/auditoria e ausência de dimensão geográfica. Os digests fixos aplicam-se exclusivamente à seed 42. Após geração deliberada com outra semente, esse teste específico é ignorado (skip) e os demais continuam ativos; isso não compara uma base diferente como se fosse a referência. O teste não altera nem regenera os dados.

Para atualizar a interface e as exportações derivadas da mesma base, usar `python run.py --seed 42 --reuse-data` e verificar no manifesto se o estágio de engenharia foi reutilizado. O reaproveitamento usa a assinatura da semente, SHA-256 do código gerador e hashes tratados; a auditoria acima acrescenta a verificação dos arquivos brutos e de rastreabilidade. Recriações deliberadas da base em outro ambiente podem produzir diferenças de serialização; os testes de preservação se destinam à cópia distribuída, não a garantir identidade binária universal entre versões de dependências.

As projeções, relatórios e a apresentação podem ser recalculados em v1.1 sem modificar a fonte histórica, e cenários de intervenção novos devem permanecer separados da série original.

## Resultado após reaproveitamento da base (seed 42)

Na execução de preparação da v1.1 com `--reuse-data --prepare-only`, foi registrado `engenharia.reused = true`. Comparação direta dos arquivos contra a v1.0:

- Oito arquivos brutos/tratados: **idênticos byte a byte**.
- Cadastro, auditoria e série analítica mensal (1.420 registros): **idênticos byte a byte**.
- Exportações dos modelos (previsões, validação, diagnósticos, evidências, calibração, Monte Carlo e explicabilidade): **idênticas byte a byte**, inclusive séries de 2027.
- Os 60 cenários originais preservaram exatamente todos os 31 campos anteriores, com a inclusão de 12 novos campos de diagnóstico e simulação. Nenhuma coluna anterior foi removida.
- Cinco testes de preservação novamente executados e aprovados após a preparação.

SQLite, Excel, payload do dashboard e HTML são artefatos derivados que podem mudar legitimamente ao incorporar os novos campos e interface.
