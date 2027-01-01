"""Percorsi e impostazioni runtime dell'ETL.

I default sono quelli previsti per i container. In sviluppo si possono usare
sempre le opzioni CLI oppure sovrascriverli con le variabili d'ambiente; le
opzioni CLI hanno precedenza sulle variabili.
"""

from __future__ import annotations

import os
from pathlib import Path

VARIABILE_DB = "OFFERTE_DB"
VARIABILE_RAW_DIR = "OFFERTE_RAW_DIR"
VARIABILE_PARAMETRI = "OFFERTE_PARAMETRI"
VARIABILE_FORNITORI = "OFFERTE_FORNITORI"
VARIABILE_STATO_FILE = "OFFERTE_STATO_FILE"

NOME_DB_DEFAULT = Path("/var/lib/offerte/db/offerte.db")
NOME_RAW_DEFAULT = Path("/var/lib/offerte/raw")


def _percorso_env(nome: str, default: Path) -> Path:
    valore = os.environ.get(nome)
    return Path(valore) if valore else default


def percorso_db_da_ambiente() -> Path:
    """Restituisce il database attivo configurato dall'ambiente."""
    return _percorso_env(VARIABILE_DB, NOME_DB_DEFAULT)


def percorso_raw_da_ambiente() -> Path:
    """Restituisce la radice dei raw configurata dall'ambiente."""
    return _percorso_env(VARIABILE_RAW_DIR, NOME_RAW_DEFAULT)


def percorso_parametri_da_ambiente() -> Path | None:
    """Restituisce il CSV parametri, se configurato dall'ambiente."""
    valore = os.environ.get(VARIABILE_PARAMETRI)
    return Path(valore) if valore else None


def percorso_fornitori_da_ambiente() -> Path | None:
    """Restituisce l'export ARERA dei venditori, se configurato dall'ambiente."""
    valore = os.environ.get(VARIABILE_FORNITORI)
    return Path(valore) if valore else None


def percorso_stato_da_ambiente(percorso_db: Path) -> Path:
    """Restituisce il file dello snippet di stato, accanto al DB se non impostato."""
    valore = os.environ.get(VARIABILE_STATO_FILE)
    return Path(valore) if valore else percorso_db.with_name("stato.txt")
