-- Reconciliação patrimonial. A tolerância de um centavo evita falsos positivos
-- de ponto-flutuante. NULL também é sinalizado como ausência de evidência.
SELECT company_id, period, total_assets, total_liabilities, equity, balance_difference,
       CASE WHEN balance_difference IS NULL THEN 'INCOMPLETO'
            WHEN ABS(balance_difference)>.010001 THEN 'DIVERGENTE'
            ELSE 'CONCILIADO' END AS status
FROM v_financial
WHERE balance_difference IS NULL OR ABS(balance_difference)>.010001
ORDER BY period, company_id;
