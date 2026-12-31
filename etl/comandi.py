"""Esecuzione dei comandi della CLI: locale, scarica e pun."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any

from etl.download import (
    DownloadFallito,
    DownloadTroppoGrande,
    UrlNonAmmesso,
    pulisci_vecchi,
    scarica_testo,
)
from etl.download import (
    scarica as scarica_file,
)
from etl.esegui import esegui, esegui_pun
from etl.fornitori import URL_PAGINA as URL_PAGINA_FORNITORI
from etl.fornitori import nome_file_raw as nome_file_fornitori
from etl.fornitori import url_export_da_pagina
from etl.output import errore, stampa, stampa_esecuzione
from etl.pun import URL_PAGINA_PLACET, nome_file_raw, url_placet_da_pagina
from etl.storico import ultimo_run
from etl.tempo import oggi

#: URL open data indicato dall'utente (Portale Offerte, mercato libero elettrico).
URL_OFFERTE = (
    "https://www.ilportaleofferte.it/portaleOfferte/resources/opendata/csv/offerteML/"
    "{mese}/PO_Offerte_E_MLIBERO_{giorno}.xml"
)

#: CSV dei parametri dello stesso giorno (stessa data di riferimento).
URL_PARAMETRI = (
    "https://ilportaleofferte.it/portaleOfferte/resources/opendata/csv/parametriML/"
    "{mese}/PO_Parametri_Mercato_Libero_E_{giorno}.csv"
)


def url_offerte(giorno: str) -> str:
    """URL open data dell'XML offerte per il giorno ISO indicato."""
    return URL_OFFERTE.format(mese=giorno[:7].replace("-", "_"), giorno=giorno.replace("-", ""))


def url_parametri(giorno: str) -> str:
    """URL open data del CSV dei parametri per il giorno ISO indicato."""
    return URL_PARAMETRI.format(mese=giorno[:7].replace("-", "_"), giorno=giorno.replace("-", ""))


def comando_locale(
    *,
    db: str,
    raw: str,
    snapshot: str,
    parametri: str | None,
    fornitori: str | None,
) -> int:
    try:
        esito = esegui(
            raw,
            db=db,
            snapshot_date=snapshot,
            parametri=parametri,
            fornitori=fornitori,
            sorgente=raw,
        )
    except sqlite3.Error:
        return errore("db_non_apribile")
    return stampa_esecuzione(esito, snapshot, sorgente=raw)


def comando_scarica(
    *,
    db: str,
    raw_dir: str,
    url: str | None,
    snapshot: str,
    parametri: str | None,
    fornitori: str | None,
    apri: Callable[..., AbstractContextManager[Any]] | None,
) -> int:
    url_scaricato = url or url_offerte(snapshot)
    # Per il confronto dello SHA-256 conta l'ultima esecuzione riuscita.
    precedente = ultimo_run(db, esito="ok")
    sha_atteso = None
    if precedente is not None and precedente.get("esito") == "ok":
        valore = precedente.get("sha256")
        sha_atteso = valore if isinstance(valore, str) else None

    try:
        scaricato = scarica_file(
            url_scaricato,
            cartella_raw=raw_dir,
            giorno=snapshot,
            sha256_atteso=sha_atteso,
            apri=apri,
        )
    except UrlNonAmmesso:
        return errore("url_non_ammesso")
    except DownloadTroppoGrande:
        return errore("download_troppo_grande")
    except DownloadFallito:
        return errore("download_fallito")

    if scaricato.non_modificato:
        stampa(
            {
                "esito": "non_modificato",
                "db": db,
                "snapshot_date": snapshot,
                "sorgente": url_scaricato,
                "sha256": scaricato.sha256,
            }
        )
        return 0

    assert scaricato.percorso is not None
    percorso_parametri: str | Path | None = parametri
    if percorso_parametri is None:
        try:
            parametri_scaricati = scarica_file(
                url_parametri(snapshot),
                cartella_raw=raw_dir,
                giorno=snapshot,
                apri=apri,
            )
        except UrlNonAmmesso:
            return errore("url_non_ammesso")
        except DownloadTroppoGrande:
            return errore("download_troppo_grande")
        except DownloadFallito:
            return errore("download_fallito")
        assert parametri_scaricati.percorso is not None
        percorso_parametri = parametri_scaricati.percorso

    percorso_fornitori = fornitori
    avvisi: list[str] = []
    if percorso_fornitori is None:
        percorso_fornitori, avviso = _scarica_fornitori(raw_dir, snapshot, apri=apri)
        if avviso is not None:
            avvisi.append(avviso)

    try:
        esito = esegui(
            scaricato.percorso,
            db=db,
            snapshot_date=snapshot,
            parametri=percorso_parametri,
            fornitori=percorso_fornitori,
            avvisi=tuple(avvisi),
            sorgente=url_scaricato,
            sha256=scaricato.sha256,
        )
    except sqlite3.Error:
        return errore("db_non_apribile")

    if esito.esito == "ok":
        pulisci_vecchi(raw_dir, oggi=snapshot)
    return stampa_esecuzione(esito, snapshot, sorgente=url_scaricato, sha256=scaricato.sha256)


def _scarica_fornitori(
    cartella_raw: str,
    giorno: str,
    *,
    apri: Callable[..., AbstractContextManager[Any]] | None,
) -> tuple[str | None, str | None]:
    """Scarica l'export ARERA corrente; un guasto di rete è solo un avviso."""
    try:
        html = scarica_testo(URL_PAGINA_FORNITORI, apri=apri)
        url = url_export_da_pagina(html)
        scaricato = scarica_file(
            url,
            cartella_raw=cartella_raw,
            giorno=giorno,
            nome_file=nome_file_fornitori(giorno),
            apri=apri,
        )
    except (UrlNonAmmesso, DownloadTroppoGrande, DownloadFallito, ValueError) as errore_download:
        return None, f"fornitori non scaricati: {errore_download}"
    assert scaricato.percorso is not None
    return str(scaricato.percorso), None


def comando_pun(
    *,
    db: str,
    raw_dir: str,
    file: str | None,
    url: str | None,
    apri: Callable[..., AbstractContextManager[Any]] | None,
) -> int:
    """Aggiorna il PUN mensile: da un file locale o scaricando il CSV del Portale.

    Non ricostruisce le offerte: parte da una copia del DB in uso e passa dallo
    stesso swap atomico dell'ETL, con upsert sulla chiave `(data, serie)`, così
    lo storico si accumula e un secondo caricamento non duplica righe.
    """
    percorso: str | Path | None = file
    sha256 = None
    if percorso is None:
        try:
            url_scaricato = (
                url
                if url is not None
                else url_placet_da_pagina(scarica_testo(URL_PAGINA_PLACET, apri=apri))
            )
            estensione = ".xlsx" if url_scaricato.lower().endswith(".xlsx") else ".csv"
            scaricato = scarica_file(
                url_scaricato,
                cartella_raw=raw_dir,
                giorno=oggi(),
                nome_file=nome_file_raw(oggi(), estensione=estensione),
                apri=apri,
            )
        except UrlNonAmmesso:
            return errore("url_non_ammesso")
        except DownloadTroppoGrande:
            return errore("download_troppo_grande")
        except DownloadFallito:
            return errore("download_fallito")
        except ValueError:
            return errore("fonte_pun_non_valida")
        assert scaricato.percorso is not None
        percorso, sha256 = scaricato.percorso, scaricato.sha256

    esito = esegui_pun(percorso, db=db)
    if esito.esito == "errore":
        return errore(esito.codice or "errore_interno")

    stampa(
        {
            "esito": "ok",
            "db": str(esito.db),
            "serie": esito.serie,
            "n_righe": esito.n_righe,
            "n_scartate": esito.n_scartate,
            "prima": esito.prima,
            "ultima": esito.ultima,
            "sorgente": str(percorso),
            "sha256": sha256,
        }
    )
    return 0
