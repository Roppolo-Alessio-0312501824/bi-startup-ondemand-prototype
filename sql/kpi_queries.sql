-- Interrogazioni SQL analitiche di riferimento per verifica in DB Browser for SQLite

-- 1. KPI Globali e Tasso di Fidelizzazione (Retention)
-- Calcola richieste totali, incassi, durata media, clienti attivi e percentuale
-- di clienti con almeno due richieste non annullate.
WITH ClientiRicorrenti AS (
    SELECT cliente_id
    FROM Fact_Richieste
    WHERE stato != 'Annullata'
    GROUP BY cliente_id
    HAVING COUNT(richiesta_id) >= 2
)
SELECT
    COUNT(richiesta_id) AS totale_richieste,
    ROUND(SUM(CASE WHEN stato != 'Annullata' THEN importo ELSE 0 END), 2) AS incassi_totali,
    ROUND(AVG(CASE WHEN stato != 'Annullata' THEN tempo_erogazione_min END), 1) AS tempo_medio_min,
    COUNT(DISTINCT CASE WHEN stato != 'Annullata' THEN cliente_id END) AS clienti_attivi,
    ROUND(
        100.0 * (SELECT COUNT(*) FROM ClientiRicorrenti) /
        NULLIF(COUNT(DISTINCT CASE WHEN stato != 'Annullata' THEN cliente_id END), 0),
        1
    ) AS tasso_fidelizzazione_pct
FROM Fact_Richieste;

-- 2. Classifica Top 5 Fornitori per incassi
-- Individua i cinque fornitori con maggiori incassi dalle richieste valide,
-- mostrando anche richieste evase e tempo medio di erogazione.
SELECT
    s.nome AS fornitore,
    s.categoria_servizio,
    s.zona,
    COUNT(f.richiesta_id) AS richieste_evase,
    ROUND(SUM(f.importo), 2) AS incassi_totali,
    ROUND(AVG(f.tempo_erogazione_min), 1) AS tempo_medio_min
FROM Fact_Richieste f
JOIN Dim_Fornitore s ON f.fornitore_id = s.fornitore_id
WHERE f.stato != 'Annullata'
GROUP BY s.fornitore_id, s.nome, s.categoria_servizio, s.zona
ORDER BY incassi_totali DESC
LIMIT 5;

-- 3. Distribuzione per zona geografica
-- Aggrega richieste, incassi e tempo medio per area geografica del fornitore,
-- ordinando le zone dal maggior numero di richieste.
SELECT
    s.zona,
    COUNT(f.richiesta_id) AS richieste,
    ROUND(SUM(CASE WHEN f.stato != 'Annullata' THEN f.importo ELSE 0 END), 2) AS incassi,
    ROUND(AVG(CASE WHEN f.stato != 'Annullata' THEN f.tempo_erogazione_min END), 1) AS tempo_medio_min
FROM Fact_Richieste f
JOIN Dim_Fornitore s ON f.fornitore_id = s.fornitore_id
GROUP BY s.zona
ORDER BY richieste DESC;

-- 4. Ripartizione per categoria di servizio
-- Mostra il numero di richieste e gli incassi aggregati per categoria di servizio,
-- ordinando le categorie dalla più richiesta alla meno richiesta.
SELECT
    s.categoria_servizio AS categoria,
    COUNT(f.richiesta_id) AS richieste,
    ROUND(SUM(CASE WHEN f.stato != 'Annullata' THEN f.importo ELSE 0 END), 2) AS incassi
FROM Fact_Richieste f
JOIN Dim_Fornitore s ON f.fornitore_id = s.fornitore_id
GROUP BY s.categoria_servizio
ORDER BY richieste DESC;
