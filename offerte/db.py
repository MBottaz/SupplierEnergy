"""Accesso in sola lettura al database delle offerte.

Un solo punto di apertura: URI SQLite `mode=ro` più `PRAGMA query_only=ON`.
Nessuna scrittura, migrazione o creazione automatica: se il file non c'è, non è
leggibile o non è un database SQLite valido, si solleva `DatabaseNonDisponibile`
senza toccarlo.

Questo modulo non conosce MCP: la logica di protocollo sta in `offerte.mcp`.
"""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote

from offerte.errori import DatabaseNonDisponibile

_MESSAGGIO_NON_DISPONIBILE = "il database delle offerte non è disponibile in sola lettura"

#: Tempo massimo di una singola query: oltre, SQLite viene interrotta.
TIMEOUT_QUERY_SECONDI = 2.0


def _uri_ro(percorso: Path) -> str:
    """URI SQLite di sola lettura, con il percorso codificato per l'URI."""
    return f"file:{quote(str(percorso), safe='/')}?mode=ro"


@contextmanager
def apri_db(
    percorso: str | Path, *, timeout_secondi: float = TIMEOUT_QUERY_SECONDI
) -> Iterator[sqlite3.Connection]:
    """Apre il database in sola lettura e lo chiude sempre.

    Il controllo di esistenza anticipa l'errore SQLite per non far trapelare
    percorsi locali nel messaggio; una lettura minima di `sqlite_master`
    verifica che il file sia davvero un database.
    """
    file_db = Path(percorso)
    try:
        esiste = file_db.is_file()
    except OSError as exc:
        # Permessi o filesystem non leggibile: stesso errore strutturato.
        raise DatabaseNonDisponibile(_MESSAGGIO_NON_DISPONIBILE) from exc
    if not esiste:
        raise DatabaseNonDisponibile(_MESSAGGIO_NON_DISPONIBILE)

    try:
        conn = sqlite3.connect(_uri_ro(file_db.resolve()), uri=True)
    except sqlite3.Error as exc:  # pragma: no cover - dipende dai permessi
        raise DatabaseNonDisponibile(_MESSAGGIO_NON_DISPONIBILE) from exc

    scadenza = time.monotonic() + timeout_secondi

    def _oltre_timeout() -> int:
        return 1 if time.monotonic() > scadenza else 0

    try:
        conn.row_factory = sqlite3.Row
        conn.set_progress_handler(_oltre_timeout, 1000)
        conn.execute("PRAGMA query_only = ON")
        conn.execute("SELECT count(*) FROM sqlite_master").fetchone()
    except sqlite3.Error as exc:
        conn.close()
        raise DatabaseNonDisponibile(_MESSAGGIO_NON_DISPONIBILE) from exc

    try:
        yield conn
    except sqlite3.Error as exc:
        # Interruzione per timeout o altro errore SQLite durante la query:
        # errore strutturato, mai stack trace all'agente.
        raise DatabaseNonDisponibile(_MESSAGGIO_NON_DISPONIBILE) from exc
    finally:
        conn.close()
