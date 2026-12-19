"""Livello di accesso ai dati e interrogazioni SQL analitiche per i KPI.

Incapsula tutte le query SQL parametrizzate verso il Data Warehouse SQLite
a supporto della dashboard Streamlit e delle verifiche di riconciliazione.
"""

from __future__ import annotations

from pathlib import Path
import sqlite3
from typing import Any
import pandas as pd


def resolve_base_dir() -> Path:
    """Restituisce la directory radice del progetto."""
    current = Path(__file__).resolve().parent
    return current.parent if current.name == "src" else current


class AnalyticsRepository:
    """Esegue interrogazioni SQL analitiche parametrizzate su SQLite."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        base = resolve_base_dir()
        self.db_path = Path(db_path) if db_path else base / "db" / "bi_startup.db"

    def db_exists(self) -> bool:
        """Verifica l'esistenza del file del Data Warehouse SQLite."""
        return self.db_path.exists() and self.db_path.is_file()

    def _connect(self) -> sqlite3.Connection:
        if not self.db_exists():
            raise FileNotFoundError(
                f"Database SQLite non trovato in '{self.db_path}'. "
                "Eseguire prima 'python src/etl_pipeline.py'."
            )
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _build_where_clause(
        self, filters: dict[str, Any]
    ) -> tuple[str, dict[str, Any]]:
        """Costruisce in modo sicuro la clausola WHERE parametrizzata."""
        conditions = ["1 = 1"]
        params: dict[str, Any] = {}

        if filters.get("data_inizio") and filters.get("data_fine"):
            conditions.append("t.data_completa BETWEEN :data_inizio AND :data_fine")
            params["data_inizio"] = str(filters["data_inizio"])
            params["data_fine"] = str(filters["data_fine"])

        zone_filter = filters.get("zone")
        if isinstance(zone_filter, str) and zone_filter != "Tutte":
            conditions.append("s.zona = :zona")
            params["zona"] = zone_filter
        elif isinstance(zone_filter, (list, tuple)):
            if len(zone_filter) == 0:
                conditions.append("1 = 0")
            elif "Tutte" not in zone_filter:
                placeholders = []
                for idx, val in enumerate(zone_filter):
                    key = f"zona_{idx}"
                    placeholders.append(f":{key}")
                    params[key] = val
                conditions.append(f"s.zona IN ({', '.join(placeholders)})")

        cat_filter = filters.get("categorie")
        if isinstance(cat_filter, str) and cat_filter != "Tutte":
            conditions.append("s.categoria_servizio = :categoria")
            params["categoria"] = cat_filter
        elif isinstance(cat_filter, (list, tuple)):
            if len(cat_filter) == 0:
                conditions.append("1 = 0")
            elif "Tutte" not in cat_filter:
                placeholders = []
                for idx, val in enumerate(cat_filter):
                    key = f"cat_{idx}"
                    placeholders.append(f":{key}")
                    params[key] = val
                conditions.append(
                    f"s.categoria_servizio IN ({', '.join(placeholders)})"
                )

        return " AND ".join(conditions), params

    def get_filter_options(self) -> dict[str, Any]:
        """Restituisce l'intervallo di date, le zone e le categorie disponibili."""
        with self._connect() as conn:
            date_row = conn.execute(
                "SELECT MIN(data_completa), MAX(data_completa) FROM Dim_Tempo"
            ).fetchone()
            zones = [
                r[0]
                for r in conn.execute(
                    "SELECT DISTINCT zona FROM Dim_Fornitore ORDER BY zona"
                ).fetchall()
            ]
            categories = [
                r[0]
                for r in conn.execute(
                    "SELECT DISTINCT categoria_servizio FROM Dim_Fornitore "
                    "ORDER BY categoria_servizio"
                ).fetchall()
            ]

        return {
            "min_date": date_row[0],
            "max_date": date_row[1],
            "zones": zones,
            "categories": categories,
        }

    def get_kpi_summary(self, filters: dict[str, Any]) -> dict[str, Any]:
        """Calcola i KPI principali, incluso il tasso di fidelizzazione (retention)."""
        where_sql, params = self._build_where_clause(filters)
        query = f"""
        WITH RichiesteFiltrate AS (
            SELECT
                f.richiesta_id,
                f.cliente_id,
                f.importo,
                f.tempo_erogazione_min,
                f.stato
            FROM Fact_Richieste f
            JOIN Dim_Tempo t     ON f.tempo_id = t.tempo_id
            JOIN Dim_Fornitore s ON f.fornitore_id = s.fornitore_id
            WHERE {where_sql}
        ),
        ClientiRicorrenti AS (
            SELECT cliente_id
            FROM RichiesteFiltrate
            WHERE stato != 'Annullata'
            GROUP BY cliente_id
            HAVING COUNT(richiesta_id) >= 2
        )
        SELECT
            COUNT(richiesta_id) AS totale_richieste,
            COALESCE(
                ROUND(SUM(CASE WHEN stato != 'Annullata' THEN importo ELSE 0 END), 2),
                0.0
            ) AS incassi_totali,
            COALESCE(
                ROUND(AVG(CASE WHEN stato != 'Annullata' THEN tempo_erogazione_min END), 1),
                0.0
            ) AS tempo_medio_min,
            COUNT(DISTINCT CASE WHEN stato != 'Annullata' THEN cliente_id END) AS clienti_attivi,
            COALESCE(
                ROUND(
                    100.0 * (SELECT COUNT(*) FROM ClientiRicorrenti) /
                    NULLIF(COUNT(DISTINCT CASE WHEN stato != 'Annullata' THEN cliente_id END), 0),
                    1
                ),
                0.0
            ) AS tasso_fidelizzazione_pct,
            COALESCE(
                ROUND(
                    100.0 * SUM(CASE WHEN stato = 'In ritardo' THEN 1 ELSE 0 END) /
                    NULLIF(COUNT(richiesta_id), 0),
                    1
                ),
                0.0
            ) AS tasso_ritardi_pct,
            COALESCE(
                ROUND(
                    100.0 * SUM(CASE WHEN stato = 'Annullata' THEN 1 ELSE 0 END) /
                    NULLIF(COUNT(richiesta_id), 0),
                    1
                ),
                0.0
            ) AS tasso_annullamenti_pct
        FROM RichiesteFiltrate;
        """
        with self._connect() as conn:
            df = pd.read_sql_query(query, conn, params=params)
        return df.iloc[0].to_dict()

    def get_time_series(self, filters: dict[str, Any]) -> pd.DataFrame:
        """Restituisce l'andamento temporale giornaliero delle richieste."""
        where_sql, params = self._build_where_clause(filters)
        query = f"""
        SELECT
            t.data_completa AS data,
            COUNT(f.richiesta_id) AS richieste,
            ROUND(SUM(CASE WHEN f.stato != 'Annullata' THEN f.importo ELSE 0 END), 2) AS incassi
        FROM Fact_Richieste f
        JOIN Dim_Tempo t     ON f.tempo_id = t.tempo_id
        JOIN Dim_Fornitore s ON f.fornitore_id = s.fornitore_id
        WHERE {where_sql}
        GROUP BY t.data_completa
        ORDER BY t.data_completa;
        """
        with self._connect() as conn:
            return pd.read_sql_query(query, conn, params=params)

    def get_top_suppliers(
        self, filters: dict[str, Any], limit: int = 5
    ) -> pd.DataFrame:
        """Restituisce la classifica dei primi N fornitori per incassi generati."""
        where_sql, params = self._build_where_clause(filters)
        params["limit_n"] = int(limit)
        query = f"""
        SELECT
            s.nome AS fornitore,
            s.categoria_servizio,
            s.zona,
            COUNT(f.richiesta_id) AS richieste_evase,
            ROUND(SUM(f.importo), 2) AS incassi_totali,
            ROUND(AVG(f.tempo_erogazione_min), 1) AS tempo_medio_min
        FROM Fact_Richieste f
        JOIN Dim_Fornitore s ON f.fornitore_id = s.fornitore_id
        JOIN Dim_Tempo t     ON f.tempo_id = t.tempo_id
        WHERE f.stato != 'Annullata'
          AND {where_sql}
        GROUP BY s.fornitore_id, s.nome, s.categoria_servizio, s.zona
        ORDER BY incassi_totali DESC
        LIMIT :limit_n;
        """
        with self._connect() as conn:
            return pd.read_sql_query(query, conn, params=params)

    def get_zone_distribution(self, filters: dict[str, Any]) -> pd.DataFrame:
        """Restituisce la distribuzione di richieste, incassi e tempi medi per zona."""
        where_sql, params = self._build_where_clause(filters)
        query = f"""
        SELECT
            s.zona,
            COUNT(f.richiesta_id) AS richieste,
            ROUND(SUM(CASE WHEN f.stato != 'Annullata' THEN f.importo ELSE 0 END), 2) AS incassi,
            ROUND(AVG(CASE WHEN f.stato != 'Annullata' THEN f.tempo_erogazione_min END), 1) AS tempo_medio_min
        FROM Fact_Richieste f
        JOIN Dim_Fornitore s ON f.fornitore_id = s.fornitore_id
        JOIN Dim_Tempo t     ON f.tempo_id = t.tempo_id
        WHERE {where_sql}
        GROUP BY s.zona
        ORDER BY richieste DESC;
        """
        with self._connect() as conn:
            return pd.read_sql_query(query, conn, params=params)

    def get_category_distribution(self, filters: dict[str, Any]) -> pd.DataFrame:
        """Restituisce la ripartizione di richieste e incassi per categoria di servizio."""
        where_sql, params = self._build_where_clause(filters)
        query = f"""
        SELECT
            s.categoria_servizio AS categoria,
            COUNT(f.richiesta_id) AS richieste,
            ROUND(SUM(CASE WHEN f.stato != 'Annullata' THEN f.importo ELSE 0 END), 2) AS incassi
        FROM Fact_Richieste f
        JOIN Dim_Fornitore s ON f.fornitore_id = s.fornitore_id
        JOIN Dim_Tempo t     ON f.tempo_id = t.tempo_id
        WHERE {where_sql}
        GROUP BY s.categoria_servizio
        ORDER BY richieste DESC;
        """
        with self._connect() as conn:
            return pd.read_sql_query(query, conn, params=params)

    def get_time_slot_status(self, filters: dict[str, Any]) -> pd.DataFrame:
        """Restituisce la distribuzione delle richieste per fascia oraria e stato."""
        where_sql, params = self._build_where_clause(filters)
        query = f"""
        SELECT
            t.fascia_oraria,
            f.stato,
            COUNT(f.richiesta_id) AS richieste
        FROM Fact_Richieste f
        JOIN Dim_Tempo t     ON f.tempo_id = t.tempo_id
        JOIN Dim_Fornitore s ON f.fornitore_id = s.fornitore_id
        WHERE {where_sql}
        GROUP BY t.fascia_oraria, f.stato
        ORDER BY t.fascia_oraria;
        """
        with self._connect() as conn:
            return pd.read_sql_query(query, conn, params=params)
