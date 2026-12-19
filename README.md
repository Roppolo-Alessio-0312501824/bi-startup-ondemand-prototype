<p align="center">
  <img src="img/bi_startup_logo.png" alt="Logo BI Startup On-Demand" width="420">
</p>

# Prototipo di Business Intelligence – Startup Servizi On-Demand

Prototipo di **Business Intelligence (BI)** sviluppato nell'ambito del Project Work della Laurea Triennale in Informatica per le aziende digitali L-31. Il progetto riproduce il processo di gestione e analisi dei dati di una startup digitale di servizi on-demand, utilizzando un’architettura semplice, trasparente e riproducibile. Comprende la generazione di dati sintetici realistici, una pipeline ETL, un Data Warehouse SQLite basato su star schema e una dashboard interattiva sviluppata con Streamlit e Plotly..

## Struttura del Repository

```text
bi-startup-ondemand-prototype/
├── data/                   # File CSV sorgente generati (clienti, fornitori, operatori, richieste)
├── db/                     # Data Warehouse SQLite (bi_startup.db)
├── img/                    # Logo del progetto
│   └── bi_startup_logo.png
├── sql/
│   ├── schema.sql          # DDL dello schema a stella SQLite
│   └── kpi_queries.sql     # Query SQL analitiche di verifica per DB Browser for SQLite
├── src/
│   ├── generate_data.py    # Generatore dati sintetici realistici (senza dati personali)
│   ├── etl_pipeline.py     # Pipeline ETL e creazione schema a stella su SQLite
│   ├── queries.py          # Interrogazioni SQL analitiche parametrizzate per i KPI
│   └── app.py              # Dashboard interattiva Streamlit + Plotly
├── requirements.txt        # Dipendenze Python
├── .gitignore
└── README.md               # Documentazione e istruzioni di installazione
```

## Prerequisiti

- **Python 3.11** o superiore
- `pip` e modulo standard `venv`

## Installazione e Avvio Rapido (meno di 5 minuti)

1. **Clonare il repository (o estrarre l'archivio ZIP)**
   ```bash
   git clone https://github.com/Roppolo-Alessio-0312501824/bi-startup-ondemand-prototype.git
   cd bi-startup-ondemand-prototype
   ```

2. **Creare e attivare l'ambiente virtuale Python**
   ```bash
   python -m venv venv
   ```
   - Su **macOS / Linux**:
     ```bash
     source venv/bin/activate
     ```
   - Su **Windows (PowerShell)**:
     ```powershell
     .\venv\Scripts\Activate.ps1
     ```

3. **Installare le dipendenze**
   ```bash
   pip install -r requirements.txt
   ```

4. **Generare i dataset CSV sintetici ed eseguire la pipeline ETL**
   ```bash
   python src/generate_data.py
   python src/etl_pipeline.py
   ```

5. **Avviare la dashboard interattiva**
   ```bash
   streamlit run src/app.py
   ```
   La dashboard si aprirà automaticamente nel browser all'indirizzo `http://localhost:8501`.

## Parametri Configurabili del Generatore

Lo script `src/generate_data.py` supporta parametri opzionali da riga di comando (volumetrie ammesse tra 300 e 600 record per entità):

```bash
python src/generate_data.py --seed 42 --clients 380 --suppliers 320 --operators 340 --requests 600
```

## Architettura del Data Warehouse (Star Schema)

Il database `db/bi_startup.db` implementa uno schema a stella con integrità referenziale attiva (`PRAGMA foreign_keys = ON`):
- **Tabella dei Fatti:** `Fact_Richieste` (richieste di servizio con importo, tempo di erogazione e stato).
- **Tabelle Dimensionali:** `Dim_Cliente`, `Dim_Fornitore`, `Dim_Operatore`, `Dim_Tempo` (granularità oraria).

## Indicatori Chiave (KPI) e Funzionalità della Dashboard

- **KPI in evidenza:** Richieste totali, Incassi complessivi (€), Tempo medio di erogazione (min), Clienti attivi e Tasso di fidelizzazione (*retention* %).
- **Grafici interattivi:** Andamento temporale delle richieste, Classifica Top 5 Fornitori per incassi, Distribuzione per zona geografica, Ripartizione per categoria di servizio e analisi per fascia oraria/stato.
- **Filtri dinamici:** Intervallo temporale, area geografica e categoria di servizio.

## Nota Metodologica e Privacy

Tutti i dataset sono generati artificialmente a fini accademici e non contengono alcun dato personale reale. Porzioni del codice sorgente sono state redatte con il supporto di strumenti di Intelligenza Artificiale generativa sotto costante supervisione umana critica, verifica architetturale e test funzionali.

