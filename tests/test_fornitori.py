"""Ragioni sociali dei venditori: export ARERA, parser xlsx, caricamento."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import pytest

from etl.db import apri_db
from etl.fornitori import (
    URL_PAGINA,
    carica_fornitori,
    leggi_fornitori,
    nome_file_raw,
    url_export_da_pagina,
)

FIXTURE = Path(__file__).parent / "fixtures" / "arera_venditori_estratto.zip"
LINK_EXPORT = (
    '<a href="/fileadmin/ricercaoperatori/export-mercato-vend31_12_2026_09_35_02.zip">Scarica</a>'
)


def _xlsx(righe: list[list[str]]) -> bytes:
    """xlsx minimo con celle inlineStr, per i casi limite del parser."""
    righe_xml = []
    for numero, riga in enumerate(righe, start=1):
        celle = "".join(
            f'<c r="{chr(65 + colonna)}{numero}" t="inlineStr"><is><t>{escape(valore)}</t></is></c>'
            for colonna, valore in enumerate(riga)
        )
        righe_xml.append(f'<row r="{numero}">{celle}</row>')
    foglio = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<sheetData>{''.join(righe_xml)}</sheetData></worksheet>"
    )
    dati = io.BytesIO()
    with zipfile.ZipFile(dati, "w") as archivio:
        archivio.writestr("xl/workbook.xml", "<workbook/>")
        archivio.writestr("xl/worksheets/sheet1.xml", foglio)
    return dati.getvalue()


def _scrivi_xlsx(percorso: Path, righe: list[list[str]]) -> Path:
    percorso.write_bytes(_xlsx(righe))
    return percorso


def test_legge_la_fixture_zip_con_xlsx() -> None:
    assert leggi_fornitori(FIXTURE) == (
        ("00000000001", "FORNITORE DI PROVA S.R.L."),
        ("01244170526", "+Energia S.p.A."),
    )


def test_legge_xlsx_diretto_e_inline_str(tmp_path: Path) -> None:
    percorso = _scrivi_xlsx(
        tmp_path / "venditori.xlsx",
        [
            ["RAGIONE SOCIALE", "PARTITA IVA", "SITO WEB"],
            ["  Società   Prova  S.r.l. ", "12345678901", "https://example.test"],
        ],
    )
    assert leggi_fornitori(percorso) == (("12345678901", "Società Prova S.r.l."),)


def test_url_export_estratto_dalla_pagina() -> None:
    gas = '<a href="/fileadmin/ricercaoperatori/export-gas-vend1.zip">gas</a>'
    html = f"<html>{gas}{LINK_EXPORT}</html>"
    assert url_export_da_pagina(html) == (
        "https://www.arera.it/fileadmin/ricercaoperatori/export-mercato-vend31_12_2026_09_35_02.zip"
    )
    assert url_export_da_pagina(html).startswith("https://www.arera.it/")
    with pytest.raises(ValueError, match="trovato 0 volte"):
        url_export_da_pagina("<html>niente link</html>")
    with pytest.raises(ValueError, match="trovato 2 volte"):
        url_export_da_pagina(LINK_EXPORT + LINK_EXPORT.replace("31_12", "01_01"))


def test_export_non_valido(tmp_path: Path) -> None:
    rotto = tmp_path / "non-zip.zip"
    rotto.write_text("non è uno zip")
    with pytest.raises(ValueError, match="non è un file xlsx/zIP valido"):
        leggi_fornitori(rotto)

    senza_colonne = _scrivi_xlsx(tmp_path / "a.xlsx", [["NOME", "CODICE"], ["x", "1"]])
    with pytest.raises(ValueError, match="colonne RAGIONE SOCIALE e PARTITA IVA assenti"):
        leggi_fornitori(senza_colonne)

    vuoto = _scrivi_xlsx(tmp_path / "b.xlsx", [["RAGIONE SOCIALE", "PARTITA IVA"]])
    with pytest.raises(ValueError, match="senza righe"):
        leggi_fornitori(vuoto)

    piva_errata = _scrivi_xlsx(
        tmp_path / "c.xlsx", [["RAGIONE SOCIALE", "PARTITA IVA"], ["Prova", "123"]]
    )
    with pytest.raises(ValueError, match="PIVA non valida"):
        leggi_fornitori(piva_errata)

    senza_nome = _scrivi_xlsx(
        tmp_path / "d.xlsx", [["RAGIONE SOCIALE", "PARTITA IVA"], ["   ", "12345678901"]]
    )
    with pytest.raises(ValueError, match="ragione sociale mancante"):
        leggi_fornitori(senza_nome)

    duplicato = _scrivi_xlsx(
        tmp_path / "e.xlsx",
        [
            ["RAGIONE SOCIALE", "PARTITA IVA"],
            ["Primo", "12345678901"],
            ["Secondo", "12345678901"],
        ],
    )
    with pytest.raises(ValueError, match="PIVA duplicata con nomi diversi"):
        leggi_fornitori(duplicato)


def test_caricamento_sostituisce_il_mapping(tmp_path: Path) -> None:
    conn = apri_db(tmp_path / "offerte.db")
    try:
        esito = carica_fornitori(conn, FIXTURE)
        assert esito.n_fornitori == 2
        assert conn.execute("SELECT count(*) FROM fornitore").fetchone()[0] == 2

        nuovo = _scrivi_xlsx(
            tmp_path / "nuovo.xlsx",
            [["RAGIONE SOCIALE", "PARTITA IVA"], ["Solo Uno", "00000000002"]],
        )
        assert carica_fornitori(conn, nuovo).n_fornitori == 1
        righe = conn.execute("SELECT piva, ragione_sociale FROM fornitore").fetchall()
        assert [tuple(riga) for riga in righe] == [("00000000002", "Solo Uno")]
    finally:
        conn.close()


def test_url_pagina_e_nome_file_raw() -> None:
    assert URL_PAGINA == "https://www.arera.it/area-operatori/ricerca-operatori"
    assert nome_file_raw("2026-10-14") == "ARERA_Venditori_Mercato_Libero_E_20261014.zip"
