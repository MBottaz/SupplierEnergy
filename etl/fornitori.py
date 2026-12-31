"""Ragioni sociali dei venditori dall'export ARERA (docs/architecture/etl.md).

Fonte: pagina ARERA "Ricerca operatori", voce "Estrai tutti i venditori del
mercato libero elettrico in formato excel". Il link dell'export ha un timestamp
nel nome ed è rigenerato dal sito: si legge la pagina e si estrae l'href, non si
indovina l'URL. Il file scaricato è uno zip che contiene un `.xlsx`; il foglio
ha almeno le colonne `RAGIONE SOCIALE` e `PARTITA IVA`.

Regole (docs/open_questions.md, verified facts):

- si carica la ragione sociale ufficiale associata alla partita IVA;
- una PIVA assente dall'export resta senza nome (`NULL`): non si deriva da
  `url_sito` né da altri campi;
- un duplicato con nomi diversi rende il file non valido, non si sceglie a caso;
- il parser xlsx usa solo la standard library (zip + XML), senza dipendenze.
"""

from __future__ import annotations

import io
import re
import sqlite3
import xml.etree.ElementTree as ET
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin

#: Pagina che pubblica i link di export dell'Anagrafica Operatori ARERA.
URL_PAGINA = "https://www.arera.it/area-operatori/ricerca-operatori"

#: Parte del percorso del link "venditori del mercato libero elettrico".
PREFISSO_EXPORT = "/fileadmin/ricercaoperatori/export-mercato-vend"

MAX_TESTO = 300
MAX_ERRORE = 120

_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
_TAG_TESTO = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t"
_HREF_EXPORT = re.compile(
    r"""href=["']([^"']*export-mercato-vend[^"']*\.zip)["']""",
    re.IGNORECASE,
)
_PIVA = re.compile(r"^\d{11}$")


@dataclass(frozen=True)
class EsitoFornitori:
    """Righe di mapping caricate in `fornitore`."""

    n_fornitori: int


def nome_file_raw(giorno: str) -> str:
    """Nome descrittivo dell'export scaricato nella cartella raw datata."""
    return f"ARERA_Venditori_Mercato_Libero_E_{giorno.replace('-', '')}.zip"


def url_export_da_pagina(html: str) -> str:
    """Estrae dalla pagina ARERA l'URL assoluto dell'export venditori elettrico."""
    trovati = sorted(set(_HREF_EXPORT.findall(html)))
    if len(trovati) != 1:
        raise ValueError(f"link export venditori ARERA trovato {len(trovati)} volte")
    return str(urljoin(URL_PAGINA, trovati[0]))


def leggi_fornitori(percorso: str | Path) -> tuple[tuple[str, str], ...]:
    """Legge l'export (zip con xlsx o xlsx diretto) e ritorna `(piva, nome)`."""
    try:
        dati_xlsx = _estrai_xlsx(Path(percorso))
        righe = _righe_xlsx(dati_xlsx)
    except (zipfile.BadZipFile, ET.ParseError, KeyError, zlib.error) as errore:
        raise ValueError("export fornitori non è un file xlsx/zIP valido") from errore
    return _mappa_fornitori(righe)


def carica_fornitori(conn: sqlite3.Connection, percorso: str | Path) -> EsitoFornitori:
    """Sostituisce `fornitore` con il mapping dell'export indicato."""
    righe = leggi_fornitori(percorso)
    with conn:
        conn.execute("DELETE FROM fornitore")
        conn.executemany(
            "INSERT INTO fornitore (piva, ragione_sociale) VALUES (?, ?)",
            righe,
        )
    return EsitoFornitori(n_fornitori=len(righe))


def _estrai_xlsx(percorso: Path) -> bytes:
    """Ritorna i byte dell'xlsx, scompattandolo se l'export è uno zip."""
    with zipfile.ZipFile(percorso) as archivio:
        nomi = archivio.namelist()
        if "xl/workbook.xml" in nomi:
            return percorso.read_bytes()
        fogli = [
            nome
            for nome in nomi
            if nome.lower().endswith(".xlsx") and not nome.startswith("__MACOSX/")
        ]
        if len(fogli) != 1:
            raise ValueError(f"export fornitori con {len(fogli)} file xlsx")
        return archivio.read(fogli[0])


def _righe_xlsx(dati: bytes) -> list[dict[int, str]]:
    """Legge il primo foglio dell'xlsx come righe `indice_colonna -> valore`."""
    with zipfile.ZipFile(io.BytesIO(dati)) as archivio:
        nomi = archivio.namelist()
        condivisi = _testi_condivisi(archivio)
        foglio = _primo_foglio(nomi)
        radice = ET.fromstring(archivio.read(foglio))
    righe: list[dict[int, str]] = []
    for riga in radice.findall(".//m:row", _NS):
        valori: dict[int, str] = {}
        for posizione, cella in enumerate(riga.findall("m:c", _NS)):
            riferimento = cella.get("r")
            indice = _indice_colonna(riferimento) if riferimento else posizione
            valori[indice] = _valore_cella(cella, condivisi)
        righe.append(valori)
    return righe


def _primo_foglio(nomi: list[str]) -> str:
    for candidato in ("xl/worksheets/sheet1.xml",):
        if candidato in nomi:
            return candidato
    fogli = sorted(nome for nome in nomi if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", nome))
    if not fogli:
        raise ValueError("xlsx senza foglio di lavoro")
    return fogli[0]


def _testi_condivisi(archivio: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in archivio.namelist():
        return []
    radice = ET.fromstring(archivio.read("xl/sharedStrings.xml"))
    return [
        "".join(testo.text or "" for testo in voce.iter(_TAG_TESTO))
        for voce in radice.findall("m:si", _NS)
    ]


def _valore_cella(cella: ET.Element, condivisi: list[str]) -> str:
    tipo = cella.get("t")
    if tipo == "inlineStr":
        return "".join(testo.text or "" for testo in cella.iter(_TAG_TESTO))
    valore = cella.find("m:v", _NS)
    if valore is None or valore.text is None:
        return ""
    testo = valore.text
    if tipo == "s":
        try:
            return condivisi[int(testo)]
        except (ValueError, IndexError):
            raise ValueError(f"indice shared string non valido: {_breve(testo)}") from None
    return testo


def _indice_colonna(riferimento: str) -> int:
    lettere = ""
    for carattere in riferimento:
        if not carattere.isalpha():
            break
        lettere += carattere.upper()
    if not lettere:
        raise ValueError(f"riferimento di cella non valido: {_breve(riferimento)}")
    indice = 0
    for carattere in lettere:
        indice = indice * 26 + (ord(carattere) - ord("A") + 1)
    return indice - 1


def _mappa_fornitori(righe: list[dict[int, str]]) -> tuple[tuple[str, str], ...]:
    mappa: dict[str, str] = {}
    intestazioni: tuple[int, int] | None = None
    for numero, riga in enumerate(righe, start=1):
        valori = {indice: valore.strip() for indice, valore in riga.items()}
        if intestazioni is None:
            indici = {_normalizza(valore): indice for indice, valore in valori.items() if valore}
            if "ragione sociale" in indici and "partita iva" in indici:
                intestazioni = (indici["ragione sociale"], indici["partita iva"])
            continue

        colonna_nome, colonna_piva = intestazioni
        piva = valori.get(colonna_piva, "").strip()
        nome = " ".join(valori.get(colonna_nome, "").split())
        if not piva and not nome:
            continue
        if not _PIVA.fullmatch(piva):
            raise ValueError(f"PIVA non valida alla riga {numero}: {_breve(piva)}")
        if not nome:
            raise ValueError(f"ragione sociale mancante alla riga {numero}")
        nome = nome[:MAX_TESTO]
        precedente = mappa.get(piva)
        if precedente is not None:
            if precedente != nome:
                raise ValueError(f"PIVA duplicata con nomi diversi: {piva}")
            continue
        mappa[piva] = nome

    if intestazioni is None:
        raise ValueError("colonne RAGIONE SOCIALE e PARTITA IVA assenti")
    if not mappa:
        raise ValueError("export fornitori senza righe")
    return tuple((piva, mappa[piva]) for piva in sorted(mappa))


def _normalizza(testo: str) -> str:
    return " ".join(testo.split()).casefold()


def _breve(testo: str) -> str:
    return repr(testo[:MAX_ERRORE])
