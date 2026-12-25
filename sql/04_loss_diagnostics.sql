-- Ranking de pior margem no recorte. Subconsulta: empresas que tiveram ao
-- menos um mês de prejuízo. Comparação descritiva, sem inferência causal.
SELECT company_id, company_name, sector, SUM(net_revenue) AS net_revenue,
       SUM(net_profit) AS net_profit, SUM(net_profit)/NULLIF(SUM(net_revenue),0) AS net_margin,
       SUM(CASE WHEN net_profit<0 THEN 1 ELSE 0 END) AS loss_months,
       SUM(cogs)/NULLIF(SUM(net_revenue),0) AS cogs_share,
       SUM(opex)/NULLIF(SUM(net_revenue),0) AS opex_share
FROM v_financial
WHERE period BETWEEN :start AND :end AND company_id IN (
    SELECT DISTINCT company_id FROM v_financial WHERE period BETWEEN :start AND :end AND net_profit<0
)
GROUP BY company_id, company_name, sector
ORDER BY net_margin, company_id;
