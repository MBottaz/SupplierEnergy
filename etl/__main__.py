"""Entry point della CLI ETL (`python -m etl`).

- `locale`: ricarica il DB da un raw già scaricato.
- `scarica`: scarica XML, CSV dei parametri ed export ARERA e carica il DB.
- `pun`: aggiorna il PUN mensile dal workbook ARERA PLACET.

Le opzioni, il dispatch e l'output JSON vivono rispettivamente in `etl/cli.py`,
`etl/comandi.py` e `etl/output.py`.
"""

from __future__ import annotations

from etl.cli import EXIT_LOCK, main
from etl.comandi import url_offerte, url_parametri

__all__ = ["EXIT_LOCK", "main", "url_offerte", "url_parametri"]

if __name__ == "__main__":
    raise SystemExit(main())
