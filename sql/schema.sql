-- Schema a stella (Star Schema) del Data Warehouse SQLite
PRAGMA foreign_keys = ON;

-- Dim_Cliente contiene i dati descrittivi dei clienti.
-- Usa cliente_id come chiave primaria e attribuisce ogni cliente a una zona.
CREATE TABLE IF NOT EXISTS Dim_Cliente (
    cliente_id      INTEGER PRIMARY KEY,
    zona            TEXT NOT NULL,
    data_iscrizione TEXT NOT NULL
);

-- Dim_Fornitore contiene i fornitori partner della startup.
-- nome identifica il fornitore, mentre categoria_servizio e zona ne descrivono il profilo.
CREATE TABLE IF NOT EXISTS Dim_Fornitore (
    fornitore_id       INTEGER PRIMARY KEY,
    nome               TEXT NOT NULL,
    categoria_servizio TEXT NOT NULL,
    zona               TEXT NOT NULL
);

-- Dim_Operatore contiene gli operatori che gestiscono le richieste di servizio.
-- tipo_attivita distingue le mansioni e zona indica l'area operativa.
CREATE TABLE IF NOT EXISTS Dim_Operatore (
    operatore_id  INTEGER PRIMARY KEY,
    zona          TEXT NOT NULL,
    tipo_attivita TEXT NOT NULL
);

-- Dim_Tempo descrive il momento di ogni richiesta con granularita oraria.
-- Derivando le informazioni da tempo_id, supporta analisi per data, calendario e fascia oraria.
CREATE TABLE IF NOT EXISTS Dim_Tempo (
    tempo_id         INTEGER PRIMARY KEY,
    data_completa    TEXT NOT NULL,
    anno             INTEGER NOT NULL,
    mese             INTEGER NOT NULL,
    giorno           INTEGER NOT NULL,
    giorno_settimana TEXT NOT NULL,
    ora              INTEGER NOT NULL,
    fascia_oraria    TEXT NOT NULL
);

-- Fact_Richieste è la tabella centrale dello schema a stella.
-- Una riga rappresenta una richiesta e collega cliente, fornitore, operatore e tempo.
-- Le misure importo e tempo_erogazione_min e lo stato descrivono il risultato della richiesta.
CREATE TABLE IF NOT EXISTS Fact_Richieste (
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

-- Migliora le prestazioni delle analisi filtrate per periodo temporale.
CREATE INDEX IF NOT EXISTS idx_fact_tempo ON Fact_Richieste(tempo_id);

-- Migliora le prestazioni delle analisi aggregate o filtrate per fornitore.
CREATE INDEX IF NOT EXISTS idx_fact_fornitore ON Fact_Richieste(fornitore_id);

-- Migliora le prestazioni delle analisi aggregate o filtrate per cliente.
CREATE INDEX IF NOT EXISTS idx_fact_cliente ON Fact_Richieste(cliente_id);
