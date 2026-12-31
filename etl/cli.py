"""Parsing degli argomenti, dispatch dei comandi e lock della CLI ETL."""

from __future__ import annotations

import argparse
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager
from typing import Any

from etl.comandi import comando_locale, comando_pun, comando_scarica
from etl.config import (
    NOME_DB_DEFAULT,
    percorso_db_da_ambiente,
    percorso_fornitori_da_ambiente,
    percorso_parametri_da_ambiente,
    percorso_raw_da_ambiente,
)
from etl.download import HOST_AMMESSI
from etl.lock import ETLInCorso, blocco_etl
from etl.output import errore
from etl.pun import URL_PAGINA_PLACET
from etl.tempo import oggi

#: Codice di uscita quando un'altra esecuzione tiene il lock ETL.
EXIT_LOCK = 3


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
    sorgente.add_argument("--file", default=None, help="file del PUN già scaricato (.xlsx o .csv)")
    sorgente.add_argument(
        "--url",
        default=None,
        help=f"URL diretto del file PUN (.xlsx o .csv); default: {URL_PAGINA_PLACET}",
    )

    opzioni = parser.parse_args(argomenti)
    try:
        with blocco_etl(opzioni.db):
            return _esegui_comando(opzioni, apri=apri)
    except ETLInCorso as errore_lock:
        return errore("etl_in_corso", note=[str(errore_lock)], codice_uscita=EXIT_LOCK)


def _esegui_comando(
    opzioni: argparse.Namespace,
    *,
    apri: Callable[..., AbstractContextManager[Any]] | None,
) -> int:
    if opzioni.comando == "pun":
        return comando_pun(
            db=opzioni.db,
            raw_dir=opzioni.raw_dir,
            file=opzioni.file,
            url=opzioni.url,
            apri=apri,
        )
    snapshot = opzioni.snapshot or oggi()
    if opzioni.comando == "locale":
        return comando_locale(
            db=opzioni.db,
            raw=opzioni.raw,
            snapshot=snapshot,
            parametri=opzioni.parametri,
            fornitori=opzioni.fornitori,
        )
    return comando_scarica(
        db=opzioni.db,
        raw_dir=opzioni.raw_dir,
        url=opzioni.url,
        snapshot=snapshot,
        parametri=opzioni.parametri,
        fornitori=opzioni.fornitori,
        apri=apri,
    )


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
