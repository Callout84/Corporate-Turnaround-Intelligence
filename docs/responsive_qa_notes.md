# Auditoria de responsividade — v1.0 pública (25/12/2026)

Na primeira revisão executiva desta versão, o topo e os cartões ocupavam altura
excessiva: em 1920×1080 o documento chegava a 1.427 px e a KPI de prejuízo
quebrava a linha. O painel inferior e o resultado do simulador ficavam abaixo
da área visível, contrariando o objetivo de leitura executiva rápida.

A correção compactou filtros, espaços e gráficos, aumentou a área disponível
para o número da KPI, e preservou fontes legíveis, margens e conteúdo.
Em Full HD, sem rolagem inicial, são visíveis as quatro KPIs com sparklines,
os dois gráficos centrais, pressão de custos, mapa e resultado do simulador
rápido. O conteúdo complementar abaixo da grade permanece acessível por
rolagem. Isso é inspeção visual, não um teste cronometrado com usuários reais.

A execução final no Chromium headless verificou 1920×1080, 1280×720,
768×1024 (tablet) e 390×844 (celular); largura do viewport e do documento
foram iguais e não houve recorte dos valores KPI nos fluxos testados.
Tablet e mobile passaram pelas interações de menu, teclas Enter/Escape,
retorno de foco, toque e seleção de aba. O desktop validou recolhimento,
expansão, legendas, arraste de zoom, filtros, exportações e simuladores.

As evidências incluem PNG de desktop, tablet e mobile em `assets/`;
as dimensões e verificações estão nos relatórios
[browser_qa.json](browser_qa.json), [backend_qa.json](backend_qa.json)
e [semantic_colors_qa.json](semantic_colors_qa.json).
