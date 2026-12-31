"""Supervisione Datasette: riavvio del figlio dopo uno swap atomico del DB."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

SERVE_PY = Path(__file__).resolve().parent.parent / "deploy" / "datasette" / "serve.py"

FAKE_DATASETTE = """#!/usr/bin/env python3
import os
import signal
import sys
import time

def stop(*_args):
    sys.exit(0)

signal.signal(signal.SIGTERM, stop)
with open(os.environ["FAKE_LOG"], "a", encoding="utf-8") as log:
    log.write(f"{os.stat(os.environ['OFFERTE_DB']).st_ino}\\n")
    log.flush()
while True:
    time.sleep(0.05)
"""


def _attendi_righe(percorso: Path, attese: int, timeout: float = 5.0) -> list[str]:
    scadenza = time.monotonic() + timeout
    while time.monotonic() < scadenza:
        if percorso.is_file():
            righe = percorso.read_text(encoding="utf-8").splitlines()
            if len(righe) >= attese:
                return righe
        time.sleep(0.05)
    raise AssertionError(f"attese {attese} righe in {percorso}")


def test_riavvia_datasette_quando_il_db_cambia_inode(tmp_path: Path) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    finto = bin_dir / "datasette"
    finto.write_text(FAKE_DATASETTE, encoding="utf-8")
    finto.chmod(0o755)

    db = tmp_path / "offerte.db"
    db.write_text("primo", encoding="utf-8")
    log = tmp_path / "avvii.log"
    ambiente = os.environ.copy()
    ambiente["PATH"] = str(bin_dir) + os.pathsep + ambiente.get("PATH", "")
    ambiente["OFFERTE_DB"] = str(db)
    ambiente["OFFERTE_DATASETTE_POLL"] = "0.05"
    ambiente["FAKE_LOG"] = str(log)

    processo = subprocess.Popen(
        [sys.executable, str(SERVE_PY)],
        env=ambiente,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        prima = _attendi_righe(log, 1)[0]

        nuovo = tmp_path / "offerte.db.nuovo"
        nuovo.write_text("secondo", encoding="utf-8")
        os.replace(nuovo, db)

        righe = _attendi_righe(log, 2)
        assert righe[1] != prima

        processo.terminate()
        assert processo.wait(timeout=5) == 0
    finally:
        if processo.poll() is None:
            processo.kill()
            processo.wait()
