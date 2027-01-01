"""Orchestrazione dell'ETL: DB nuovo, caricamento, validazioni e swap atomico.

Ordine:

1. si costruisce un DB nuovo (`offerte.db.new`) e si copia dal DB in uso solo
   `parametro`, `pun` ed `etl_run` (storico);
2. si caricano offerte e parametri;
3. `PRAGMA integrity_check`, chiavi nulle o duplicate, calo delle offerte,
   parametri obbligatori (il PUN è solo un avviso);
4. se tutto passa: la versione in uso diventa `offerte.db.prev` e il DB nuovo
   prende il suo posto; altrimenti il DB in uso resta intatto, l'errore finisce
   in `etl_run` e l'esito è "errore".

Le regole di validazione stanno in `etl/validazione.py`, lo storico e il
registro in `etl/storico.py`, lo swap in `etl/swap.py`.
"""

from __future__ import annotations

import hashlib
import shutil
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from xml.etree.ElementTree import ParseError

from defusedxml.common import DefusedXmlException

from etl.caricamento import EsitoCaricamento, carica_offerte
from etl.config import percorso_stato_da_ambiente
from etl.db import apri_db
from etl.decisionale import aggiorna_stato, frase_stato, materializza_decisionale
from etl.fornitori import carica_fornitori
from etl.pun import EsitoPun, carica_pun
from etl.storico import (
    copia_storico,
    offerte_in_uso,
    registra,
    registra_errore_in_uso,
    ultimo_run,
)
from etl.swap import scrivi_snippet_stato, swap
from etl.tempo import adesso, oggi
from etl.validazione import (
    Blocco,
    carica_o_controlla_parametri,
    controlla_integrita,
    validazioni,
)

__all__ = ["EsitoEsecuzione", "EsitoPunEsecuzione", "esegui", "esegui_pun", "ultimo_run"]


@dataclass(frozen=True)
class EsitoEsecuzione:
    """Esito di un'esecuzione dell'ETL."""

    esito: str
    db: Path
    codice: str | None = None
    note: tuple[str, ...] = ()
    n_offerte: int = 0
    n_parametri: int = 0
    n_fornitori: int = 0
    sha256: str | None = None
    percorsi_sconosciuti: tuple[str, ...] = ()
    etl_run_id: int | None = None

    @property
    def non_modificato(self) -> bool:
        """True se lo swap non è avvenuto (nessuna offerta nuova da caricare)."""
        return self.esito == "non_modificato"


def esegui(
    raw_xml: str | Path,
    *,
    db: str | Path,
    snapshot_date: str | None = None,
    parametri: str | Path | None = None,
    fornitori: str | Path | None = None,
    avvisi: tuple[str, ...] = (),
    sorgente: str = "",
    sha256: str | None = None,
) -> EsitoEsecuzione:
    """Esegue l'ETL in `db` e fa lo swap solo se le validazioni passano."""
    percorso_db = Path(db)
    nuovo = percorso_db.with_name(percorso_db.name + ".new")
    snapshot = snapshot_date or oggi()
    inizio = adesso()
    sha256 = sha256 or _sha256_file(raw_xml)
    precedenti = offerte_in_uso(percorso_db)
    nuovo.unlink(missing_ok=True)

    conn = apri_db(nuovo)
    codice: str | None = None
    note: list[str] = list(avvisi)
    caricate = EsitoCaricamento(0, 0, 0, 0, ())
    n_parametri = 0
    n_fornitori = 0
    etl_run_id: int | None = None
    frase: str | None = None
    try:
        try:
            copia_storico(conn, percorso_db)
            caricate = carica_offerte(raw_xml, conn, snapshot_date=snapshot)
            if caricate.offerte_scartate:
                note.append(f"offerte scartate senza chiave: {caricate.offerte_scartate}")
            if fornitori is not None:
                try:
                    n_fornitori = carica_fornitori(conn, fornitori).n_fornitori
                except ValueError as errore:
                    raise Blocco("fornitori_non_validi", [str(errore)]) from errore
            try:
                mancanti, n_parametri = carica_o_controlla_parametri(conn, parametri, note)
            except ValueError as errore:
                raise Blocco("parametri_non_validi", [str(errore)]) from errore
            materializza_decisionale(conn, snapshot_date=snapshot)
            validazioni(
                conn,
                caricate=caricate,
                mancanti=mancanti,
                parametri_forniti=parametri is not None,
                precedenti=precedenti,
                note=note,
            )
            etl_run_id = registra(
                conn,
                inizio=inizio,
                esito="ok",
                sorgente=sorgente,
                sha256=sha256,
                n_offerte=caricate.n_offerte,
                percorsi=len(caricate.percorsi_sconosciuti),
                note=note,
            )
            frase = frase_stato(conn)
            conn.commit()
        except Blocco as blocco:
            codice, note = blocco.codice, list(blocco.note)
        except (DefusedXmlException, ParseError):
            codice = "xml_non_valido"
            note = ["XML non valido o troncato"]
        except OSError:
            codice = "file_non_leggibile"
            note = ["il file raw non è leggibile"]
        except sqlite3.Error:
            codice = "errore_interno"
            note = ["errore del database durante il caricamento"]
    finally:
        conn.close()

    if codice is not None:
        nuovo.unlink(missing_ok=True)
        registra_errore_in_uso(
            percorso_db,
            inizio=inizio,
            sorgente=sorgente,
            sha256=sha256,
            codice=codice,
            note=note,
        )
        return EsitoEsecuzione(esito="errore", db=percorso_db, codice=codice, note=tuple(note))

    assert frase is not None
    swap(percorso_db, nuovo)
    scrivi_snippet_stato(percorso_stato_da_ambiente(percorso_db), frase)
    return EsitoEsecuzione(
        esito="ok",
        db=percorso_db,
        note=tuple(note),
        n_offerte=caricate.n_offerte,
        n_parametri=n_parametri,
        n_fornitori=n_fornitori,
        sha256=sha256,
        percorsi_sconosciuti=caricate.percorsi_sconosciuti,
        etl_run_id=etl_run_id,
    )


@dataclass(frozen=True)
class EsitoPunEsecuzione:
    """Esito dell'aggiornamento del PUN: dati letti e swap avvenuto."""

    esito: str
    db: Path
    codice: str | None = None
    n_righe: int = 0
    n_scartate: int = 0
    serie: str = ""
    prima: str | None = None
    ultima: str | None = None


def esegui_pun(percorso_pun: str | Path, *, db: str | Path) -> EsitoPunEsecuzione:
    """Aggiorna il PUN in un DB nuovo e fa lo swap atomico.

    Il PUN è uno storico che si accumula: si parte da una copia del DB in uso
    (offerte comprese) e si aggiorna solo `pun`. Il DB in uso non viene mai
    toccato in place; se il file non è valido, la copia viene eliminata e
    l'esito è "errore" con un codice stabile.
    """
    percorso_db = Path(db)
    nuovo = percorso_db.with_name(percorso_db.name + ".new")
    nuovo.unlink(missing_ok=True)
    if percorso_db.is_file():
        shutil.copy2(percorso_db, nuovo)

    conn = apri_db(nuovo)
    codice: str | None = None
    esito_pun: EsitoPun | None = None
    frase: str | None = None
    try:
        try:
            esito_pun = carica_pun(conn, percorso_pun)
            aggiorna_stato(conn)
            frase = frase_stato(conn)
            controlla_integrita(conn)
            conn.commit()
        except ValueError:
            codice = "pun_non_valido"
        except OSError:
            codice = "file_non_leggibile"
        except sqlite3.Error:
            codice = "errore_interno"
    finally:
        conn.close()

    if codice is not None or esito_pun is None:
        nuovo.unlink(missing_ok=True)
        return EsitoPunEsecuzione(esito="errore", db=percorso_db, codice=codice or "errore_interno")

    assert frase is not None
    swap(percorso_db, nuovo)
    scrivi_snippet_stato(percorso_stato_da_ambiente(percorso_db), frase)
    return EsitoPunEsecuzione(
        esito="ok",
        db=percorso_db,
        n_righe=esito_pun.n_righe,
        n_scartate=esito_pun.n_scartate,
        serie=esito_pun.serie,
        prima=esito_pun.prima,
        ultima=esito_pun.ultima,
    )


def _sha256_file(percorso: str | Path | object) -> str | None:
    """SHA-256 del raw, se è un file; `None` per gli stream (test)."""
    cammino = Path(percorso) if isinstance(percorso, (str, Path)) else None
    if cammino is None or not cammino.is_file():
        return None
    impronta = hashlib.sha256()
    with cammino.open("rb") as flusso:
        while pezzo := flusso.read(1024 * 1024):
            impronta.update(pezzo)
    return impronta.hexdigest()
