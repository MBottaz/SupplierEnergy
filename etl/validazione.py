"""Validazioni prima dello swap atomico del database."""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from pathlib import Path

from etl.caricamento import EsitoCaricamento
from etl.parametri import carica_parametri, parametri_obbligatori_mancanti
from etl.pun import serie_mensile
from etl.tempo import oggi

#: Oltre questa soglia (frazione della esecuzione precedente) lo swap è bloccato.
FRAZIONE_MINIMA_OFFERTE = 0.5

#: Il PUN più vecchio di così produce solo un avviso.
GIORNI_PUN_RECENTE = 7


class Blocco(ValueError):
    """Un controllo di validazione non è passato: il DB nuovo non si usa."""

    def __init__(self, codice: str, note: list[str]) -> None:
        super().__init__(codice)
        self.codice = codice
        self.note = note


def carica_o_controlla_parametri(
    conn: sqlite3.Connection, parametri: str | Path | None, note: list[str]
) -> tuple[tuple[str, ...], int]:
    """Carica il CSV dei parametri (se c'è) e dice quali obbligatori mancano."""
    if parametri is None:
        mancanti = parametri_mancanti(conn)
        if mancanti:
            note.append("nessun CSV dei parametri fornito: assenti " + ", ".join(mancanti))
        return mancanti, 0
    esito = carica_parametri(conn, parametri)
    return esito.mancanti, esito.n_parametri


def validazioni(
    conn: sqlite3.Connection,
    *,
    caricate: EsitoCaricamento,
    mancanti: tuple[str, ...],
    parametri_forniti: bool,
    precedenti: int | None,
    note: list[str],
) -> None:
    if caricate.n_offerte == 0:
        raise Blocco("nessuna_offerta", ["l'XML non contiene offerte con chiave"])
    if mancanti and parametri_forniti:
        raise Blocco(
            "parametri_mancanti", ["parametri obbligatori assenti: " + ", ".join(mancanti)]
        )
    if precedenti is not None and caricate.n_offerte < precedenti * FRAZIONE_MINIMA_OFFERTE:
        raise Blocco(
            "troppe_poche_offerte",
            [f"offerte caricate {caricate.n_offerte}, meno del 50% delle {precedenti} precedenti"],
        )
    controlla_integrita(conn)
    controlla_chiavi(conn)
    nota = nota_pun(conn)
    if nota is not None:
        note.append(nota)


def controlla_integrita(conn: sqlite3.Connection) -> None:
    riga = conn.execute("PRAGMA integrity_check").fetchone()
    if riga is None or riga[0] != "ok":
        raise Blocco("db_corrotto", [f"integrity_check: {riga[0] if riga else 'nessun esito'}"])


def controlla_chiavi(conn: sqlite3.Connection) -> None:
    nulle = conn.execute(
        "SELECT count(*) FROM offerta WHERE piva IS NULL OR cod_offerta IS NULL"
    ).fetchone()[0]
    if nulle:
        raise Blocco("chiavi_nulle", [f"offerte con chiave nulla: {nulle}"])
    duplicate = conn.execute(
        "SELECT count(*) FROM ("
        "  SELECT 1 FROM offerta GROUP BY piva, cod_offerta HAVING count(*) > 1"
        ")"
    ).fetchone()[0]
    if duplicate:
        raise Blocco("chiavi_duplicate", [f"chiavi duplicate: {duplicate}"])


def nota_pun(conn: sqlite3.Connection, *, giorno: str | None = None) -> str | None:
    """Avvisa se una serie del PUN è troppo vecchia. Mai un blocco.

    Le serie mensili si misurano a mese: un mese è pubblicato a mese concluso.
    """
    riferimento = date.fromisoformat(giorno or oggi())
    avvisi: list[str] = []
    for serie, ultimo in conn.execute("SELECT serie, max(data) FROM pun GROUP BY serie"):
        if not isinstance(ultimo, str):
            continue
        if date.fromisoformat(ultimo[:10]) < limite_pun(serie, riferimento):
            avvisi.append(f"PUN {serie} fermo al {ultimo[:10]} (solo avviso)")
    return "; ".join(avvisi) or None


def limite_pun(serie: str, riferimento: date) -> date:
    """Data più vecchia accettabile per la serie: sotto questa si avvisa."""
    if serie_mensile(serie):
        # primo giorno del mese precedente: il mese in corso non è concluso
        return (riferimento.replace(day=1) - timedelta(days=1)).replace(day=1)
    return riferimento - timedelta(days=GIORNI_PUN_RECENTE)


def parametri_mancanti(conn: sqlite3.Connection) -> tuple[str, ...]:
    nomi = [riga[0] for riga in conn.execute("SELECT DISTINCT nome FROM parametro")]
    return parametri_obbligatori_mancanti(nomi)
