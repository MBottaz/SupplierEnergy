"""Materializzazione delle tabelle decisionali `offerte_attive` e `stato`.

L'ETL costruisce questi dati nel DB nuovo prima dello swap atomico, così le
interfacce in sola lettura (Datasette senza SQL libero) trovano una tabella
piatta, decodificata e con unità esplicite. I prezzi si sommano in Python con
`Decimal`, mai in SQL; i codici si decodificano con `etl/codifiche.py`.
"""

from __future__ import annotations

import json
import sqlite3
from decimal import Decimal, InvalidOperation
from typing import Any

from etl.codifiche import etichetta
from etl.pun import SERIE as SERIE_PUN
from etl.tempo import oggi
from etl.zone import PROVINCE, REGIONI

#: Attribuzione obbligatoria dei dati open data (docs/open_questions.md).
FONTE = "Portale Offerte (Acquirente Unico), sezione Open data; PUN: ARERA (PLACET), CC BY-SA 4.0"

#: Frase pubblica dell'istantanea, resa dalla homepage tramite lo snippet `stato.txt`.
FRASE_STATO = (
    "Questo sito include le {n_offerte_attive} offerte attive pubblicate da ARERA "
    "sul Portale Offerte, con snapshot al {snapshot_date}."
)

_PERCORSI_ZONA = {
    "REGIONE": "offerta/ZoneOfferta/REGIONE",
    "PROVINCIA": "offerta/ZoneOfferta/PROVINCIA",
    "COMUNE": "offerta/ZoneOfferta/COMUNE",
}

#: Fascia del componente €/kWh → colonna della tabella decisionale. Peak/OffPeak
#: (07/08) resta fuori: le regole ufficiali non ne definiscono le formule.
_FASCIA_COLONNA = {
    "01": "prezzo_f1_eur_kwh",
    "02": "prezzo_f2_eur_kwh",
    "03": "prezzo_f3_eur_kwh",
    "91": "prezzo_f23_eur_kwh",
}

#: Unità di misura dei componenti non a €/kWh → colonna della tabella.
_UNITA_COLONNA = {
    "01": "quota_fissa_eur_anno",
    "02": "quota_potenza_eur_kw",
    "05": "una_tantum_eur",
}

_COLONNE_OFFERTE_ATTIVE = (
    "nome",
    "nome_fornitore",
    "tipo_cliente",
    "tipo_offerta",
    "ambito_geografico",
    "data_fine",
    "prezzo_f1_eur_kwh",
    "prezzo_f2_eur_kwh",
    "prezzo_f3_eur_kwh",
    "prezzo_f23_eur_kwh",
    "quota_fissa_eur_anno",
    "quota_potenza_eur_kw",
    "una_tantum_eur",
    "struttura_fasce",
    "durata_mesi",
    "indice",
    "coeff_indice",
    "modalita_pagamento",
    "sconto_presente",
    "tipo_dispacciamento",
    "domestico_residente",
    "piva",
    "cod_offerta",
    "url_offerta",
    "url_sito",
    "snapshot_date",
)

_SQL_OFFERTE = """
SELECT o.piva, o.cod_offerta, o.nome, f.ragione_sociale AS nome_fornitore,
       o.url_offerta, o.url_sito, o.tipo_cliente, o.tipo_offerta,
       o.durata, o.data_fine, o.modalita_pagamento, o.tipo_dispacciamento,
       o.idx_prezzo_energia, o.extra_json, o.snapshot_date,
       (SELECT count(*) FROM sconto AS s
        WHERE s.piva = o.piva AND s.cod_offerta = o.cod_offerta) AS n_sconti
FROM offerta AS o
LEFT JOIN fornitore AS f ON f.piva = o.piva
WHERE o.data_fine IS NULL OR substr(o.data_fine, 1, 10) >= ?
ORDER BY o.piva, o.cod_offerta
"""

_SQL_COMPONENTI = """
SELECT c.piva, c.cod_offerta, c.tipologia, c.fascia, c.prezzo, c.unita_misura
FROM componente AS c
JOIN offerta AS o ON o.piva = c.piva AND o.cod_offerta = c.cod_offerta
WHERE o.data_fine IS NULL OR substr(o.data_fine, 1, 10) >= ?
"""


def materializza_decisionale(conn: sqlite3.Connection, *, snapshot_date: str) -> int:
    """Riscrive `offerte_attive` e `stato` per lo snapshot. Ritorna le offerte attive."""
    with conn:
        n_offerte = _scrivi_offerte_attive(conn, snapshot_date=snapshot_date)
        _scrivi_stato(conn, snapshot_date=snapshot_date)
    return n_offerte


def aggiorna_stato(conn: sqlite3.Connection, *, snapshot_date: str | None = None) -> None:
    """Riallinea `stato` dopo un aggiornamento del PUN o dei parametri."""
    riferimento = snapshot_date or _snapshot_in_uso(conn)
    with conn:
        _scrivi_stato(conn, snapshot_date=riferimento)


def _scrivi_offerte_attive(conn: sqlite3.Connection, *, snapshot_date: str) -> int:
    totali = _somma_componenti(conn, snapshot_date=snapshot_date)
    righe = [
        _riga_offerta(riga, totali.get((riga["piva"], riga["cod_offerta"])), snapshot_date)
        for riga in conn.execute(_SQL_OFFERTE, (snapshot_date,))
    ]
    conn.execute("DELETE FROM offerte_attive")
    segnaposto = ", ".join("?" for _ in _COLONNE_OFFERTE_ATTIVE)
    conn.executemany(
        f"INSERT INTO offerte_attive ({', '.join(_COLONNE_OFFERTE_ATTIVE)}) VALUES ({segnaposto})",
        righe,
    )
    return len(righe)


def _somma_componenti(
    conn: sqlite3.Connection, *, snapshot_date: str
) -> dict[tuple[str, str], dict[str, Decimal]]:
    totali: dict[tuple[str, str], dict[str, Decimal]] = {}
    for riga in conn.execute(_SQL_COMPONENTI, (snapshot_date,)):
        if riga["tipologia"] != "01" or riga["prezzo"] is None:
            continue
        colonna = _colonna_prezzo(riga["unita_misura"], riga["fascia"])
        prezzo = _decimale(riga["prezzo"])
        if colonna is None or prezzo is None:
            continue
        chiave = (riga["piva"], riga["cod_offerta"])
        valori = totali.setdefault(chiave, {})
        valori[colonna] = valori.get(colonna, Decimal(0)) + prezzo
    return totali


def _colonna_prezzo(unita: str | None, fascia: str | None) -> str | None:
    if unita == "03":
        return _FASCIA_COLONNA.get(fascia or "")
    return _UNITA_COLONNA.get(unita or "")


def _riga_offerta(
    riga: sqlite3.Row,
    totali: dict[str, Decimal] | None,
    snapshot_date: str,
) -> tuple[Any, ...]:
    extra = _carica_extra(riga["extra_json"])
    somma = totali or {}
    valori: dict[str, Any] = {
        "piva": riga["piva"],
        "cod_offerta": riga["cod_offerta"],
        "nome": riga["nome"],
        "nome_fornitore": riga["nome_fornitore"],
        "url_offerta": riga["url_offerta"],
        "url_sito": riga["url_sito"],
        "tipo_cliente": etichetta("tipo_cliente", riga["tipo_cliente"]),
        "tipo_offerta": etichetta("tipo_offerta", riga["tipo_offerta"]),
        "struttura_fasce": etichetta(
            "tipologia_fasce",
            _primo(extra.get("offerta/TipoPrezzo/TIPOLOGIA_FASCE")),
        ),
        "durata_mesi": _intero(riga["durata"]),
        "indice": etichetta("idx_prezzo_energia", riga["idx_prezzo_energia"]),
        "coeff_indice": _coeff_indice(extra),
        "modalita_pagamento": etichetta("modalita_pagamento", riga["modalita_pagamento"]),
        "ambito_geografico": _ambito_geografico(extra),
        "sconto_presente": 1 if riga["n_sconti"] else 0,
        "tipo_dispacciamento": etichetta("tipo_dispacciamento", riga["tipo_dispacciamento"]),
        "domestico_residente": etichetta(
            "domestico_residente",
            _primo(extra.get("offerta/DettaglioOfferta/DOMESTICO_RESIDENTE")),
        ),
        "data_fine": riga["data_fine"],
        "snapshot_date": riga["snapshot_date"] or snapshot_date,
    }
    for colonna in _COLONNE_OFFERTE_ATTIVE:
        if colonna in valori:
            continue
        valore = somma.get(colonna)
        valori[colonna] = float(valore) if valore is not None else None
    return tuple(valori[colonna] for colonna in _COLONNE_OFFERTE_ATTIVE)


def _carica_extra(testo: str | None) -> dict[str, Any]:
    if not testo:
        return {}
    try:
        dati = json.loads(testo)
    except (TypeError, ValueError):
        return {}
    return dati if isinstance(dati, dict) else {}


def _primo(valore: Any) -> str | None:
    if isinstance(valore, str):
        return valore
    if isinstance(valore, list):
        return next((elemento for elemento in valore if isinstance(elemento, str)), None)
    return None


def _valori_zona(extra: dict[str, Any], percorso: str) -> list[str]:
    valore = extra.get(percorso)
    if isinstance(valore, str):
        return [valore]
    if isinstance(valore, list):
        return [elemento for elemento in valore if isinstance(elemento, str)]
    return []


def _ambito_geografico(extra: dict[str, Any]) -> str:
    regioni = _valori_zona(extra, _PERCORSI_ZONA["REGIONE"])
    province = _valori_zona(extra, _PERCORSI_ZONA["PROVINCIA"])
    comuni = _valori_zona(extra, _PERCORSI_ZONA["COMUNE"])
    if not (regioni or province or comuni):
        return "Nazionale"
    parti: list[str] = []
    if regioni:
        parti.append("Regioni: " + ", ".join(REGIONI.get(codice, codice) for codice in regioni))
    if province:
        parti.append("Province: " + ", ".join(PROVINCE.get(codice, codice) for codice in province))
    if comuni:
        province_comuni: list[str] = []
        for codice in comuni:
            nome = PROVINCE.get(codice[:3], codice[:3])
            if nome and nome not in province_comuni:
                province_comuni.append(nome)
        riepilogo = f"Comuni: {len(comuni)}"
        if province_comuni:
            riepilogo += " (" + ", ".join(province_comuni) + ")"
        parti.append(riepilogo)
    return "; ".join(parti)


def _coeff_indice(extra: dict[str, Any]) -> float:
    grezzo = _primo(extra.get("offerta/RiferimentiPrezzoEnergia/COEFFICIENTE"))
    if grezzo is None:
        return 1.0
    coefficiente = _decimale(grezzo)
    return float(coefficiente) if coefficiente is not None else 1.0


def _intero(valore: Any) -> int | None:
    if valore is None:
        return None
    try:
        return int(str(valore).strip())
    except ValueError:
        return None


def _decimale(valore: Any) -> Decimal | None:
    if valore is None or isinstance(valore, bool):
        return None
    try:
        return Decimal(str(valore).strip())
    except (InvalidOperation, ValueError):
        return None


def _scrivi_stato(conn: sqlite3.Connection, *, snapshot_date: str) -> None:
    n_offerte = int(conn.execute("SELECT count(*) FROM offerte_attive").fetchone()[0])
    pun = conn.execute(
        "SELECT data, valore_eur_mwh FROM pun WHERE serie = ? ORDER BY data DESC LIMIT 1",
        (SERIE_PUN,),
    ).fetchone()
    ultimo_mese: str | None = None
    ultimo_kwh: float | None = None
    if pun is not None:
        ultimo_mese = pun["data"]
        valore = _decimale(pun["valore_eur_mwh"])
        if valore is not None:
            ultimo_kwh = float(valore / Decimal(1000))
    lam = conn.execute(
        "SELECT valore FROM parametro WHERE nome = 'lambda' ORDER BY riferimento DESC LIMIT 1"
    ).fetchone()
    lambda_perdite = _decimale(lam["valore"]) if lam is not None else None
    conn.execute("DELETE FROM stato")
    conn.execute(
        "INSERT INTO stato (snapshot_date, n_offerte_attive, ultimo_pun_mese,"
        " ultimo_pun_eur_kwh, lambda_perdite, fonte) VALUES (?, ?, ?, ?, ?, ?)",
        (
            snapshot_date,
            n_offerte,
            ultimo_mese,
            ultimo_kwh,
            float(lambda_perdite) if lambda_perdite is not None else None,
            FONTE,
        ),
    )


def frase_stato(conn: sqlite3.Connection) -> str:
    """Frase pubblica dello snapshot corrente con data ISO senza ora."""
    riga = conn.execute("SELECT n_offerte_attive, snapshot_date FROM stato LIMIT 1").fetchone()
    if riga is None:
        raise ValueError("stato assente")
    return FRASE_STATO.format(
        n_offerte_attive=int(riga["n_offerte_attive"]),
        snapshot_date=str(riga["snapshot_date"])[:10],
    )


def _snapshot_in_uso(conn: sqlite3.Connection) -> str:
    riga = conn.execute("SELECT snapshot_date FROM offerte_attive LIMIT 1").fetchone()
    if riga is not None and isinstance(riga[0], str):
        return riga[0]
    riga = conn.execute("SELECT max(snapshot_date) FROM offerta").fetchone()
    if riga is not None and isinstance(riga[0], str):
        return riga[0]
    return oggi()
