"""PUN mensile dal workbook ARERA PLACET (docs/architecture/etl.md).

Fonte: pagina ARERA "Offerte standard per i clienti finali - PLACET", link al
file `MM-YY_pubblicazione_prezzo_PLACET_EEL.xlsx`. Il nome del file cambia a
ogni pubblicazione mensile: si legge la pagina e si estrae l'href, non si
indovina l'URL. Il foglio `P_ING_elettrico_da genn 2025` contiene la media
mensile monorario del PUN Index GME (delibera 555/2017/R/com, comma 20.1); il
foglio precedente copre fino a dicembre 2024. L'unità di misura è scritta
nell'intestazione (`P_INGM monorario (€/kWh)`): il valore si converte in €/MWh
moltiplicando per 1000, senza indovinare formati diversi.

Resta accettato anche il vecchio CSV "Prezzi storici" del Portale Offerte
(separatore `;`, codifica cp1252, colonne `AnnoMese` e `PUN (€/kWh)`), per
`--file` o `--url`. Il formato si riconosce dal contenuto del file.

La serie salvata è `PUN_MENSILE`: un valore per mese. Il valore mensile è la
media aritmetica mensile del PUN Index GME, dove ogni valore di intervallo è
ponderato per le quantità di MGP (GME DTF n. 25 MPE); non è una media mensile
ponderata per i volumi. Si salva il dato così come pubblicato e la scelta
dell'indice per una singola offerta spetta al calcolo, non a questo modulo.
"""

from __future__ import annotations

import csv
import re
import sqlite3
import xml.etree.ElementTree as ET
import zipfile
import zlib
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urljoin

from etl.xlsx import fogli as fogli_xlsx
from etl.xlsx import righe_foglio

#: Pagina ARERA che pubblica il link al workbook mensile del PUN PLACET.
URL_PAGINA_PLACET = "https://www.arera.it/consumatori/offerte-standard-per-i-clienti-finali-placet"

#: Nome della serie salvata in `pun`. Un solo valore per mese.
SERIE = "PUN_MENSILE"

#: Tetto ai frammenti di file citati nei messaggi di errore.
MAX_ERRORE = 120

#: Fattori di conversione da unità di misura dell'intestazione a €/MWh.
FATTORI_EUR_MWH = {
    "€/kwh": Decimal(1000),
    "eur/kwh": Decimal(1000),
    "€/mwh": Decimal(1),
    "eur/mwh": Decimal(1),
}

_UNITA = re.compile(r"\(([^)]+)\)")
_PERIODO = re.compile(r"^(\d{4})(0[1-9]|1[0-2])$")
_HREF_PLACET = re.compile(
    r"""href=["']([^"']*_pubblicazione_prezzo_PLACET_EEL\.xlsx)["']""",
    re.IGNORECASE,
)
_SERIALE_EPOCA = date(1899, 12, 30)


@dataclass(frozen=True)
class RigaPun:
    """Una riga di `pun`: primo giorno del mese, valore in €/MWh."""

    data: str
    valore_eur_mwh: Decimal
    serie: str = SERIE


@dataclass(frozen=True)
class LetturaPun:
    """Risultato della lettura: righe utilizzabili e righe con PUN assente."""

    righe: tuple[RigaPun, ...]
    n_scartate: int


@dataclass(frozen=True)
class EsitoPun:
    """Esito del caricamento: quante righe, quali periodi, cosa è stato scartato."""

    n_righe: int
    n_scartate: int
    serie: str
    prima: str | None
    ultima: str | None


def nome_file_raw(giorno: str, *, estensione: str = ".xlsx") -> str:
    """Nome descrittivo del raw scaricato, per la cartella datata."""
    return f"ARERA_PUN_PLACET_{giorno.replace('-', '')}{estensione}"


def url_placet_da_pagina(html: str) -> str:
    """Estrae dalla pagina ARERA PLACET l'URL assoluto del workbook del PUN."""
    trovati = sorted(set(_HREF_PLACET.findall(html)))
    if len(trovati) != 1:
        raise ValueError(f"link workbook PUN ARERA trovato {len(trovati)} volte")
    return str(urljoin(URL_PAGINA_PLACET, trovati[0]))


def serie_mensile(serie: str) -> bool:
    """True se la serie ha un valore per mese (staleness misurata a mese)."""
    return "MENSILE" in serie.upper()


def leggi_pun(percorso: str | Path) -> LetturaPun:
    """Legge il PUN dal workbook PLACET o dal CSV Prezzi storici."""
    cammino = Path(percorso)
    if zipfile.is_zipfile(cammino):
        return _leggi_pun_xlsx(cammino)
    return _leggi_pun_csv(cammino)


def _leggi_pun_csv(percorso: Path) -> LetturaPun:
    """Legge il CSV dei prezzi storici e restituisce le righe del PUN.

    Un valore PUN assente è una riga scartata; un periodo malformato o duplicato
    è un errore: significa che il file non è quello atteso.
    """
    with percorso.open("r", encoding="cp1252", newline="") as flusso:
        lettore = csv.reader(flusso, delimiter=";")
        try:
            intestazione = next(lettore)
        except StopIteration:
            raise ValueError("file dei prezzi storici vuoto") from None

        colonna_periodo = _colonna(intestazione, "annomese", esatta=True)
        colonna_pun = _colonna(intestazione, "pun", esatta=False)
        fattore = _fattore(intestazione[colonna_pun])

        righe: dict[str, RigaPun] = {}
        scartate = 0
        for numero, campi in enumerate(lettore, start=2):
            if not any(campo.strip() for campo in campi):
                continue
            data = _data(_campo(campi, colonna_periodo, numero))
            valore = _decimale(_campo(campi, colonna_pun, numero))
            if valore is None:
                scartate += 1
                continue
            if data in righe:
                raise ValueError(f"periodo duplicato alla riga {numero}: {data}")
            righe[data] = RigaPun(data=data, valore_eur_mwh=valore * fattore)

    return LetturaPun(righe=tuple(righe[data] for data in sorted(righe)), n_scartate=scartate)


def _leggi_pun_xlsx(percorso: Path) -> LetturaPun:
    """Legge la tabella monorario del workbook PLACET (tutti i fogli)."""
    try:
        dati = percorso.read_bytes()
        elenco = fogli_xlsx(dati)
    except (zipfile.BadZipFile, ET.ParseError, KeyError, ValueError, zlib.error) as errore:
        raise ValueError("file PUN xlsx non valido") from errore

    righe: dict[str, RigaPun] = {}
    for _, foglio in elenco:
        try:
            celle = righe_foglio(dati, foglio)
        except (zipfile.BadZipFile, ET.ParseError, KeyError, ValueError, zlib.error) as errore:
            raise ValueError("file PUN xlsx non valido") from errore
        for data, valore in _valori_monorario(celle, foglio):
            if data in righe:
                raise ValueError(f"periodo duplicato nel workbook PLACET: {data}")
            righe[data] = RigaPun(data=data, valore_eur_mwh=valore)
    if not righe:
        raise ValueError("file PUN senza valori mensili")
    return LetturaPun(righe=tuple(righe[data] for data in sorted(righe)), n_scartate=0)


def _valori_monorario(righe: list[dict[int, str]], foglio: str) -> list[tuple[str, Decimal]]:
    for indice, riga in enumerate(righe):
        colonna_data = next(
            (col for col, testo in riga.items() if "monorario" in testo.casefold()), None
        )
        if colonna_data is None:
            continue
        colonna_valore = next(
            (col for col, testo in riga.items() if "media mensile" in testo.casefold()), None
        )
        if colonna_valore is None:
            raise ValueError(f"colonna Media mensile assente nel foglio {foglio}")
        fattore = _fattore(riga[colonna_data])
        valori: list[tuple[str, Decimal]] = []
        for numero, dati in enumerate(righe[indice + 1 :], start=indice + 2):
            bruto_data = dati.get(colonna_data, "").strip()
            bruto_valore = dati.get(colonna_valore, "").strip()
            if not bruto_data and not bruto_valore:
                break
            if not bruto_data or not bruto_valore:
                raise ValueError(f"riga incompleta nel foglio {foglio} alla riga {numero}")
            data = _data_da_seriale(bruto_data)
            valore = _decimale(bruto_valore)
            if valore is None:
                raise ValueError(f"valore PUN assente nel foglio {foglio} alla riga {numero}")
            valori.append((data, valore * fattore))
        return valori
    return []


def carica_pun(conn: sqlite3.Connection, percorso: str | Path) -> EsitoPun:
    """Carica (o aggiorna) il PUN mensile nel DB. Idempotente.

    La chiave è `(data, serie)`: ricaricare lo stesso file non duplica righe e
    un valore rivisto da ARERA sostituisce quello vecchio.
    """
    lettura = leggi_pun(percorso)
    with conn:
        conn.executemany(
            "INSERT INTO pun (data, valore_eur_mwh, serie) VALUES (?, ?, ?)"
            " ON CONFLICT (data, serie) DO UPDATE SET valore_eur_mwh = excluded.valore_eur_mwh",
            [(riga.data, float(riga.valore_eur_mwh), riga.serie) for riga in lettura.righe],
        )
    return EsitoPun(
        n_righe=len(lettura.righe),
        n_scartate=lettura.n_scartate,
        serie=SERIE,
        prima=lettura.righe[0].data if lettura.righe else None,
        ultima=lettura.righe[-1].data if lettura.righe else None,
    )


def righe_del_db(conn: sqlite3.Connection, serie: str = SERIE) -> Iterator[tuple[str, float]]:
    """La serie salvata, dal periodo più vecchio al più recente."""
    yield from (
        (riga[0], riga[1])
        for riga in conn.execute(
            "SELECT data, valore_eur_mwh FROM pun WHERE serie = ? ORDER BY data", (serie,)
        )
    )


def _colonna(intestazione: list[str], cercata: str, *, esatta: bool) -> int:
    """Indice della colonna `cercata`: nome esatto o prefisso (colonna PUN)."""

    def corrisponde(cella: str) -> bool:
        return _uguale(cella, cercata) if esatta else _inizia(cella, cercata)

    trovate = [indice for indice, cella in enumerate(intestazione) if corrisponde(cella)]
    if len(trovate) != 1:
        raise ValueError(f"colonne `{cercata}` trovate: {len(trovate)}")
    return trovate[0]


def _uguale(cella: str, cercata: str) -> bool:
    return cella.strip().casefold() == cercata


def _inizia(cella: str, cercata: str) -> bool:
    return cella.strip().casefold().startswith(cercata)


def _fattore(intestazione: str) -> Decimal:
    """Fattore €/MWh ricavato dall'unità di misura dell'intestazione."""
    trovata = _UNITA.search(intestazione)
    if trovata is None:
        raise ValueError(f"unità di misura assente nell'intestazione: {_breve(intestazione)}")
    unita = trovata.group(1).strip().casefold().replace(" ", "")
    try:
        return FATTORI_EUR_MWH[unita]
    except KeyError:
        raise ValueError(f"unità di misura non prevista: {_breve(intestazione)}") from None


def _campo(campi: list[str], indice: int, numero: int) -> str:
    if indice >= len(campi):
        raise ValueError(f"riga {numero} con colonne insufficienti")
    return campi[indice]


def _data(grezzo: str) -> str:
    trovato = _PERIODO.match(grezzo.strip())
    if trovato is None:
        raise ValueError(f"periodo non valido: {_breve(grezzo)}")
    return f"{trovato.group(1)}-{trovato.group(2)}-01"


def _data_da_seriale(grezzo: str) -> str:
    try:
        seriale = Decimal(grezzo.strip())
    except InvalidOperation:
        raise ValueError(f"periodo non valido: {_breve(grezzo)}") from None
    if seriale <= 0 or seriale != seriale.to_integral_value():
        raise ValueError(f"periodo non valido: {_breve(grezzo)}")
    try:
        giorno = _SERIALE_EPOCA + timedelta(days=int(seriale))
    except OverflowError:
        raise ValueError(f"periodo non valido: {_breve(grezzo)}") from None
    return f"{giorno.year:04d}-{giorno.month:02d}-01"


def _decimale(grezzo: str) -> Decimal | None:
    """Valore con virgola decimale. `None` se assente."""
    testo = grezzo.strip().replace(" ", "")
    if not testo:
        return None
    if "," in testo and "." in testo:
        raise ValueError(f"formato numerico non atteso: {_breve(testo)}")
    try:
        return Decimal(testo.replace(",", "."))
    except InvalidOperation:
        raise ValueError(f"formato numerico non atteso: {_breve(testo)}") from None


def _breve(testo: str) -> str:
    return repr(testo[:MAX_ERRORE])
