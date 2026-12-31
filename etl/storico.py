"""Storico e registro delle esecuzioni nel database."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from etl.db import apri_db
from etl.tempo import adesso

TABELLE_STORICO: dict[str, tuple[str, ...]] = {
    "parametro": ("nome", "valore", "descrizione", "riferimento"),
    "pun": ("data", "valore_eur_mwh", "serie"),
    "etl_run": (
        "id",
        "inizio",
        "fine",
        "esito",
        "sorgente",
        "sha256",
        "n_offerte",
        "percorsi_sconosciuti",
        "note",
    ),
}


def copia_storico(conn: sqlite3.Connection, percorso_db: Path) -> None:
    """Porta nel DB nuovo `parametro`, `pun` ed `etl_run` dal DB in uso.

    Con una seconda connessione in sola lettura: `ATTACH` + `DETACH` si
    bloccherebbe sulla transazione di lettura ancora aperta.
    """
    if not percorso_db.is_file():
        return
    with sqlite3.connect(f"file:{percorso_db}?mode=ro", uri=True) as vecchio:
        for tabella, colonne in TABELLE_STORICO.items():
            elenco = ", ".join(colonne)
            segnaposto = ", ".join("?" for _ in colonne)
            righe = [tuple(riga) for riga in vecchio.execute(f"SELECT {elenco} FROM {tabella}")]
            conn.executemany(
                f"INSERT OR IGNORE INTO {tabella} ({elenco}) VALUES ({segnaposto})", righe
            )


def offerte_in_uso(percorso_db: Path) -> int | None:
    """Quante offerte ha il DB in uso (None se non esiste o non è leggibile)."""
    if not percorso_db.is_file():
        return None
    try:
        with sqlite3.connect(f"file:{percorso_db}?mode=ro", uri=True) as conn:
            return int(conn.execute("SELECT count(*) FROM offerta").fetchone()[0])
    except sqlite3.Error:
        return None


def registra(
    conn: sqlite3.Connection,
    *,
    inizio: str,
    esito: str,
    sorgente: str,
    sha256: str | None,
    n_offerte: int,
    percorsi: int,
    note: list[str],
) -> int:
    cursore = conn.execute(
        "INSERT INTO etl_run (inizio, fine, esito, sorgente, sha256, n_offerte,"
        " percorsi_sconosciuti, note) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (inizio, adesso(), esito, sorgente[:200], sha256, n_offerte, percorsi, "; ".join(note)),
    )
    assert cursore.lastrowid is not None
    return cursore.lastrowid


def registra_errore_in_uso(
    percorso_db: Path,
    *,
    inizio: str,
    sorgente: str,
    sha256: str | None,
    codice: str,
    note: list[str],
) -> None:
    """Annota l'errore nel DB in uso, se c'è. Non deve far fallire l'esito."""
    if not percorso_db.is_file():
        return
    try:
        with apri_db(percorso_db) as conn:
            conn.execute(
                "INSERT INTO etl_run (inizio, fine, esito, sorgente, sha256, note)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (inizio, adesso(), "errore", sorgente[:200], sha256, "; ".join([codice, *note])),
            )
    except sqlite3.Error:
        return


def ultimo_run(db: str | Path, *, esito: str | None = None) -> dict[str, object] | None:
    """L'ultima riga di `etl_run` del DB indicato, se il DB esiste."""
    percorso = Path(db)
    if not percorso.is_file():
        return None
    with sqlite3.connect(f"file:{percorso}?mode=ro", uri=True) as conn:
        conn.row_factory = sqlite3.Row
        if esito is None:
            riga = conn.execute("SELECT * FROM etl_run ORDER BY id DESC LIMIT 1").fetchone()
        else:
            riga = conn.execute(
                "SELECT * FROM etl_run WHERE esito = ? ORDER BY id DESC LIMIT 1", (esito,)
            ).fetchone()
    return dict(riga) if riga is not None else None
