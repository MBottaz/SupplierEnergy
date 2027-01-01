"""Sostituzione atomica del database attivo."""

from __future__ import annotations

import os
from pathlib import Path


def swap(percorso_db: Path, nuovo: Path) -> None:
    """Rende `nuovo` il DB in uso, spostando il precedente in `.prev`."""
    if percorso_db.exists():
        os.replace(percorso_db, percorso_db.with_name(percorso_db.name + ".prev"))
    os.replace(nuovo, percorso_db)
    # 0640: leggibile dal gruppo offerte-db (Datasette), non dal mondo.
    os.chmod(percorso_db, 0o640)


def scrivi_snippet_stato(destinazione: Path, frase: str) -> None:
    """Scrive atomicamente lo snippet di stato per la homepage."""
    temporaneo = destinazione.with_name(destinazione.name + ".new")
    temporaneo.write_text(frase + "\n", encoding="utf-8")
    # 0644: la homepage di Caddy lo legge senza montare il database.
    os.chmod(temporaneo, 0o644)
    os.replace(temporaneo, destinazione)
