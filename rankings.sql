SELECT term, sum(freq) AS uses, count(*) AS texts
FROM terms WHERE series=?
GROUP BY term ORDER BY uses DESC, term LIMIT 12
