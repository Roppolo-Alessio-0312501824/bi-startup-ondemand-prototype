"""Pipeline ETL e creazione del Data Warehouse a stella su SQLite.

Estrae i quattro file CSV sorgente, esegue pulizia, normalizzazione e controlli
di integrità referenziale, e carica i dati nello schema a stella (star schema)
all'interno di una transazione atomica e idempotente.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sqlite3
import pandas as pd


DAY_NAMES_IT = {
    0: "Lunedì",
    1: "Martedì",
    2: "Mercoledì",
    3: "Giovedì",
    4: "Venerdì",
    5: "Sabato",
    6: "Domenica",
}

# Questo DDL definisce lo schema a stella e i vincoli del Data Warehouse SQLite.
SCHEMA_DDL = """
PRAGMA foreign_keys = ON;

-- Le tabelle vengono ricreate ad ogni esecuzione per mantenere il database idempotente.
DROP TABLE IF EXISTS Fact_Richieste;
DROP TABLE IF EXISTS Dim_Tempo;
DROP TABLE IF EXISTS Dim_Operatore;
DROP TABLE IF EXISTS Dim_Fornitore;
DROP TABLE IF EXISTS Dim_Cliente;

-- Dimensione dei clienti: conserva i dati anagrafici sintetici e la zona di appartenenza.
CREATE TABLE Dim_Cliente (
    cliente_id      INTEGER PRIMARY KEY,
    zona            TEXT NOT NULL,
    data_iscrizione TEXT NOT NULL
);

-- Dimensione dei fornitori: descrive il partner che eroga il servizio.
CREATE TABLE Dim_Fornitore (
    fornitore_id       INTEGER PRIMARY KEY,
    nome               TEXT NOT NULL,
    categoria_servizio TEXT NOT NULL,
    zona               TEXT NOT NULL
);

-- Dimensione degli operatori: descrive la risorsa che gestisce il servizio.
CREATE TABLE Dim_Operatore (
    operatore_id  INTEGER PRIMARY KEY,
    zona          TEXT NOT NULL,
    tipo_attivita TEXT NOT NULL
);

-- Dimensione temporale: contiene i dettagli di data e ora con granularità oraria.
CREATE TABLE Dim_Tempo (
    tempo_id         INTEGER PRIMARY KEY,
    data_completa    TEXT NOT NULL,
    anno             INTEGER NOT NULL,
    mese             INTEGER NOT NULL,
    giorno           INTEGER NOT NULL,
    giorno_settimana TEXT NOT NULL,
    ora              INTEGER NOT NULL,
    fascia_oraria    TEXT NOT NULL
);

-- Tabella dei fatti: collega ogni richiesta alle dimensioni e conserva le misure.
CREATE TABLE Fact_Richieste (
    richiesta_id         INTEGER PRIMARY KEY,
    cliente_id           INTEGER NOT NULL,
    fornitore_id         INTEGER NOT NULL,
    operatore_id         INTEGER NOT NULL,
    tempo_id             INTEGER NOT NULL,
    data_ora             TEXT NOT NULL,
    importo              REAL NOT NULL CHECK (importo >= 0),
    tempo_erogazione_min INTEGER NOT NULL CHECK (tempo_erogazione_min >= 0),
    stato                TEXT NOT NULL CHECK (stato IN ('Completata', 'In ritardo', 'Annullata')),
    FOREIGN KEY (cliente_id)   REFERENCES Dim_Cliente(cliente_id),
    FOREIGN KEY (fornitore_id) REFERENCES Dim_Fornitore(fornitore_id),
    FOREIGN KEY (operatore_id) REFERENCES Dim_Operatore(operatore_id),
    FOREIGN KEY (tempo_id)     REFERENCES Dim_Tempo(tempo_id)
);

-- Gli indici rendono più efficienti le analisi sulle chiavi dimensionali principali.
CREATE INDEX idx_fact_tempo ON Fact_Richieste(tempo_id);
CREATE INDEX idx_fact_fornitore ON Fact_Richieste(fornitore_id);
CREATE INDEX idx_fact_cliente ON Fact_Richieste(cliente_id);
"""


# Determina automaticamente la directory radice del progetto a partire da questo file.
def resolve_base_dir() -> Path:
    """Restituisce la directory radice del progetto."""
    current = Path(__file__).resolve().parent
    return current.parent if current.name == "src" else current


# Converte un'ora numerica in una fascia oraria comprensibile per le analisi.
def classify_time_slot(hour: int) -> str:
    """Associa l'ora del giorno alla corrispondente fascia oraria."""
    if 7 <= hour <= 10:
        return "Mattina (07-10)"
    if 11 <= hour <= 14:
        return "Pranzo (11-14)"
    if 15 <= hour <= 17:
        return "Pomeriggio (15-17)"
    if 18 <= hour <= 21:
        return "Sera (18-21)"
    return "Notte (22-06)"


# Pulisce la tabella delle richieste e verifica che tutte le chiavi esterne siano valide.
def transform_requests(
    df_req: pd.DataFrame,
    valid_clients: set[int],
    valid_suppliers: set[int],
    valid_operators: set[int],
) -> pd.DataFrame:
    """Pulisce, normalizza e verifica l'integrità referenziale delle richieste."""
    df = df_req.copy()

    # Evita che una stessa richiesta venga caricata più volte nel database.
    df = df.drop_duplicates(subset=["richiesta_id"])

    # Uniforma il testo dello stato e conserva solo i valori ammessi dal DDL.
    df["stato"] = df["stato"].astype(str).str.strip().str.capitalize()
    df = df[df["stato"].isin(["Completata", "In ritardo", "Annullata"])]

    # Trasforma le date non riconosciute in valori mancanti e le elimina.
    df["data_ora"] = pd.to_datetime(df["data_ora"], errors="coerce")
    df = df.dropna(subset=["data_ora"])

    # Conversione numerica degli identificatori della richiesta.
    for col in ["richiesta_id", "cliente_id", "fornitore_id", "operatore_id"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Conversione numerica delle misure economiche e temporali.
    df["importo"] = pd.to_numeric(df["importo"], errors="coerce")
    df["tempo_erogazione_min"] = pd.to_numeric(
        df["tempo_erogazione_min"], errors="coerce"
    )

    # Elimina le righe prive dei dati numerici indispensabili per il fatto.
    df = df.dropna(
        subset=[
            "richiesta_id",
            "cliente_id",
            "fornitore_id",
            "operatore_id",
            "importo",
            "tempo_erogazione_min",
        ]
    )

    # Trasforma gli identificatori e i minuti in numeri interi senza decimali.
    for col in [
        "richiesta_id",
        "cliente_id",
        "fornitore_id",
        "operatore_id",
        "tempo_erogazione_min",
    ]:
        df[col] = df[col].astype(int)

    # Importi e tempi negativi non sono consentiti dal modello analitico.
    df = df[(df["importo"] >= 0) & (df["tempo_erogazione_min"] >= 0)]

    # Mantiene solo le richieste riferite a dimensioni già presenti nel data warehouse.
    mask_ref = (
        df["cliente_id"].isin(valid_clients)
        & df["fornitore_id"].isin(valid_suppliers)
        & df["operatore_id"].isin(valid_operators)
    )
    df = df[mask_ref].copy()

    # Collega ogni richiesta alla dimensione temporale con granularità oraria.
    df["tempo_id"] = df["data_ora"].dt.strftime("%Y%m%d%H").astype(int)
    df["data_ora"] = df["data_ora"].dt.strftime("%Y-%m-%d %H:%M:%S")

    # Restituisce la struttura finale prevista dalla tabella Fact_Richieste.
    return df[
        [
            "richiesta_id",
            "cliente_id",
            "fornitore_id",
            "operatore_id",
            "tempo_id",
            "data_ora",
            "importo",
            "tempo_erogazione_min",
            "stato",
        ]
    ]


# Incapsula il processo ETL completo, dalle letture CSV al caricamento SQLite.
class ETLPipeline:
    """Gestisce l'intero flusso Extract, Transform, Load verso SQLite."""

    # Imposta i percorsi sorgente e destinazione usando quelli predefiniti se omessi.
    def __init__(
        self,
        csv_dir: Path | str | None = None,
        db_path: Path | str | None = None,
    ) -> None:
        base = resolve_base_dir()
        self.csv_dir = Path(csv_dir) if csv_dir else base / "data"
        self.db_path = Path(db_path) if db_path else base / "db" / "bi_startup.db"

    # Fase Extract: legge i quattro CSV e verifica che siano tutti disponibili.
    def extract(self) -> dict[str, pd.DataFrame]:
        """Legge i quattro file CSV sorgente."""
        expected_files = {
            "clienti": self.csv_dir / "clienti.csv",
            "fornitori": self.csv_dir / "fornitori.csv",
            "operatori": self.csv_dir / "operatori.csv",
            "richieste": self.csv_dir / "richieste.csv",
        }

        # Controlla tutti i percorsi prima di leggere i DataFrame.
        missing = [str(p) for p in expected_files.values() if not p.exists()]
        if missing:
            raise FileNotFoundError(
                f"File CSV mancanti: {', '.join(missing)}. "
                "Eseguire prima 'python src/generate_data.py'."
            )

        return {
            name: pd.read_csv(path, encoding="utf-8")
            for name, path in expected_files.items()
        }

    # Costruisce la dimensione temporale con una riga distinta per ogni ora osservata.
    def build_time_dimension(self, df_req: pd.DataFrame) -> pd.DataFrame:
        """Costruisce la tabella dimensionale Dim_Tempo con granularità oraria."""
        dt_series = pd.to_datetime(df_req["data_ora"])

        # Deriva tutti gli attributi temporali dalla stessa serie di date normalizzate.
        dim_time = pd.DataFrame(
            {
                "tempo_id": dt_series.dt.strftime("%Y%m%d%H").astype(int),
                "data_completa": dt_series.dt.strftime("%Y-%m-%d"),
                "anno": dt_series.dt.year.astype(int),
                "mese": dt_series.dt.month.astype(int),
                "giorno": dt_series.dt.day.astype(int),
                "giorno_settimana": dt_series.dt.weekday.map(DAY_NAMES_IT),
                "ora": dt_series.dt.hour.astype(int),
                "fascia_oraria": dt_series.dt.hour.map(classify_time_slot),
            }
        )

        # Una sola riga per ora: richieste della stessa ora condividono il tempo_id.
        return dim_time.drop_duplicates(subset=["tempo_id"]).sort_values("tempo_id")

    # Fase Transform: pulisce tutte le dimensioni e verifica le richieste verso di esse.
    def transform(self, raw_data: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
        """Pulisce, uniforma e valida dimensioni e tabella dei fatti."""
        # Trasformazione della dimensione clienti.
        df_c = raw_data["clienti"].copy().drop_duplicates(subset=["cliente_id"])
        df_c["cliente_id"] = pd.to_numeric(df_c["cliente_id"], errors="coerce")
        df_c["zona"] = df_c["zona"].astype(str).str.strip().str.title()
        df_c["data_iscrizione"] = pd.to_datetime(
            df_c["data_iscrizione"], errors="coerce"
        ).dt.strftime("%Y-%m-%d")
        df_c = df_c.dropna(subset=["cliente_id", "zona", "data_iscrizione"])
        df_c["cliente_id"] = df_c["cliente_id"].astype(int)

        # Trasformazione della dimensione fornitori.
        df_f = raw_data["fornitori"].copy().drop_duplicates(subset=["fornitore_id"])
        df_f["fornitore_id"] = pd.to_numeric(df_f["fornitore_id"], errors="coerce")
        df_f["nome"] = df_f["nome"].astype(str).str.strip()
        df_f["categoria_servizio"] = df_f["categoria_servizio"].astype(str).str.strip()
        df_f["zona"] = df_f["zona"].astype(str).str.strip().str.title()
        df_f = df_f.dropna(subset=["fornitore_id", "nome", "categoria_servizio", "zona"])
        df_f["fornitore_id"] = df_f["fornitore_id"].astype(int)

        # Trasformazione della dimensione operatori.
        df_o = raw_data["operatori"].copy().drop_duplicates(subset=["operatore_id"])
        df_o["operatore_id"] = pd.to_numeric(df_o["operatore_id"], errors="coerce")
        df_o["zona"] = df_o["zona"].astype(str).str.strip().str.title()
        df_o["tipo_attivita"] = df_o["tipo_attivita"].astype(str).str.strip()
        df_o = df_o.dropna(subset=["operatore_id", "zona", "tipo_attivita"])
        df_o["operatore_id"] = df_o["operatore_id"].astype(int)

        # Trasformazione dei fatti usando solo identificatori presenti nelle dimensioni.
        df_r = transform_requests(
            raw_data["richieste"],
            valid_clients=set(df_c["cliente_id"]),
            valid_suppliers=set(df_f["fornitore_id"]),
            valid_operators=set(df_o["operatore_id"]),
        )

        # Costruisce la dimensione tempo dalle sole richieste sopravvissute ai controlli.
        df_t = self.build_time_dimension(df_r)

        # Organizza i dati nel formato finale da inserire nelle rispettive tabelle.
        return {
            "Dim_Cliente": df_c[["cliente_id", "zona", "data_iscrizione"]],
            "Dim_Fornitore": df_f[["fornitore_id", "nome", "categoria_servizio", "zona"]],
            "Dim_Operatore": df_o[["operatore_id", "zona", "tipo_attivita"]],
            "Dim_Tempo": df_t,
            "Fact_Richieste": df_r,
        }

    # Fase Load: ricrea lo schema e inserisce i dati in una transazione atomica.
    def load(self, clean_data: dict[str, pd.DataFrame]) -> None:
        """Inizializza lo schema a stella e carica i dati in transazione atomica."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        try:
            # Attiva i vincoli referenziali prima della ricostruzione e del caricamento.
            conn.execute("PRAGMA foreign_keys = ON;")

            # Ricrea tutte le tabelle, eliminando il contenuto del database precedente.
            conn.executescript(SCHEMA_DDL)

            # Il blocco seguente carica dimensioni e fatti nello stesso commit logico.
            with conn:
                # Le dimensioni vengono inserite prima dei fatti per rispettare le chiavi esterne.
                for table_name in [
                    "Dim_Cliente",
                    "Dim_Fornitore",
                    "Dim_Operatore",
                    "Dim_Tempo",
                    "Fact_Richieste",
                ]:
                    clean_data[table_name].to_sql(
                        table_name, conn, if_exists="append", index=False
                    )
        finally:
            conn.close()

    # Coordina Extract, Transform e Load e produce il riepilogo finale.
    def run(self) -> dict[str, int]:
        """Esegue l'intera pipeline ETL e restituisce il riepilogo dei caricamenti."""
        # 1. Extract: acquisisce i dati grezzi dai quattro CSV.
        raw_data = self.extract()

        # 2. Transform: produce dimensioni e fatti validi e normalizzati.
        clean_data = self.transform(raw_data)

        # 3. Load: ricrea lo schema e scrive i dati trasformati.
        self.load(clean_data)

        # Calcola il numero delle richieste eliminate durante la trasformazione.
        discarded_req = len(raw_data["richieste"]) - len(clean_data["Fact_Richieste"])

        # Raggruppa i conteggi finali delle tabelle in un unico riepilogo.
        summary = {table: len(df) for table, df in clean_data.items()}
        summary["richieste_scartate"] = discarded_req

        print(
            f"[OK] Pipeline ETL completata su '{self.db_path}':\n"
            f"  - Dim_Cliente    : {summary['Dim_Cliente']} record\n"
            f"  - Dim_Fornitore  : {summary['Dim_Fornitore']} record\n"
            f"  - Dim_Operatore  : {summary['Dim_Operatore']} record\n"
            f"  - Dim_Tempo      : {summary['Dim_Tempo']} record\n"
            f"  - Fact_Richieste : {summary['Fact_Richieste']} record "
            f"(scartati: {discarded_req})"
        )
        return summary


# Punto d'ingresso da riga di comando: interpreta gli argomenti ed avvia la pipeline.
def main() -> None:
    parser = argparse.ArgumentParser(
        description="Esegue la pipeline ETL dai CSV al Data Warehouse SQLite."
    )

    # Percorsi opzionali: consentono di usare fonti o database diversi da quelli predefiniti.
    parser.add_argument("--csv-dir", type=str, default=None, help="Cartella dei CSV.")
    parser.add_argument("--db-path", type=str, default=None, help="Percorso del DB SQLite.")
    args = parser.parse_args()

    # Costruisce la pipeline con i percorsi scelti dall'utente o con i valori predefiniti.
    pipeline = ETLPipeline(csv_dir=args.csv_dir, db_path=args.db_path)
    pipeline.run()


# L'esecuzione avviene solo se questo file viene lanciato direttamente.
if __name__ == "__main__":
    main()
