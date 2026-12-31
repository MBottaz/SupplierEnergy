"""CLI dell'ETL: `python -m etl locale` e `python -m etl scarica`."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Callable
from contextlib import AbstractContextManager
from http.client import HTTPMessage
from pathlib import Path
from urllib.request import Request

import pytest

from etl.__main__ import main, url_parametri
from etl.fornitori import URL_PAGINA
from etl.pun import URL_PAGINA_PLACET, nome_file_raw
from etl.tempo import oggi

FIXTURE = Path(__file__).parent / "fixtures" / "offerta_estratto.xml"
CSV = Path(__file__).parent / "fixtures" / "PO_Parametri_Mercato_Libero_E_20261014.csv"
PUN = Path(__file__).parent / "fixtures" / "pun_storico_estratto.csv"
PUN_PLACET = Path(__file__).parent / "fixtures" / "pun_placet_estratto.xlsx"
FORNITORI = Path(__file__).parent / "fixtures" / "arera_venditori_estratto.zip"
PAGINA_PLACET = (
    b'<a href="/fileadmin/allegati/consumatori/offerte_placet/'
    b'11-26_pubblicazione_prezzo_PLACET_EEL.xlsx">valori precedenti</a>'
)
URL_PLACET = (
    "https://www.arera.it/fileadmin/allegati/consumatori/offerte_placet/"
    "11-26_pubblicazione_prezzo_PLACET_EEL.xlsx"
)
PAGINA_FORNITORI = (
    b'<a href="/fileadmin/ricercaoperatori/export-mercato-vend31_12_2026_09_35_02.zip">Scarica</a>'
)
EXPORT_FORNITORI = (
    "https://www.arera.it/fileadmin/ricercaoperatori/export-mercato-vend31_12_2026_09_35_02.zip"
)
URL = (
    "https://www.ilportaleofferte.it/portaleOfferte/resources/opendata/csv/offerteML/"
    "2026_10/PO_Offerte_E_MLIBERO_20261014.xml"
)


class RispostaFinta:
    def __init__(self, contenuto: bytes) -> None:
        self._contenuto = contenuto
        self._posizione = 0
        self.headers = HTTPMessage()

    def read(self, quanti: int = -1) -> bytes:
        if quanti is None or quanti < 0:
            quanti = len(self._contenuto) - self._posizione
        pezzo = self._contenuto[self._posizione : self._posizione + quanti]
        self._posizione += len(pezzo)
        return pezzo

    def __enter__(self) -> RispostaFinta:
        return self

    def __exit__(self, *_scarti: object) -> None:
        return None


def rete_finta(contenuto: bytes) -> Callable[..., AbstractContextManager[RispostaFinta]]:
    def apri(_richiesta: Request, timeout: float | None = None) -> RispostaFinta:
        return RispostaFinta(contenuto)

    return apri


def rete_per_url(
    contenuti: dict[str, bytes],
) -> tuple[Callable[..., AbstractContextManager[RispostaFinta]], list[str]]:
    richieste: list[str] = []

    def apri(richiesta: Request, timeout: float | None = None) -> RispostaFinta:
        richieste.append(richiesta.full_url)
        return RispostaFinta(contenuti[richiesta.full_url])

    return apri, richieste


def _output(capsys: pytest.CaptureFixture[str]) -> dict[str, object]:
    contenuto: dict[str, object] = json.loads(capsys.readouterr().out)
    return contenuto


def test_locale_carica_la_fixture(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "offerte.db"
    assert main(["locale", "--db", str(db), "--raw", str(FIXTURE)]) == 0

    esito = _output(capsys)
    assert esito["esito"] == "ok"
    assert esito["n_offerte"] == 1
    assert esito["percorsi_sconosciuti"] == []
    assert db.is_file()

    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT count(*) FROM offerta").fetchone() == (1,)
        assert conn.execute("SELECT count(*) FROM componente").fetchone() == (4,)
        assert conn.execute("SELECT count(*) FROM condizione").fetchone() == (1,)
        assert conn.execute("SELECT count(*) FROM offerte_attive").fetchone() == (1,)


def test_locale_con_parametri_e_snapshot(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "offerte.db"
    assert (
        main(
            [
                "locale",
                "--db",
                str(db),
                "--raw",
                str(FIXTURE),
                "--parametri",
                str(CSV),
                "--snapshot",
                "2026-10-14",
            ]
        )
        == 0
    )
    esito = _output(capsys)
    assert esito["snapshot_date"] == "2026-10-14"
    assert esito["n_parametri"] == 6
    assert esito["note"] == []


def test_locale_xml_non_valido(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    rotto = tmp_path / "rotto.xml"
    rotto.write_text(FIXTURE.read_text(encoding="utf-8")[:200], encoding="utf-8")
    db = tmp_path / "offerte.db"

    assert main(["locale", "--db", str(db), "--raw", str(rotto)]) == 1

    catturato = capsys.readouterr()
    errore = json.loads(catturato.err)
    assert errore["esito"] == "errore"
    assert errore["codice"] == "xml_non_valido"
    assert errore["messaggio"]
    assert "Traceback" not in catturato.err
    assert str(tmp_path) not in catturato.err
    assert catturato.out == ""
    assert not db.exists()


def test_locale_file_inesistente(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["locale", "--db", str(tmp_path / "offerte.db"), "--raw", "/tmp/manco.xml"]) == 1
    assert json.loads(capsys.readouterr().err)["codice"] == "file_non_leggibile"


def test_locale_nome_parametri_non_valido(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    malformato = tmp_path / "parametri.csv"
    malformato.write_text("nome_parametro,valore,descrizione\npcv_a,23.04,Quota fissa\n")
    db = tmp_path / "offerte.db"

    assert (
        main(
            [
                "locale",
                "--db",
                str(db),
                "--raw",
                str(FIXTURE),
                "--parametri",
                str(malformato),
            ]
        )
        == 1
    )
    assert json.loads(capsys.readouterr().err)["codice"] == "parametri_non_validi"
    assert not db.exists()


def test_locale_parametri_obbligatori_mancanti(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    parziale = tmp_path / "PO_Parametri_Mercato_Libero_E_20261014.csv"
    parziale.write_text("nome_parametro,valore,descrizione\npcv_a,23.04,Quota fissa\n")

    assert (
        main(
            [
                "locale",
                "--db",
                str(tmp_path / "offerte.db"),
                "--raw",
                str(FIXTURE),
                "--parametri",
                str(parziale),
            ]
        )
        == 1
    )
    assert json.loads(capsys.readouterr().err)["codice"] == "parametri_mancanti"


def test_scarica_salva_il_raw_e_carica(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "offerte.db"
    raw = tmp_path / "raw"
    contenuto = FIXTURE.read_bytes()

    assert (
        main(
            [
                "scarica",
                "--db",
                str(db),
                "--raw-dir",
                str(raw),
                "--url",
                URL,
                "--parametri",
                str(CSV),
                "--snapshot",
                "2026-10-14",
            ],
            apri=rete_finta(contenuto),
        )
        == 0
    )

    esito = _output(capsys)
    assert esito["esito"] == "ok"
    assert esito["n_offerte"] == 1
    assert esito["sha256"] == hashlib.sha256(contenuto).hexdigest()
    assert (raw / "2026-10-14" / "PO_Offerte_E_MLIBERO_20261014.xml").read_bytes() == contenuto


def test_scarica_scarica_xml_e_parametri(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "offerte.db"
    raw = tmp_path / "raw"
    csv_url = url_parametri("2026-10-14")
    assert csv_url == (
        "https://ilportaleofferte.it/portaleOfferte/resources/opendata/csv/parametriML/"
        "2026_10/PO_Parametri_Mercato_Libero_E_20261014.csv"
    )
    apri, richieste = rete_per_url(
        {
            URL: FIXTURE.read_bytes(),
            csv_url: CSV.read_bytes(),
            URL_PAGINA: PAGINA_FORNITORI,
            EXPORT_FORNITORI: FORNITORI.read_bytes(),
        }
    )

    assert (
        main(
            [
                "scarica",
                "--db",
                str(db),
                "--raw-dir",
                str(raw),
                "--url",
                URL,
                "--snapshot",
                "2026-10-14",
            ],
            apri=apri,
        )
        == 0
    )

    esito = _output(capsys)
    assert esito["esito"] == "ok"
    assert esito["n_parametri"] == 6
    assert esito["n_fornitori"] == 2
    assert richieste == [URL, csv_url, URL_PAGINA, EXPORT_FORNITORI]
    assert (raw / "2026-10-14" / CSV.name).read_bytes() == CSV.read_bytes()
    assert (raw / "2026-10-14" / "ARERA_Venditori_Mercato_Libero_E_20261014.zip").read_bytes() == (
        FORNITORI.read_bytes()
    )
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT count(*) FROM parametro").fetchone() == (6,)
        assert conn.execute("SELECT DISTINCT riferimento FROM parametro").fetchone() == (
            "2026-10-14",
        )
        assert conn.execute("SELECT count(*) FROM fornitore").fetchone() == (2,)


def test_scarica_parametri_mancanti_bloccano_lo_swap(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "offerte.db"
    raw = tmp_path / "raw"
    parziale = b"nome_parametro,valore,descrizione\npcv_a,23.04,Quota fissa\n"
    apri, _ = rete_per_url(
        {
            URL: FIXTURE.read_bytes(),
            url_parametri("2026-10-14"): parziale,
            URL_PAGINA: PAGINA_FORNITORI,
            EXPORT_FORNITORI: FORNITORI.read_bytes(),
        }
    )

    assert (
        main(
            [
                "scarica",
                "--db",
                str(db),
                "--raw-dir",
                str(raw),
                "--url",
                URL,
                "--snapshot",
                "2026-10-14",
            ],
            apri=apri,
        )
        == 1
    )
    assert json.loads(capsys.readouterr().err)["codice"] == "parametri_mancanti"
    assert not db.exists()


def test_scarica_con_parametri_manuali_non_scarica_il_csv(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    richieste: list[str] = []

    def apri(richiesta: Request, timeout: float | None = None) -> RispostaFinta:
        richieste.append(richiesta.full_url)
        return RispostaFinta(FIXTURE.read_bytes())

    assert (
        main(
            [
                "scarica",
                "--db",
                str(tmp_path / "offerte.db"),
                "--raw-dir",
                str(tmp_path / "raw"),
                "--url",
                URL,
                "--parametri",
                str(CSV),
                "--fornitori",
                str(FORNITORI),
                "--snapshot",
                "2026-10-14",
            ],
            apri=apri,
        )
        == 0
    )
    esito = _output(capsys)
    assert esito["n_parametri"] == 6
    assert esito["n_fornitori"] == 2
    assert richieste == [URL]


def test_scarica_senza_export_fornitori_prosegue_con_avviso(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "offerte.db"
    raw = tmp_path / "raw"
    csv_url = url_parametri("2026-10-14")
    apri, richieste = rete_per_url(
        {
            URL: FIXTURE.read_bytes(),
            csv_url: CSV.read_bytes(),
            URL_PAGINA: b"<html>nessun link export</html>",
        }
    )
    assert (
        main(
            [
                "scarica",
                "--db",
                str(db),
                "--raw-dir",
                str(raw),
                "--url",
                URL,
                "--snapshot",
                "2026-10-14",
            ],
            apri=apri,
        )
        == 0
    )
    esito = _output(capsys)
    assert esito["esito"] == "ok"
    assert esito["n_fornitori"] == 0
    note = esito["note"]
    assert isinstance(note, list)
    assert any("fornitori non scaricati" in str(voce) for voce in note)
    assert richieste == [URL, csv_url, URL_PAGINA]
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT count(*) FROM fornitore").fetchone() == (0,)


def test_locale_con_fornitori(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "offerte.db"
    assert (
        main(
            [
                "locale",
                "--db",
                str(db),
                "--raw",
                str(FIXTURE),
                "--fornitori",
                str(FORNITORI),
                "--snapshot",
                "2026-10-14",
            ]
        )
        == 0
    )
    esito = _output(capsys)
    assert esito["esito"] == "ok"
    assert esito["n_fornitori"] == 2
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT count(*) FROM fornitore").fetchone() == (2,)


def test_scarica_non_fa_nulla_se_lo_sha_non_cambia(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "offerte.db"
    raw = tmp_path / "raw"
    contenuto = FIXTURE.read_bytes()
    argomenti = [
        "scarica",
        "--db",
        str(db),
        "--raw-dir",
        str(raw),
        "--url",
        URL,
        "--parametri",
        str(CSV),
        "--snapshot",
        "2026-10-14",
    ]
    assert main(argomenti, apri=rete_finta(contenuto)) == 0
    capsys.readouterr()

    assert main(argomenti, apri=rete_finta(contenuto)) == 0
    esito = _output(capsys)
    assert esito["esito"] == "non_modificato"
    assert esito["sha256"] == hashlib.sha256(contenuto).hexdigest()

    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT count(*) FROM etl_run").fetchone() == (1,)
        assert conn.execute("SELECT count(*) FROM offerta").fetchone() == (1,)


def test_scarica_url_non_ammesso(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        main(
            [
                "scarica",
                "--db",
                str(tmp_path / "offerte.db"),
                "--raw-dir",
                str(tmp_path / "raw"),
                "--url",
                "https://example.com/opendata.xml",
            ],
            apri=rete_finta(b"x"),
        )
        == 1
    )
    errore = json.loads(capsys.readouterr().err)
    assert errore["codice"] == "url_non_ammesso"


def test_pun_carica_da_file_locale_e_non_duplica(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "offerte.db"
    argomenti = ["pun", "--db", str(db), "--file", str(PUN)]

    assert main(argomenti) == 0
    esito = _output(capsys)
    assert esito["esito"] == "ok"
    assert esito["serie"] == "PUN_MENSILE"
    assert esito["n_righe"] == 4
    assert esito["n_scartate"] == 1
    assert esito["prima"] == "2020-01-01"
    assert esito["ultima"] == "2022-10-01"
    assert esito["sorgente"] == str(PUN)
    assert esito["sha256"] is None

    assert main(argomenti) == 0
    capsys.readouterr()
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT count(*) FROM pun").fetchone() == (4,)


def test_pun_scarica_placet_e_salva_il_raw(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "offerte.db"
    raw = tmp_path / "raw"
    contenuto = PUN_PLACET.read_bytes()
    apri, richieste = rete_per_url({URL_PAGINA_PLACET: PAGINA_PLACET, URL_PLACET: contenuto})

    assert main(["pun", "--db", str(db), "--raw-dir", str(raw)], apri=apri) == 0

    esito = _output(capsys)
    assert esito["esito"] == "ok"
    assert esito["n_righe"] == 4
    assert esito["prima"] == "2021-06-01"
    assert esito["ultima"] == "2026-11-01"
    assert esito["sha256"] == hashlib.sha256(contenuto).hexdigest()
    assert richieste == [URL_PAGINA_PLACET, URL_PLACET]
    assert (raw / oggi() / nome_file_raw(oggi())).read_bytes() == contenuto
    assert esito["sorgente"] == str(raw / oggi() / nome_file_raw(oggi()))


def test_pun_scarica_un_csv_diretto_con_url(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "offerte.db"
    raw = tmp_path / "raw"
    contenuto = PUN.read_bytes()
    url = "https://www.arera.it/fileadmin/allegati/consumatori/offerte_placet/pun.csv"

    argomenti = ["pun", "--db", str(db), "--raw-dir", str(raw), "--url", url]
    assert main(argomenti, apri=rete_finta(contenuto)) == 0

    esito = _output(capsys)
    assert esito["esito"] == "ok"
    assert esito["n_righe"] == 4
    nome = nome_file_raw(oggi(), estensione=".csv")
    assert (raw / oggi() / nome).read_bytes() == contenuto


def test_pun_pagina_placet_senza_link(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    apri, _ = rete_per_url({URL_PAGINA_PLACET: b"<html>nessun link</html>"})

    assert main(["pun", "--db", str(tmp_path / "offerte.db")], apri=apri) == 1
    errore = json.loads(capsys.readouterr().err)
    assert errore["codice"] == "fonte_pun_non_valida"


def test_pun_file_non_valido(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    percorso = tmp_path / "pun.csv"
    percorso.write_text("nome_parametro;valore;descrizione\r\npcv_a;1;x\r\n", encoding="utf-8")
    assert main(["pun", "--db", str(tmp_path / "offerte.db"), "--file", str(percorso)]) == 1
    errore = json.loads(capsys.readouterr().err)
    assert errore["codice"] == "pun_non_valido"


def test_pun_file_inesistente(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["pun", "--db", str(tmp_path / "offerte.db"), "--file", "/nope/pun.csv"]) == 1
    errore = json.loads(capsys.readouterr().err)
    assert errore["codice"] == "file_non_leggibile"


def test_pun_url_non_ammesso(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        main(
            ["pun", "--db", str(tmp_path / "offerte.db"), "--url", "https://example.com/pun.csv"],
            apri=rete_finta(b"x"),
        )
        == 1
    )
    errore = json.loads(capsys.readouterr().err)
    assert errore["codice"] == "url_non_ammesso"


def test_pun_aggiorna_con_swap_e_preserva_le_offerte(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Il PUN passa dallo stesso percorso atomico dell'ETL: il DB si riscrive solo se ok."""
    db = tmp_path / "offerte.db"
    assert main(["locale", "--db", str(db), "--raw", str(FIXTURE), "--snapshot", "2026-10-14"]) == 0
    capsys.readouterr()

    assert main(["pun", "--db", str(db), "--file", str(PUN)]) == 0
    capsys.readouterr()

    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT count(*) FROM offerta").fetchone() == (1,)
        assert conn.execute("SELECT count(*) FROM pun").fetchone() == (4,)
    assert (tmp_path / "offerte.db.prev").is_file()
    assert not (tmp_path / "offerte.db.new").exists()


def test_pun_non_tocca_il_db_in_caso_di_errore(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "offerte.db"
    assert main(["locale", "--db", str(db), "--raw", str(FIXTURE), "--snapshot", "2026-10-14"]) == 0
    capsys.readouterr()
    assert main(["pun", "--db", str(db), "--file", str(PUN)]) == 0
    capsys.readouterr()

    with sqlite3.connect(db) as conn:
        offerte_prima = conn.execute("SELECT count(*) FROM offerta").fetchone()[0]
        pun_prima = conn.execute("SELECT count(*) FROM pun").fetchone()[0]
    assert offerte_prima == 1
    assert pun_prima == 4

    rotto = tmp_path / "rotto.csv"
    rotto.write_text("nome;valore\r\nx;1\r\n", encoding="utf-8")
    assert main(["pun", "--db", str(db), "--file", str(rotto)]) == 1
    assert json.loads(capsys.readouterr().err)["codice"] == "pun_non_valido"

    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT count(*) FROM offerta").fetchone()[0] == offerte_prima
        assert conn.execute("SELECT count(*) FROM pun").fetchone()[0] == pun_prima
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert not (tmp_path / "offerte.db.new").exists()
