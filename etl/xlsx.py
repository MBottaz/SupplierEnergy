"""Lettura minima di file xlsx con la standard library (zip + XML)."""

from __future__ import annotations

import io
import posixpath
import re
import xml.etree.ElementTree as ET
import zipfile

_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
_NS_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
_TAG_TESTO = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t"
_REL_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
_FOGLIO = re.compile(r"xl/worksheets/sheet\d+\.xml")


def fogli(dati: bytes) -> list[tuple[str, str]]:
    """Elenco `(nome_foglio, percorso_zip)` nell'ordine di `workbook.xml`."""
    with zipfile.ZipFile(io.BytesIO(dati)) as archivio:
        return _fogli(archivio)


def righe_foglio(dati: bytes, foglio: str | None = None) -> list[dict[int, str]]:
    """Righe di un foglio come `indice_colonna -> valore` (default primo foglio)."""
    with zipfile.ZipFile(io.BytesIO(dati)) as archivio:
        nomi = archivio.namelist()
        condivisi = _testi_condivisi(archivio)
        if foglio is None:
            elenco = _fogli(archivio)
            if not elenco:
                raise ValueError("xlsx senza foglio di lavoro")
            foglio = elenco[0][1]
        if foglio not in nomi:
            raise ValueError(f"foglio xlsx assente: {foglio!r}")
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


def _fogli(archivio: zipfile.ZipFile) -> list[tuple[str, str]]:
    nomi = set(archivio.namelist())
    if "xl/workbook.xml" not in nomi:
        return [(percorso, percorso) for percorso in _fogli_per_nome(nomi)]
    relazioni = _relazioni(archivio)
    radice = ET.fromstring(archivio.read("xl/workbook.xml"))
    elenco: list[tuple[str, str]] = []
    for foglio in radice.findall("m:sheets/m:sheet", _NS):
        identificativo = foglio.get(_REL_ID)
        if identificativo is None:
            continue
        destinazione = relazioni.get(identificativo)
        if destinazione is None:
            continue
        percorso = _percorso_relativo(destinazione)
        if percorso in nomi:
            elenco.append((foglio.get("name") or percorso, percorso))
    return elenco or [(percorso, percorso) for percorso in _fogli_per_nome(nomi)]


def _relazioni(archivio: zipfile.ZipFile) -> dict[str, str]:
    if "xl/_rels/workbook.xml.rels" not in archivio.namelist():
        return {}
    radice = ET.fromstring(archivio.read("xl/_rels/workbook.xml.rels"))
    return {
        elemento.get("Id", ""): elemento.get("Target", "")
        for elemento in radice.iter(f"{_NS_REL}Relationship")
    }


def _percorso_relativo(destinazione: str) -> str:
    if destinazione.startswith("/"):
        return destinazione.lstrip("/")
    return posixpath.normpath(posixpath.join("xl", destinazione))


def _fogli_per_nome(nomi: set[str]) -> list[str]:
    return sorted(nome for nome in nomi if _FOGLIO.fullmatch(nome))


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
            raise ValueError(f"indice shared string non valido: {testo[:120]!r}") from None
    return testo


def _indice_colonna(riferimento: str) -> int:
    lettere = ""
    for carattere in riferimento:
        if not carattere.isalpha():
            break
        lettere += carattere.upper()
    if not lettere:
        raise ValueError(f"riferimento di cella non valido: {riferimento[:120]!r}")
    indice = 0
    for carattere in lettere:
        indice = indice * 26 + (ord(carattere) - ord("A") + 1)
    return indice - 1
