"""Generatore di dati sintetici per il prototipo di Business Intelligence.

Produce quattro file CSV coerenti e privi di dati personali reali:
- clienti.csv
- fornitori.csv
- operatori.csv
- richieste.csv

Le distribuzioni simulano picchi orari e infrasettimanali, ritardi operativi
e annullamenti coerenti con una startup digitale di servizi on-demand.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta
from pathlib import Path
import numpy as np
import pandas as pd


ZONES = ["Nord", "Centro", "Sud", "Isole"]
ZONE_WEIGHTS = [0.40, 0.28, 0.20, 0.12]

# Pesano la distribuzione delle categorie dei fornitori e delle relative richieste.
# Queste configurazioni rendono i dati più realistici rispetto a estrazioni uniformi.
CATEGORIES = [
    "Consegna Express",
    "Manutenzione Casa",
    "Assistenza IT",
    "Pulizie",
    "Benessere",
]
CATEGORY_WEIGHTS = [0.32, 0.24, 0.16, 0.18, 0.10]

# Collega ogni categoria di servizio alla mansione tipica dell'operatore.
CATEGORY_TO_ACTIVITY = {
    "Consegna Express": "Corriere Express",
    "Manutenzione Casa": "Tecnico Manutenzione",
    "Assistenza IT": "Tecnico Informatico",
    "Pulizie": "Addetto Pulizie",
    "Benessere": "Operatore Benessere",
}

# Definisce il prezzo minimo e massimo sintetico per ogni tipologia di servizio.
CATEGORY_PRICE_RANGE = {
    "Consegna Express": (12.0, 38.0),
    "Manutenzione Casa": (55.0, 180.0),
    "Assistenza IT": (45.0, 140.0),
    "Pulizie": (35.0, 95.0),
    "Benessere": (40.0, 110.0),
}

SUPPLIER_PREFIXES = [
    "Pronto", "Rapido", "Eco", "Smart", "Casa", "Tech",
    "Verde", "Nuova", "Italia", "Express", "Pro", "Vita",
]
SUPPLIER_SUFFIXES = [
    "Servizi", "Soluzioni", "Partner", "Point", "Hub",
    "Group", "Care", "Lab", "Network", "Plus",
]

# Determina la directory radice del progetto a partire dalla posizione dello script.
def resolve_base_dir() -> Path:
    """Restituisce la directory radice del progetto."""
    current = Path(__file__).resolve().parent
    return current.parent if current.name == "src" else current


class SyntheticDataGenerator:
    """Genera dataset sintetici coerenti per la startup on-demand."""

    # Inizializza i parametri del generatore e il seme casuale.
    def __init__(
        self,
        seed: int = 42,
        n_clients: int = 380,
        n_suppliers: int = 320,
        n_operators: int = 340,
        n_requests: int = 600,
        start_date: str = "2026-04-01",
        end_date: str = "2026-09-30",
    ) -> None:
        # Controllo dei vincoli di volumetria: la simulazione resta nel perimetro
        # previsto dal progetto e evita dataset vuoti o sproporzionatamente grandi.
        for name, val in [
            ("n_clients", n_clients),
            ("n_suppliers", n_suppliers),
            ("n_operators", n_operators),
            ("n_requests", n_requests),
        ]:
            if not (300 <= val <= 600):
                raise ValueError(
                    f"Il parametro {name}={val} deve essere compreso tra 300 e 600."
                )

        self.seed = seed
        # Il generatore NumPy con seme fissato rende la simulazione ripetibile:
        # a parita di parametri vengono generati gli stessi dati.
        self.rng = np.random.default_rng(seed)
        self.n_clients = n_clients
        self.n_suppliers = n_suppliers
        self.n_operators = n_operators
        self.n_requests = n_requests
        self.start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        self.end_dt = datetime.strptime(end_date, "%Y-%m-%d")

    # Genera i dati sintetici dell'anagrafica clienti.
    def generate_clients(self) -> pd.DataFrame:
        """Genera l'anagrafica sintetica dei clienti (senza dati personali)."""
        client_ids = np.arange(1, self.n_clients + 1)
        # La zona del cliente viene estratta con pesi territoriali predefiniti,
        # senza associare dati personali o identificativi reali.
        zones = self.rng.choice(ZONES, size=self.n_clients, p=ZONE_WEIGHTS)

        # Anticipiamo l'iscrizione rispetto al periodo osservato, cosi da simulare
        # sia clienti anziani sia clienti appena acquisiti.
        signup_start = self.start_dt - timedelta(days=180)
        signup_span = (self.end_dt - timedelta(days=30) - signup_start).days
        offsets = self.rng.integers(0, max(1, signup_span), size=self.n_clients)
        dates = [
            (signup_start + timedelta(days=int(d))).strftime("%Y-%m-%d")
            for d in offsets
        ]

        return pd.DataFrame(
            {
                "cliente_id": client_ids,
                "zona": zones,
                "data_iscrizione": dates,
            }
        )

    # Genera i dati sintetici dell'anagrafica fornitori.
    def generate_suppliers(self) -> pd.DataFrame:
        """Genera l'anagrafica sintetica dei fornitori partner."""
        supplier_ids = np.arange(1, self.n_suppliers + 1)
        # Categoria e zona sono attributi dimensionali usati dai successivi KPI
        # e dalle analisi per segmento geografico.
        categories = self.rng.choice(
            CATEGORIES, size=self.n_suppliers, p=CATEGORY_WEIGHTS
        )
        zones = self.rng.choice(ZONES, size=self.n_suppliers, p=ZONE_WEIGHTS)

        # I nomi sono costruiti combinando prefissi e suffissi fittizi:
        # il progressivo finale evita duplicazioni nella tabella dei fornitori.
        names = []
        for idx in supplier_ids:
            pref = SUPPLIER_PREFIXES[int(self.rng.integers(0, len(SUPPLIER_PREFIXES)))]
            suff = SUPPLIER_SUFFIXES[int(self.rng.integers(0, len(SUPPLIER_SUFFIXES)))]
            names.append(f"{pref}{suff} #{idx:03d}")

        return pd.DataFrame(
            {
                "fornitore_id": supplier_ids,
                "nome": names,
                "categoria_servizio": categories,
                "zona": zones,
            }
        )

    # Genera i dati sintetici dell'anagrafica operatori.
    def generate_operators(self) -> pd.DataFrame:
        """Genera l'anagrafica sintetica degli operatori sul campo."""
        operator_ids = np.arange(1, self.n_operators + 1)
        # Zona e mansione consentono di assegnare richieste realistiche
        # in base alla copertura territoriale e alla tipologia di servizio.
        zones = self.rng.choice(ZONES, size=self.n_operators, p=ZONE_WEIGHTS)
        categories = self.rng.choice(
            CATEGORIES, size=self.n_operators, p=CATEGORY_WEIGHTS
        )
        activities = [CATEGORY_TO_ACTIVITY[c] for c in categories]

        return pd.DataFrame(
            {
                "operatore_id": operator_ids,
                "zona": zones,
                "tipo_attivita": activities,
            }
        )

    # Campiona un'ora rispettando i picchi di richiesta della giornata.
    def _sample_hour(self) -> int:
        """Campiona l'ora del giorno simulando picchi 11-14 e 18-21."""
        hours = np.arange(7, 23)
        # Probabilita maggiori nelle fasce 11-14 e 18-21 simulano i picchi
        # di domanda tipici dei servizi digitali on-demand.
        weights = np.array(
            [
                0.02, 0.03, 0.04, 0.05,  # 07-10
                0.09, 0.11, 0.11, 0.08,  # 11-14 (picco pranzo)
                0.04, 0.04, 0.05,        # 15-17
                0.09, 0.10, 0.08, 0.05,  # 18-21 (picco serale)
                0.02,                    # 22
            ],
            dtype=float,
        )
        weights /= weights.sum()
        return int(self.rng.choice(hours, p=weights))

    # Campiona una data e un'ora valide per una richiesta.
    def _sample_request_datetime(self, min_dt: datetime) -> datetime:
        """Campiona una data/ora valida (>= data iscrizione) con picco gio-dom."""
        effective_start = max(self.start_dt, min_dt)
        total_days = max(1, (self.end_dt - effective_start).days + 1)
        candidate_days = [
            effective_start + timedelta(days=i) for i in range(total_days)
        ]
        # Dal giovedi alla domenica i pesi sono maggiori, simulando una maggiore
        # richiesta nei fine settimana e nei giorni immediatamente precedenti.
        day_weights = np.array(
            [1.6 if d.weekday() >= 3 else 1.0 for d in candidate_days], dtype=float
        )
        day_weights /= day_weights.sum()

        chosen_day = candidate_days[int(self.rng.choice(len(candidate_days), p=day_weights))]
        hour = self._sample_hour()
        minute = int(self.rng.integers(0, 60))
        second = int(self.rng.integers(0, 60))
        return chosen_day.replace(hour=hour, minute=minute, second=second)

    # Genera le richieste collegando clienti, fornitori e operatori.
    def generate_requests(
        self,
        df_clients: pd.DataFrame,
        df_suppliers: pd.DataFrame,
        df_operators: pd.DataFrame,
    ) -> pd.DataFrame:
        """Genera le richieste di servizio con vincoli referenziali e dinamiche reali."""
        # Distribuzione a coda lunga: pochi clienti e fornitori sono più attivi
        # degli altri, riproducendo comportamenti frequenti nelle piattaforme on-demand.
        client_ranks = np.arange(1, len(df_clients) + 1, dtype=float)
        client_probs = 1.0 / np.power(client_ranks, 0.85)
        client_probs /= client_probs.sum()

        supplier_ranks = np.arange(1, len(df_suppliers) + 1, dtype=float)
        supplier_probs = 1.0 / np.power(supplier_ranks, 1.15)
        supplier_probs /= supplier_probs.sum()

        operators_by_zone = {
            z: df_operators[df_operators["zona"] == z]["operatore_id"].to_numpy()
            for z in ZONES
        }
        all_operator_ids = df_operators["operatore_id"].to_numpy()
        records = []
        for req_id in range(1, self.n_requests + 1):
            # Ogni richiesta parte da un cliente esistente, generato nel dataset
            # precedente: in questo modo sono rispettate le chiavi referenziali.
            c_idx = int(self.rng.choice(len(df_clients), p=client_probs))
            client_row = df_clients.iloc[c_idx]
            client_id = int(client_row["cliente_id"])
            client_zone = str(client_row["zona"])
            signup_dt = datetime.strptime(str(client_row["data_iscrizione"]), "%Y-%m-%d")

            # Preferiamo prima i fornitori della stessa zona del cliente.
            # Il fallback mantiene la coerenza anche quando il campione non contiene
            # fornitori nella zona selezionata.
            same_zone_mask = (df_suppliers["zona"] == client_zone).to_numpy()
            if same_zone_mask.any():
                z_probs = supplier_probs * same_zone_mask
                z_probs /= z_probs.sum()
                s_idx = int(self.rng.choice(len(df_suppliers), p=z_probs))
            else:
                s_idx = int(self.rng.choice(len(df_suppliers), p=supplier_probs))

            supplier_row = df_suppliers.iloc[s_idx]
            supplier_id = int(supplier_row["fornitore_id"])
            category = str(supplier_row["categoria_servizio"])
            supplier_zone = str(supplier_row["zona"])

            # L'operatore viene scelto preferibilmente nella zona del fornitore,
            # simulando vincoli geografici operativi senza usare dati reali.
            zone_ops = operators_by_zone.get(supplier_zone, all_operator_ids)
            if len(zone_ops) == 0:
                zone_ops = all_operator_ids
            operator_id = int(self.rng.choice(zone_ops))

            req_dt = self._sample_request_datetime(signup_dt)
            is_peak = req_dt.hour in {11, 12, 13, 14, 18, 19, 20, 21}
            is_peripheral = supplier_zone in {"Sud", "Isole"}

            # Nei picchi e nelle zone periferiche aumentano probabilita di ritardo
            # e annullamento. Le tre probabilita vengono normalizzate dalla quota p_ok.
            p_cancel = 0.11 if is_peripheral else 0.06
            p_delay = 0.24 if is_peak else 0.07
            if is_peripheral:
                p_delay += 0.04
            p_ok = max(0.0, 1.0 - p_cancel - p_delay)

            status = str(
                self.rng.choice(
                    ["Completata", "In ritardo", "Annullata"],
                    p=[p_ok, p_delay, p_cancel],
                )
            )

            low, high = CATEGORY_PRICE_RANGE[category]
            amount = round(float(self.rng.uniform(low, high)), 2)

            # Lo stato determina il tempo di erogazione: 0 per le richieste annullate,
            # maggiore variabilita per i ritardi e tempi inferiori per le completate.
            if status == "Annullata":
                delivery_min = 0
            elif status == "In ritardo":
                base_min = 62 if is_peripheral else 52
                delivery_min = int(max(35, self.rng.normal(base_min, 12)))
            else:
                base_min = 34 if is_peripheral else 25
                delivery_min = int(max(10, self.rng.normal(base_min, 7)))

            records.append(
                {
                    "richiesta_id": req_id,
                    "cliente_id": client_id,
                    "fornitore_id": supplier_id,
                    "operatore_id": operator_id,
                    "data_ora": req_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    "importo": amount,
                    "tempo_erogazione_min": delivery_min,
                    "stato": status,
                }
            )

        return pd.DataFrame(records)

    # Genera tutti i dataset ed esporta i relativi file CSV.
    def export_csv(self, output_dir: Path | str | None = None) -> dict[str, Path]:
        """Genera tutti i dataset e li esporta in file CSV UTF-8."""
        out_path = Path(output_dir) if output_dir else resolve_base_dir() / "data"
        out_path.mkdir(parents=True, exist_ok=True)

        # Generazione ordinata delle dimensioni prima della tabella dei fatti:
        # richieste dovra contenere solamente ID esistenti nelle anagrafiche.
        df_clients = self.generate_clients()
        df_suppliers = self.generate_suppliers()
        df_operators = self.generate_operators()
        df_requests = self.generate_requests(df_clients, df_suppliers, df_operators)

        files = {
            "clienti": out_path / "clienti.csv",
            "fornitori": out_path / "fornitori.csv",
            "operatori": out_path / "operatori.csv",
            "richieste": out_path / "richieste.csv",
        }

        # index=False evita di esportare l'indice interno Pandas come colonna;
        # encoding=utf-8 preserva correttamente gli eventuali caratteri italiani.
        df_clients.to_csv(files["clienti"], index=False, encoding="utf-8")
        df_suppliers.to_csv(files["fornitori"], index=False, encoding="utf-8")
        df_operators.to_csv(files["operatori"], index=False, encoding="utf-8")
        df_requests.to_csv(files["richieste"], index=False, encoding="utf-8")

        print(
            f"[OK] Dataset sintetici generati in '{out_path}' (seed={self.seed}):\n"
            f"  - clienti.csv   : {len(df_clients)} record\n"
            f"  - fornitori.csv : {len(df_suppliers)} record\n"
            f"  - operatori.csv : {len(df_operators)} record\n"
            f"  - richieste.csv : {len(df_requests)} record"
        )
        return files

# Legge gli argomenti da riga di comando ed avvia la generazione dei dati.
def main() -> None:
    parser = argparse.ArgumentParser(
        description="Genera dataset CSV sintetici per il prototipo BI."
    )
    # Gli argomenti permettono di modificare volumetria e seme
    # mantenendo validazioni e processo di generazione centralizzati.
    parser.add_argument("--seed", type=int, default=42, help="Seme deterministico.")
    parser.add_argument("--clients", type=int, default=380, help="Numero clienti (300-600).")
    parser.add_argument("--suppliers", type=int, default=320, help="Numero fornitori (300-600).")
    parser.add_argument("--operators", type=int, default=340, help="Numero operatori (300-600).")
    parser.add_argument("--requests", type=int, default=600, help="Numero richieste (300-600).")
    parser.add_argument("--output-dir", type=str, default=None, help="Cartella di output CSV.")
    args = parser.parse_args()

    generator = SyntheticDataGenerator(
        seed=args.seed,
        n_clients=args.clients,
        n_suppliers=args.suppliers,
        n_operators=args.operators,
        n_requests=args.requests,
    )
    generator.export_csv(args.output_dir)


if __name__ == "__main__":
    main()
