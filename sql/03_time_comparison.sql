-- Crescimentos mensais/anual por mês calendário, sem confundir meses faltantes.
-- Acumulado desde :start; cálculo usa fatos anteriores à seleção.
WITH trend AS (
 SELECT f.company_id, f.period, f.net_revenue, f.net_profit,
        (f.net_revenue-prev.net_revenue)/NULLIF(prev.net_revenue,0) AS mom_growth,
        (f.net_revenue-year_ago.net_revenue)/NULLIF(year_ago.net_revenue,0) AS yoy_growth
 FROM v_financial f
 LEFT JOIN v_financial prev ON prev.company_id=f.company_id
      AND prev.period=strftime('%Y-%m',f.period||'-01','-1 month')
 LEFT JOIN v_financial year_ago ON year_ago.company_id=f.company_id
      AND year_ago.period=strftime('%Y-%m',f.period||'-01','-1 year')
)
SELECT *, SUM(net_profit) OVER (PARTITION BY company_id ORDER BY period
          ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cumulative_profit_selected
FROM trend WHERE company_id=:company_id AND period BETWEEN :start AND :end
ORDER BY period;
