"""CLI dell'ETL.

- `python -m etl locale --db DB --raw FILE [--parametri CSV] [--fornitori FILE]
  [--snapshot AAAA-MM-GG]` ricarica il DB a partire da un raw già scaricato
  (rilancio, prove, ripristino).
- `python -m etl scarica --db DB [--url URL] [--raw-dir raw] [--parametri CSV]
  [--fornitori FILE]` scarica l'XML open data, il CSV dei parametri datato e
  l'export ARERA dei venditori (se non indicati come file locali), poi esegue
  l'ETL; l'XML è condizionale (304 o SHA-256 invariato = niente da fare) e un
  export fornitori non scaricabile è solo un avviso.
- `python -m etl pun --db DB [--file CSV | --url URL] [--raw-dir raw]`
  aggiorna il PUN mensile (serie `PUN_MENSILE`) dal CSV "Prezzi storici" del
  Portale Offerte, senza ricostruire le offerte: parte da una copia del DB in
  uso e fa lo stesso swap atomico dell'ETL (è uno storico che si accumula).

L'output è JSON; gli errori hanno `codice` e `messaggio`, senza dettagli interni.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager
from typing import Any

from etl.config import (
    NOME_DB_DEFAULT,
    percorso_db_da_ambiente,
    percorso_fornitori_da_ambiente,
    percorso_parametri_da_ambiente,
    percorso_raw_da_ambiente,
)
from etl.download import (
    HOST_AMMESSI,
    DownloadFallito,
    DownloadTroppoGrande,
    UrlNonAmmesso,
    pulisci_vecchi,
    scarica,
    scarica_testo,
)
from etl.esegui import EsitoEsecuzione, esegui, esegui_pun, ultimo_run
from etl.fornitori import URL_PAGINA as URL_PAGINA_FORNITORI
from etl.fornitori import nome_file_raw as nome_file_fornitori
from etl.fornitori import url_export_da_pagina
from etl.lock import ETLInCorso, blocco_etl
from etl.pun import URL_PUN, nome_file_raw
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

#: Errori strutturati: codice stabile e messaggio senza dettagli interni.
ERRORI = {
    "file_non_leggibile": "Il file raw indicato non è leggibile.",
    "xml_non_valido": "Il file raw non è un XML valido o è troncato.",
    "db_non_apribile": "Il database indicato non è apribile in scrittura.",
    "errore_interno": "Errore interno durante il caricamento.",
    "parametri_mancanti": "Mancano parametri obbligatori nel CSV indicato.",
    "parametri_non_validi": "Il CSV dei parametri non è valido o non ha una data di riferimento.",
    "fornitori_non_validi": "L'elenco dei fornitori non è valido o non ha le colonne attese.",
    "nessuna_offerta": "Il file raw non contiene offerte utilizzabili.",
    "troppe_poche_offerte": "Offerte troppo poche rispetto al database in uso: swap bloccato.",
    "chiavi_nulle": "Offerte senza chiave: swap bloccato.",
    "chiavi_duplicate": "Offerte con chiave duplicata: swap bloccato.",
    "db_corrotto": "Il database nuovo non ha passato il controllo di integrità.",
    "url_non_ammesso": "URL non ammesso: servono HTTPS e un host in allowlist.",
    "download_fallito": "Download non riuscito.",
    "download_troppo_grande": "Il file scaricato supera il limite di dimensione.",
    "pun_non_valido": "Il file dei prezzi storici non è nel formato atteso.",
    "etl_in_corso": "Un'altra esecuzione ETL è già in corso.",
}

#: Codice di uscita quando un'altra esecuzione tiene il lock ETL.
EXIT_LOCK = 3


def url_offerte(giorno: str) -> str:
    """URL open data dell'XML offerte per il giorno ISO indicato."""
    return URL_OFFERTE.format(mese=giorno[:7].replace("-", "_"), giorno=giorno.replace("-", ""))


def url_parametri(giorno: str) -> str:
    """URL open data del CSV dei parametri per il giorno ISO indicato."""
    return URL_PARAMETRI.format(mese=giorno[:7].replace("-", "_"), giorno=giorno.replace("-", ""))


def main(
    argomenti: Sequence[str] | None = None,
    *,
    apri: Callable[..., AbstractContextManager[Any]] | None = None,
) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m etl",
        description="Carica le offerte del mercato libero in un database SQLite.",
    )
    comandi = parser.add_subparsers(dest="comando", required=True)

    locale = comandi.add_parser("locale", help="carica il DB da un raw già scaricato")
    _argomenti_comuni(locale)
    locale.add_argument("--raw", required=True, help="file XML del raw locale")

    rete = comandi.add_parser("scarica", help="scarica l'XML open data e carica il DB")
    _argomenti_comuni(rete)
    rete.add_argument(
        "--url",
        default=None,
        help=f"default: URL open data del giorno; host ammessi: {', '.join(sorted(HOST_AMMESSI))}",
    )
    rete.add_argument(
        "--raw-dir",
        default=str(percorso_raw_da_ambiente()),
        help="cartella dei raw datati (default: $OFFERTE_RAW_DIR o runtime).",
    )

    pun = comandi.add_parser("pun", help="aggiorna il PUN mensile nel DB (storico)")
    pun.add_argument(
        "--db",
        default=str(percorso_db_da_ambiente()),
        help=f"percorso del database SQLite (default: $OFFERTE_DB o {NOME_DB_DEFAULT})",
    )
    pun.add_argument(
        "--raw-dir",
        default=str(percorso_raw_da_ambiente()),
        help="cartella dei raw datati (default: $OFFERTE_RAW_DIR o runtime).",
    )
    sorgente = pun.add_mutually_exclusive_group()
    sorgente.add_argument("--file", default=None, help="CSV dei prezzi storici già scaricato")
    sorgente.add_argument("--url", default=None, help=f"default: {URL_PUN}")

    opzioni = parser.parse_args(argomenti)
    try:
        with blocco_etl(opzioni.db):
            return _esegui_comando(opzioni, apri=apri)
    except ETLInCorso as errore:
        return _errore("etl_in_corso", note=[str(errore)], codice_uscita=EXIT_LOCK)


def _esegui_comando(
    opzioni: argparse.Namespace,
    *,
    apri: Callable[..., AbstractContextManager[Any]] | None,
) -> int:
    if opzioni.comando == "pun":
        return _pun(opzioni, apri=apri)
    snapshot = opzioni.snapshot or oggi()
    if opzioni.comando == "locale":
        return _locale(opzioni, snapshot)
    return _scarica(opzioni, snapshot, apri=apri)


def _argomenti_comuni(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--db",
        default=str(percorso_db_da_ambiente()),
        help=f"percorso del database SQLite (default: $OFFERTE_DB o {NOME_DB_DEFAULT})",
    )
    parametri = percorso_parametri_da_ambiente()
    parser.add_argument(
        "--parametri",
        default=str(parametri) if parametri is not None else None,
        help="CSV dei parametri regolati (default: $OFFERTE_PARAMETRI, se impostato)",
    )
    fornitori = percorso_fornitori_da_ambiente()
    parser.add_argument(
        "--fornitori",
        default=str(fornitori) if fornitori is not None else None,
        help="export ARERA dei venditori (.zip/.xlsx) (default: $OFFERTE_FORNITORI, se impostato)",
    )
    parser.add_argument(
        "--snapshot",
        default=None,
        help="data dello snapshot in formato AAAA-MM-GG (default: oggi, Europe/Rome)",
    )


def _locale(opzioni: argparse.Namespace, snapshot: str) -> int:
    try:
        esito = esegui(
            opzioni.raw,
            db=opzioni.db,
            snapshot_date=snapshot,
            parametri=opzioni.parametri,
            fornitori=opzioni.fornitori,
            sorgente=str(opzioni.raw),
        )
    except sqlite3.Error:
        return _errore("db_non_apribile")
    return _stampa_esecuzione(esito, snapshot, sorgente=str(opzioni.raw))


def _scarica(
    opzioni: argparse.Namespace,
    snapshot: str,
    *,
    apri: Callable[..., AbstractContextManager[Any]] | None,
) -> int:
    url = opzioni.url or url_offerte(snapshot)
    # Per il confronto dello SHA-256 conta l'ultima esecuzione riuscita.
    precedente = ultimo_run(opzioni.db, esito="ok")
    sha_atteso = None
    if precedente is not None and precedente.get("esito") == "ok":
        valore = precedente.get("sha256")
        sha_atteso = valore if isinstance(valore, str) else None

    try:
        scaricato = scarica(
            url,
            cartella_raw=opzioni.raw_dir,
            giorno=snapshot,
            sha256_atteso=sha_atteso,
            apri=apri,
        )
    except UrlNonAmmesso:
        return _errore("url_non_ammesso")
    except DownloadTroppoGrande:
        return _errore("download_troppo_grande")
    except DownloadFallito:
        return _errore("download_fallito")

    if scaricato.non_modificato:
        _stampa(
            {
                "esito": "non_modificato",
                "db": opzioni.db,
                "snapshot_date": snapshot,
                "sorgente": url,
                "sha256": scaricato.sha256,
            }
        )
        return 0

    assert scaricato.percorso is not None
    percorso_parametri = opzioni.parametri
    if percorso_parametri is None:
        try:
            parametri_scaricati = scarica(
                url_parametri(snapshot),
                cartella_raw=opzioni.raw_dir,
                giorno=snapshot,
                apri=apri,
            )
        except UrlNonAmmesso:
            return _errore("url_non_ammesso")
        except DownloadTroppoGrande:
            return _errore("download_troppo_grande")
        except DownloadFallito:
            return _errore("download_fallito")
        assert parametri_scaricati.percorso is not None
        percorso_parametri = parametri_scaricati.percorso

    percorso_fornitori = opzioni.fornitori
    avvisi: list[str] = []
    if percorso_fornitori is None:
        percorso_fornitori, avviso = _scarica_fornitori(opzioni.raw_dir, snapshot, apri=apri)
        if avviso is not None:
            avvisi.append(avviso)

    try:
        esito = esegui(
            scaricato.percorso,
            db=opzioni.db,
            snapshot_date=snapshot,
            parametri=percorso_parametri,
            fornitori=percorso_fornitori,
            avvisi=tuple(avvisi),
            sorgente=url,
            sha256=scaricato.sha256,
        )
    except sqlite3.Error:
        return _errore("db_non_apribile")

    if esito.esito == "ok":
        pulisci_vecchi(opzioni.raw_dir, oggi=snapshot)
    return _stampa_esecuzione(esito, snapshot, sorgente=url, sha256=scaricato.sha256)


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
        scaricato = scarica(
            url,
            cartella_raw=cartella_raw,
            giorno=giorno,
            nome_file=nome_file_fornitori(giorno),
            apri=apri,
        )
    except (UrlNonAmmesso, DownloadTroppoGrande, DownloadFallito, ValueError) as errore:
        return None, f"fornitori non scaricati: {errore}"
    assert scaricato.percorso is not None
    return str(scaricato.percorso), None


def _pun(
    opzioni: argparse.Namespace,
    *,
    apri: Callable[..., AbstractContextManager[Any]] | None,
) -> int:
    """Aggiorna il PUN mensile: da un file locale o scaricando il CSV del Portale.

    Non ricostruisce le offerte: parte da una copia del DB in uso e passa dallo
    stesso swap atomico dell'ETL, con upsert sulla chiave `(data, serie)`, così
    lo storico si accumula e un secondo caricamento non duplica righe.
    """
    percorso = opzioni.file
    sha256 = None
    if percorso is None:
        url = opzioni.url or URL_PUN
        try:
            scaricato = scarica(
                url,
                cartella_raw=opzioni.raw_dir,
                giorno=oggi(),
                nome_file=nome_file_raw(oggi()),
                apri=apri,
            )
        except UrlNonAmmesso:
            return _errore("url_non_ammesso")
        except DownloadTroppoGrande:
            return _errore("download_troppo_grande")
        except DownloadFallito:
            return _errore("download_fallito")
        assert scaricato.percorso is not None
        percorso, sha256 = scaricato.percorso, scaricato.sha256

    esito = esegui_pun(percorso, db=opzioni.db)
    if esito.esito == "errore":
        return _errore(esito.codice or "errore_interno")

    _stampa(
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


def _stampa_esecuzione(
    esito: EsitoEsecuzione,
    snapshot: str,
    *,
    sorgente: str = "",
    sha256: str | None = None,
) -> int:
    if esito.esito == "errore":
        return _errore(esito.codice or "errore_interno", note=esito.note)
    _stampa(
        {
            "esito": "ok",
            "db": str(esito.db),
            "snapshot_date": snapshot,
            "sorgente": sorgente,
            "sha256": esito.sha256 or sha256,
            "n_offerte": esito.n_offerte,
            "n_parametri": esito.n_parametri,
            "n_fornitori": esito.n_fornitori,
            "percorsi_sconosciuti": list(esito.percorsi_sconosciuti),
            "etl_run_id": esito.etl_run_id,
            "note": list(esito.note),
        }
    )
    return 0


def _errore(codice: str, note: Sequence[str] = (), *, codice_uscita: int = 1) -> int:
    messaggio = ERRORI.get(codice, ERRORI["errore_interno"])
    contenuto: dict[str, object] = {"esito": "errore", "codice": codice, "messaggio": messaggio}
    if note:
        contenuto["note"] = list(note)
    _stampa(contenuto, su_errore=True)
    return codice_uscita


def _stampa(contenuto: dict[str, object], *, su_errore: bool = False) -> None:
    flusso = sys.stderr if su_errore else sys.stdout
    json.dump(contenuto, flusso, ensure_ascii=False, sort_keys=True)
    flusso.write("\n")


if __name__ == "__main__":
    raise SystemExit(main())
