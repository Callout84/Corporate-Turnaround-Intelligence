-- Série financeira mensal (BRL nominais, simulados). :company_id pode ser NULL.
SELECT company_id, company_name, sector, period,
       net_revenue, gross_profit, ebitda, ebit, net_profit,
       gross_margin, operating_margin, net_margin
FROM v_financial
WHERE (:company_id IS NULL OR company_id = :company_id)
  AND period BETWEEN :start AND :end
ORDER BY company_id, period;
