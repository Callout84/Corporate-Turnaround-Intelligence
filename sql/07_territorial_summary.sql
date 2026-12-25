-- Synthetic financial allocation by fictitious operating footprint, NOT actual
-- state revenue or profitability. Integer weight_bps sum to 10000 per company.
-- No geographic variation in within-company margin is inferred: the same
-- fixed allocation weights apply to revenue and profit. Use only company-period
-- grain when joining back to financial facts to avoid multiplying originals.
SELECT uf, region, COUNT(DISTINCT company_id) AS companies, COUNT(DISTINCT period) AS months,
       SUM(net_revenue) AS net_revenue, SUM(net_profit) AS net_profit,
       SUM(net_profit)/NULLIF(SUM(net_revenue),0) AS net_margin
FROM v_territorial_monthly
WHERE (:company_id IS NULL OR company_id=:company_id)
  AND (:sector IS NULL OR sector=:sector)
  AND period BETWEEN :start AND :end
GROUP BY uf, region
ORDER BY net_revenue DESC,uf;
