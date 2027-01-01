#!/usr/bin/env python3
"""Supervisione di Datasette: riavvia il figlio quando `offerte.db` viene sostituito.

L'ETL fa uno swap atomico (`os.replace`) del file SQLite: Datasette terrebbe
aperto il vecchio inode e servirebbe lo snapshot precedente. Questo processo
avvia Datasette come figlio, sorveglia l'identità del file (dispositivo + inode)
e lo riavvia quando cambia. Le impostazioni restano in questo file; `serve.sh`
è solo l'entrypoint del container.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

DB = Path(os.environ.get("OFFERTE_DB", "/var/lib/offerte/db/offerte.db"))
PORTA = os.environ.get("OFFERTE_DATASETTE_PORT", "8001")
INTERVALLO = float(os.environ.get("OFFERTE_DATASETTE_POLL", "2"))
METADATA = Path(__file__).with_name("metadata.yaml")
PLUGINS = Path(__file__).with_name("plugins")
TEMPLATES = Path(__file__).with_name("templates")
STATIC = Path(__file__).with_name("static")

COMANDO = [
    "datasette",
    "serve",
    str(DB),
    "-h",
    "0.0.0.0",
    "-p",
    PORTA,
    "-m",
    str(METADATA),
    "--plugins-dir",
    str(PLUGINS),
    "--template-dir",
    str(TEMPLATES),
    "--static",
    f"offerte-static:{STATIC}",
    "--setting",
    "base_url",
    "/offerteEE/",
    "--setting",
    "default_page_size",
    "50",
    "--setting",
    "max_returned_rows",
    "200",
    "--setting",
    "sql_time_limit_ms",
    "2000",
    "--setting",
    "default_allow_sql",
    "off",
    "--setting",
    "allow_download",
    "off",
    "--setting",
    "allow_csv_stream",
    "off",
    "--setting",
    "max_csv_mb",
    "20",
]


def firma_db(percorso: Path) -> tuple[int, int] | None:
    """Identità del file DB (dispositivo, inode), o None se manca."""
    try:
        stato = percorso.stat()
    except OSError:
        return None
    return stato.st_dev, stato.st_ino


def avvia() -> subprocess.Popen[bytes]:
    return subprocess.Popen(COMANDO)


def ferma(processo: subprocess.Popen[bytes]) -> None:
    if processo.poll() is not None:
        return
    processo.terminate()
    try:
        processo.wait(timeout=10)
    except subprocess.TimeoutExpired:
        processo.kill()
        processo.wait()


def main() -> int:
    terminando = False
    processo: subprocess.Popen[bytes] | None = None

    def segnale(signum: int, frame: Any) -> None:
        nonlocal terminando
        terminando = True
        if processo is not None:
            ferma(processo)

    signal.signal(signal.SIGTERM, segnale)
    signal.signal(signal.SIGINT, segnale)

    precedente = firma_db(DB)
    processo = avvia()
    while not terminando:
        time.sleep(INTERVALLO)
        if terminando:
            break
        if processo.poll() is not None:
            return processo.returncode or 1
        attuale = firma_db(DB)
        if attuale != precedente:
            precedente = attuale
            ferma(processo)
            if terminando:
                break
            processo = avvia()

    if processo is not None:
        ferma(processo)
    return 0


if __name__ == "__main__":
    sys.exit(main())
