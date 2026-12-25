-- Benchmark por setor, porte e mês. Margem agregada ponderada pela receita.
-- Um ranking compara empresas dentro do mesmo grupo e mês.
WITH benchmark AS (
  SELECT sector, size, period, COUNT(*) AS company_count,
         SUM(net_revenue) AS sector_revenue,
         SUM(net_profit)/NULLIF(SUM(net_revenue),0) AS sector_weighted_margin
  FROM v_financial WHERE period BETWEEN :start AND :end
  GROUP BY sector, size, period
), rankings AS (
  SELECT company_id, company_name, sector, size, period, net_margin,
         RANK() OVER(PARTITION BY sector,size,period ORDER BY net_margin DESC) AS rank_margin
  FROM v_financial WHERE period BETWEEN :start AND :end
)
SELECT r.*, b.company_count, b.sector_weighted_margin,
       r.net_margin-b.sector_weighted_margin AS gap_to_sector
FROM rankings r JOIN benchmark b USING(sector,size,period)
WHERE (:sector IS NULL OR r.sector=:sector)
ORDER BY period, sector, size, rank_margin, company_id;
