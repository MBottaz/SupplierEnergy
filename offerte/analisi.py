"""Analisi aggregate delle offerte per supportare report e visualizzazioni.

Le funzioni di questo modulo restituiscono dati strutturati e JSON-serializzabili:
non espongono righe complete delle offerte e non accettano SQL dall'utente.
"""

from __future__ import annotations

import sqlite3
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from offerte.errori import InputNonValido
from offerte.ricerca import FONTE_DATO

_FUSO = ZoneInfo("Europe/Rome")
_PERCORSI_ZONA = {
    "regionale": '$."offerta/ZoneOfferta/REGIONE"',
    "provinciale": '$."offerta/ZoneOfferta/PROVINCIA"',
    "comunale": '$."offerta/ZoneOfferta/COMUNE"',
}
_LIVELLI = ("nazionale", "regionale", "provinciale", "comunale")


def _oggi() -> str:
    return datetime.now(_FUSO).date().isoformat()


def _riferimento(data_riferimento: str | None) -> str:
    valore = _oggi() if data_riferimento is None else data_riferimento
    if not isinstance(valore, str):
        raise InputNonValido("data_riferimento deve essere una data ISO (AAAA-MM-GG)")
    try:
        return date.fromisoformat(valore).isoformat()
    except ValueError as exc:
        raise InputNonValido("data_riferimento deve essere una data ISO (AAAA-MM-GG)") from exc


def _quota(numero: int, totale: int) -> float:
    return numero / totale if totale else 0.0


def distribuzione_geografica(
    conn: sqlite3.Connection,
    *,
    solo_valide: bool = True,
    data_riferimento: str | None = None,
) -> dict[str, Any]:
    """Conta le offerte per livello geografico dichiarato.

    Il livello è mutuamente esclusivo e indica la zona più specifica presente:
    un'offerta con regione e provincia è ``provinciale``; una con comune è
    sempre ``comunale``. Un'offerta senza alcun codice di zona è ``nazionale``.

    Per default sono incluse solo le offerte con ``data_fine`` nulla o non
    precedente a oggi. ``data_riferimento`` consente a report e visualizzazioni
    di riprodurre un'analisi a una data precisa; è ignorato quando
    ``solo_valide`` è falso.

    Il risultato contiene sia le categorie mutuamente esclusive, utili per un
    grafico a torta o a barre, sia la presenza dei singoli campi geografici.
    Questi ultimi possono sovrapporsi quando un'offerta dichiara più livelli.
    """
    riferimento = _riferimento(data_riferimento) if solo_valide else None
    clausola = ""
    parametri: list[object] = []
    if riferimento is not None:
        clausola = " WHERE data_fine IS NULL OR substr(data_fine, 1, 10) >= ?"
        parametri.append(riferimento)

    percorso_comune = _PERCORSI_ZONA["comunale"]
    percorso_provincia = _PERCORSI_ZONA["provinciale"]
    percorso_regione = _PERCORSI_ZONA["regionale"]
    livello_sql = """CASE
        WHEN json_type(extra_json, ?) IS NOT NULL THEN 'comunale'
        WHEN json_type(extra_json, ?) IS NOT NULL THEN 'provinciale'
        WHEN json_type(extra_json, ?) IS NOT NULL THEN 'regionale'
        ELSE 'nazionale'
    END"""
    righe = conn.execute(
        f"SELECT {livello_sql} AS livello, COUNT(*) AS numero_offerte"
        f" FROM offerta{clausola} GROUP BY livello",
        [percorso_comune, percorso_provincia, percorso_regione, *parametri],
    ).fetchall()
    conteggi = {riga["livello"]: int(riga["numero_offerte"]) for riga in righe}
    totale = sum(conteggi.values())

    livelli = [
        {
            "livello": livello,
            "numero_offerte": conteggi.get(livello, 0),
            "quota": _quota(conteggi.get(livello, 0), totale),
        }
        for livello in _LIVELLI
    ]

    # I tre conteggi descrivono la presenza del campo, non la categoria
    # esclusiva: un'offerta può quindi essere conteggiata in più righe.
    righe_presenza = conn.execute(
        """SELECT
            SUM(CASE WHEN json_type(extra_json, ?) IS NOT NULL THEN 1 ELSE 0 END)
                AS regionale,
            SUM(CASE WHEN json_type(extra_json, ?) IS NOT NULL THEN 1 ELSE 0 END)
                AS provinciale,
            SUM(CASE WHEN json_type(extra_json, ?) IS NOT NULL THEN 1 ELSE 0 END)
                AS comunale
        FROM offerta"""
        + clausola,
        [percorso_regione, percorso_provincia, percorso_comune, *parametri],
    ).fetchone()
    presenza_zone = [
        {
            "livello": livello,
            "numero_offerte": int(righe_presenza[livello] or 0),
        }
        for livello in ("regionale", "provinciale", "comunale")
    ]

    aggiornato = conn.execute("SELECT max(snapshot_date) FROM offerta").fetchone()[0]
    return {
        "numero_offerte": totale,
        "livelli": livelli,
        "presenza_zone": presenza_zone,
        "solo_valide": solo_valide,
        "data_riferimento": riferimento,
        "dati_aggiornati_al": aggiornato,
        "fonte": FONTE_DATO,
    }
