-- Simulações 2027, não resultados históricos nem recomendações empresariais.
SELECT c.company_name, c.sector, s.*
FROM scenarios s JOIN companies c USING(company_id)
WHERE (:company_id IS NULL OR s.company_id=:company_id)
ORDER BY company_id, scenario;
