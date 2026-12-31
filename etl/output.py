"""Output JSON della CLI e codici di errore strutturati."""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence

from etl.esegui import EsitoEsecuzione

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
    "pun_non_valido": "Il file del PUN non è nel formato atteso.",
    "fonte_pun_non_valida": "La pagina ARERA PLACET non pubblica un solo link al workbook del PUN.",
    "etl_in_corso": "Un'altra esecuzione ETL è già in corso.",
}


def stampa(contenuto: dict[str, object], *, su_errore: bool = False) -> None:
    flusso = sys.stderr if su_errore else sys.stdout
    json.dump(contenuto, flusso, ensure_ascii=False, sort_keys=True)
    flusso.write("\n")


def errore(
    codice: str,
    note: Sequence[str] = (),
    *,
    codice_uscita: int = 1,
) -> int:
    messaggio = ERRORI.get(codice, ERRORI["errore_interno"])
    contenuto: dict[str, object] = {"esito": "errore", "codice": codice, "messaggio": messaggio}
    if note:
        contenuto["note"] = list(note)
    stampa(contenuto, su_errore=True)
    return codice_uscita


def stampa_esecuzione(
    esito: EsitoEsecuzione,
    snapshot: str,
    *,
    sorgente: str = "",
    sha256: str | None = None,
) -> int:
    if esito.esito == "errore":
        return errore(esito.codice or "errore_interno", note=esito.note)
    stampa(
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
