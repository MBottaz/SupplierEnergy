"""Tabelle decisionali materializzate dall'ETL: `offerte_attive` e `stato`."""

from __future__ import annotations

import io
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import cast

import pytest

from etl.caricamento import carica_offerte
from etl.codifiche import DECODIFICHE
from etl.db import apri_db
from etl.decisionale import materializza_decisionale
from etl.esegui import esegui, esegui_pun
from etl.fornitori import carica_fornitori

FIXTURE_CSV = Path(__file__).parent / "fixtures" / "PO_Parametri_Mercato_Libero_E_20261014.csv"
FIXTURE_FORNITORI = Path(__file__).parent / "fixtures" / "arera_venditori_estratto.zip"
FIXTURE_PUN = Path(__file__).parent / "fixtures" / "pun_storico_estratto.csv"
SNAPSHOT = "2026-10-14"
FONTE = "Portale Offerte (Acquirente Unico), sezione Open data; PUN: ARERA (PLACET), CC BY-SA 4.0"

TESTA = "<ListaOfferteMercatoLibero>"
CODA = "</ListaOfferteMercatoLibero>"


def _componente(
    *,
    macroarea: str,
    prezzo: str,
    unita: str,
    fascia: str | None = None,
    tipologia: str = "01",
    nome: str = "Componente",
) -> str:
    fascia_xml = f"<FASCIA_COMPONENTE>{fascia}</FASCIA_COMPONENTE>" if fascia else ""
    return (
        "<ComponenteImpresa>"
        f"<NOME>{nome}</NOME>"
        f"<TIPOLOGIA>{tipologia}</TIPOLOGIA>"
        f"<MACROAREA>{macroarea}</MACROAREA>"
        "<IntervalloPrezzi>"
        f"{fascia_xml}"
        f"<PREZZO>{prezzo}</PREZZO>"
        f"<UNITA_MISURA>{unita}</UNITA_MISURA>"
        "</IntervalloPrezzi>"
        "</ComponenteImpresa>"
    )


def _offerta(
    *,
    piva: str = "00000000001",
    cod: str = "OFFERTA1",
    nome: str = "Offerta di prova",
    tipo_cliente: str = "01",
    tipo_offerta: str = "02",
    tipologia_fasce: str = "03",
    data_fine: str | None = "31/12/2099_23:59:59",
    durata: str = "12",
    idx: str | None = "12",
    domestico_residente: str | None = "03",
    extra: str = "",
    componenti: str = "",
) -> str:
    validita_fine = f"<DATA_FINE>{data_fine}</DATA_FINE>" if data_fine is not None else ""
    indice = (
        f"<RiferimentiPrezzoEnergia><IDX_PREZZO_ENERGIA>{idx}</IDX_PREZZO_ENERGIA></RiferimentiPrezzoEnergia>"
        if idx is not None
        else ""
    )
    dom = (
        f"<DOMESTICO_RESIDENTE>{domestico_residente}</DOMESTICO_RESIDENTE>"
        if domestico_residente is not None
        else ""
    )
    return (
        "<offerta>"
        "<IdentificativiOfferta>"
        f"<PIVA_UTENTE>{piva}</PIVA_UTENTE>"
        f"<COD_OFFERTA>{cod}</COD_OFFERTA>"
        "</IdentificativiOfferta>"
        "<DettaglioOfferta>"
        "<TIPO_MERCATO>01</TIPO_MERCATO>"
        "<OFFERTA_SINGOLA>SI</OFFERTA_SINGOLA>"
        f"<TIPO_CLIENTE>{tipo_cliente}</TIPO_CLIENTE>"
        f"<TIPO_OFFERTA>{tipo_offerta}</TIPO_OFFERTA>"
        f"<NOME_OFFERTA>{nome}</NOME_OFFERTA>"
        f"<DESCRIZIONE>Descrizione {cod}</DESCRIZIONE>"
        f"<DURATA>{durata}</DURATA>"
        "<GARANZIE>NO</GARANZIE>"
        f"{dom}"
        "<Contatti>"
        "<TELEFONO>0123456789</TELEFONO>"
        "<URL_SITO_VENDITORE>https://fornitore.example</URL_SITO_VENDITORE>"
        f"<URL_OFFERTA>https://fornitore.example/{cod}</URL_OFFERTA>"
        "</Contatti>"
        "</DettaglioOfferta>"
        f"{indice}"
        "<ValiditaOfferta>"
        "<DATA_INIZIO>01/01/2026_00:00:00</DATA_INIZIO>"
        f"{validita_fine}"
        "</ValiditaOfferta>"
        "<MetodoPagamento><MODALITA_PAGAMENTO>01</MODALITA_PAGAMENTO></MetodoPagamento>"
        "<TipoPrezzo>"
        f"<TIPOLOGIA_FASCE>{tipologia_fasce}</TIPOLOGIA_FASCE>"
        "</TipoPrezzo>"
        "<Dispacciamento>"
        "<TIPO_DISPACCIAMENTO>01</TIPO_DISPACCIAMENTO>"
        "</Dispacciamento>"
        f"{componenti}"
        f"{extra}"
        "</offerta>"
    )


def _xml(*offerte: str) -> bytes:
    return (TESTA + "".join(offerte) + CODA).encode()


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    connessione = apri_db(tmp_path / "offerte.db")
    yield connessione
    connessione.close()


def _carica(conn: sqlite3.Connection, *offerte: str, snapshot: str = SNAPSHOT) -> int:
    esito = carica_offerte(io.BytesIO(_xml(*offerte)), conn, snapshot_date=snapshot)
    assert esito.offerte_scartate == 0
    return materializza_decisionale(conn, snapshot_date=snapshot)


def _riga(conn: sqlite3.Connection, cod: str) -> sqlite3.Row:
    riga = conn.execute("SELECT * FROM offerte_attive WHERE cod_offerta = ?", (cod,)).fetchone()
    assert riga is not None
    return cast(sqlite3.Row, riga)


def test_fisso_monorario_somma_per_unita_e_decodifica(conn: sqlite3.Connection) -> None:
    componenti = "".join(
        [
            _componente(macroarea="04", fascia="01", prezzo="0.1200", unita="03"),
            _componente(macroarea="06", fascia="01", prezzo="0.0100", unita="03"),
            _componente(macroarea="04", fascia="01", prezzo="0.5000", unita="03", tipologia="02"),
            _componente(macroarea="01", prezzo="144", unita="01"),
            _componente(macroarea="06", prezzo="36", unita="01"),
            _componente(macroarea="04", prezzo="12", unita="02"),
            _componente(macroarea="05", prezzo="30", unita="05"),
            _componente(macroarea="01", prezzo="10", unita="05"),
        ]
    )
    offerta = _offerta(
        cod="FISSO1",
        tipo_cliente="01",
        tipo_offerta="01",
        tipologia_fasce="01",
        idx=None,
        durata="12",
        domestico_residente="03",
        componenti=componenti,
    )
    assert _carica(conn, offerta) == 1

    riga = _riga(conn, "FISSO1")
    assert riga["piva"] == "00000000001"
    assert riga["nome"] == "Offerta di prova"
    assert riga["url_offerta"] == "https://fornitore.example/FISSO1"
    assert riga["url_sito"] == "https://fornitore.example"
    assert riga["tipo_cliente"] == DECODIFICHE["tipo_cliente"]["01"]
    assert riga["tipo_offerta"] == DECODIFICHE["tipo_offerta"]["01"]
    assert riga["struttura_fasce"] == DECODIFICHE["tipologia_fasce"]["01"]
    assert riga["domestico_residente"] == DECODIFICHE["domestico_residente"]["03"]
    assert riga["durata_mesi"] == 12
    assert riga["indice"] is None
    assert riga["coeff_indice"] == pytest.approx(1.0)
    assert riga["prezzo_f1_eur_kwh"] == pytest.approx(0.13)
    assert riga["prezzo_f2_eur_kwh"] is None
    assert riga["prezzo_f3_eur_kwh"] is None
    assert riga["prezzo_f23_eur_kwh"] is None
    assert riga["quota_fissa_eur_anno"] == pytest.approx(180.0)
    assert riga["quota_potenza_eur_kw"] == pytest.approx(12.0)
    assert riga["una_tantum_eur"] == pytest.approx(40.0)
    assert riga["modalita_pagamento"] == DECODIFICHE["modalita_pagamento"]["01"]
    assert riga["ambito_geografico"] == "Nazionale"
    assert riga["sconto_presente"] == 0
    assert riga["tipo_dispacciamento"] == DECODIFICHE["tipo_dispacciamento"]["01"]
    assert riga["data_fine"] == "2099-12-31T23:59:59+01:00"
    assert riga["snapshot_date"] == SNAPSHOT


def test_variabile_triorario_spread_piu_coeff_indice(conn: sqlite3.Connection) -> None:
    coefficiente = (
        "<RiferimentiPrezzoEnergia><COEFFICIENTE>1.1</COEFFICIENTE></RiferimentiPrezzoEnergia>"
    )
    componenti = "".join(
        [
            _componente(macroarea="04", fascia="01", prezzo="0.0100", unita="03"),
            _componente(macroarea="06", fascia="01", prezzo="0.0010", unita="03"),
            _componente(macroarea="04", fascia="02", prezzo="0.0200", unita="03"),
            _componente(macroarea="06", fascia="02", prezzo="0.0010", unita="03"),
            _componente(macroarea="04", fascia="03", prezzo="0.0300", unita="03"),
            _componente(macroarea="06", fascia="03", prezzo="0.0010", unita="03"),
            _componente(macroarea="04", fascia="03", prezzo="0.7000", unita="03", tipologia="02"),
        ]
    )
    offerta = _offerta(
        cod="VARIABILE1",
        tipo_cliente="01",
        tipo_offerta="02",
        tipologia_fasce="03",
        idx="12",
        domestico_residente="01",
        extra=coefficiente,
        componenti=componenti,
    )
    assert _carica(conn, offerta) == 1

    riga = _riga(conn, "VARIABILE1")
    assert riga["tipo_offerta"] == DECODIFICHE["tipo_offerta"]["02"]
    assert riga["struttura_fasce"] == DECODIFICHE["tipologia_fasce"]["03"]
    assert riga["domestico_residente"] == DECODIFICHE["domestico_residente"]["01"]
    assert riga["indice"] == DECODIFICHE["idx_prezzo_energia"]["12"]
    assert riga["coeff_indice"] == pytest.approx(1.1)
    assert riga["prezzo_f1_eur_kwh"] == pytest.approx(0.011)
    assert riga["prezzo_f2_eur_kwh"] == pytest.approx(0.021)
    assert riga["prezzo_f3_eur_kwh"] == pytest.approx(0.031)
    assert riga["prezzo_f23_eur_kwh"] is None


def test_biorario_91_riempie_f23(conn: sqlite3.Connection) -> None:
    componenti = _componente(macroarea="04", fascia="91", prezzo="0.0110", unita="03")
    offerta = _offerta(
        cod="BIORARIO1",
        tipo_cliente="02",
        tipo_offerta="02",
        tipologia_fasce="91",
        componenti=componenti,
    )
    assert _carica(conn, offerta) == 1

    riga = _riga(conn, "BIORARIO1")
    assert riga["tipo_cliente"] == DECODIFICHE["tipo_cliente"]["02"]
    assert riga["struttura_fasce"] == DECODIFICHE["tipologia_fasce"]["91"]
    assert riga["prezzo_f1_eur_kwh"] is None
    assert riga["prezzo_f2_eur_kwh"] is None
    assert riga["prezzo_f3_eur_kwh"] is None
    assert riga["prezzo_f23_eur_kwh"] == pytest.approx(0.011)


def test_ambito_geografico_nazionale_e_decodificato(conn: sqlite3.Connection) -> None:
    nazionale = _offerta(cod="NAZIONALE1", componenti="")
    regionale = _offerta(
        cod="REGIONALE1",
        extra="<ZoneOfferta><REGIONE>03</REGIONE></ZoneOfferta>",
    )
    provinciale = _offerta(
        cod="PROVINCIALE1",
        extra="<ZoneOfferta><PROVINCIA>015</PROVINCIA></ZoneOfferta>",
    )
    assert _carica(conn, nazionale, regionale, provinciale) == 3

    assert _riga(conn, "NAZIONALE1")["ambito_geografico"] == "Nazionale"
    assert _riga(conn, "REGIONALE1")["ambito_geografico"] == "Regioni: Lombardia"
    assert _riga(conn, "PROVINCIALE1")["ambito_geografico"] == "Province: Milano"


def test_sconto_presente(conn: sqlite3.Connection) -> None:
    con_sconto = _offerta(
        cod="SCONTO1",
        extra="<Sconto><NOME>Sconto web</NOME></Sconto>",
    )
    senza_sconto = _offerta(cod="NOSCONTO1")
    assert _carica(conn, con_sconto, senza_sconto) == 2

    assert _riga(conn, "SCONTO1")["sconto_presente"] == 1
    assert _riga(conn, "NOSCONTO1")["sconto_presente"] == 0
    assert conn.execute("SELECT count(*) FROM sconto").fetchone()[0] == 1


def test_offerte_scadute_escluse_e_state_conteggio(conn: sqlite3.Connection) -> None:
    attiva_senza_scadenza = _offerta(cod="SENZA_FINE", data_fine=None)
    attiva_futura = _offerta(cod="FUTURA", data_fine="31/12/2099_23:59:59")
    scaduta = _offerta(cod="SCADUTA", data_fine="10/10/2026_23:59:59")
    assert _carica(conn, attiva_senza_scadenza, attiva_futura, scaduta) == 2

    codici = {riga[0] for riga in conn.execute("SELECT cod_offerta FROM offerte_attive ORDER BY 1")}
    assert codici == {"FUTURA", "SENZA_FINE"}
    assert conn.execute("SELECT count(*) FROM stato").fetchone()[0] == 1
    stato = conn.execute("SELECT * FROM stato").fetchone()
    assert stato["snapshot_date"] == SNAPSHOT
    assert stato["n_offerte_attive"] == 2


def test_stato_valori_di_aggiornamento(conn: sqlite3.Connection) -> None:
    with conn:
        conn.execute(
            "INSERT INTO parametro (nome, valore, descrizione, riferimento)"
            " VALUES ('lambda', '0.100000', 'Coefficiente di perdita di rete', '2026-10-14')"
        )
        conn.execute(
            "INSERT INTO pun (data, valore_eur_mwh, serie)"
            " VALUES ('2026-08-01', 179.999, 'PUN_MENSILE')"
        )
        conn.execute(
            "INSERT INTO pun (data, valore_eur_mwh, serie)"
            " VALUES ('2026-09-01', 207.542, 'PUN_MENSILE')"
        )
        conn.execute(
            "INSERT INTO pun (data, valore_eur_mwh, serie)"
            " VALUES ('2026-10-30', 999.0, 'PUN_GIORNALIERO')"
        )
    assert _carica(conn, _offerta(cod="ATTIVA")) == 1

    stato = conn.execute("SELECT * FROM stato").fetchone()
    assert stato is not None
    assert stato["snapshot_date"] == SNAPSHOT
    assert stato["n_offerte_attive"] == 1
    assert stato["ultimo_pun_mese"] == "2026-09-01"
    assert stato["ultimo_pun_eur_kwh"] == pytest.approx(0.207542)
    assert stato["lambda_perdite"] == pytest.approx(0.1)
    assert stato["fonte"] == FONTE


def test_etl_crea_tabelle_e_indici_prima_dello_swap(tmp_path: Path) -> None:
    raw = tmp_path / "offerte.xml"
    raw.write_bytes(
        _xml(
            _offerta(
                cod="ATTIVA1",
                componenti=_componente(macroarea="04", fascia="01", prezzo="0.12", unita="03"),
            )
        )
    )
    db = tmp_path / "offerte.db"

    esito = esegui(raw, db=db, snapshot_date=SNAPSHOT, parametri=FIXTURE_CSV)

    assert esito.esito == "ok"
    assert not (tmp_path / "offerte.db.new").exists()
    with sqlite3.connect(f"file:{db}?mode=ro", uri=True) as connessione:
        connessione.row_factory = sqlite3.Row
        assert connessione.execute("SELECT count(*) FROM offerte_attive").fetchone()[0] == 1
        stato = connessione.execute("SELECT * FROM stato").fetchone()
        assert stato is not None
        assert stato["n_offerte_attive"] == 1
        assert stato["lambda_perdite"] == pytest.approx(0.1)
        assert stato["ultimo_pun_mese"] is None
        assert stato["fonte"] == FONTE
        indici = {
            riga["name"]
            for riga in connessione.execute("PRAGMA index_list(offerte_attive)").fetchall()
        }
        assert {
            "idx_offerte_attive_cliente_offerta",
            "idx_offerte_attive_fasce",
            "idx_offerte_attive_ambito",
            "idx_offerte_attive_prezzo_f1",
            "idx_offerte_attive_fornitore",
        } <= indici

    esegui_pun(FIXTURE_PUN, db=db)
    with sqlite3.connect(f"file:{db}?mode=ro", uri=True) as connessione:
        connessione.row_factory = sqlite3.Row
        stato = connessione.execute("SELECT * FROM stato").fetchone()
        assert stato is not None
        assert stato["ultimo_pun_mese"] == "2022-10-01"
        assert stato["ultimo_pun_eur_kwh"] == pytest.approx(0.2115)


def test_errore_etl_non_tocca_le_tabelle_decisionali(tmp_path: Path) -> None:
    raw = tmp_path / "offerte.xml"
    raw.write_bytes(_xml(_offerta(cod="ATTIVA1")))
    db = tmp_path / "offerte.db"
    esegui(raw, db=db, snapshot_date=SNAPSHOT, parametri=FIXTURE_CSV)

    rotto = tmp_path / "rotto.xml"
    rotto.write_bytes(_xml(_offerta(cod="ATTIVA2"))[:200])
    esito = esegui(rotto, db=db, snapshot_date="2026-10-15", parametri=FIXTURE_CSV)

    assert esito.esito == "errore"
    with sqlite3.connect(f"file:{db}?mode=ro", uri=True) as connessione:
        assert connessione.execute("SELECT count(*) FROM offerte_attive").fetchone()[0] == 1
        assert connessione.execute("SELECT snapshot_date FROM stato").fetchone()[0] == SNAPSHOT


def test_nome_fornitore_dall_export_con_piva_sconosciuta_a_null(
    conn: sqlite3.Connection,
) -> None:
    assert carica_fornitori(conn, FIXTURE_FORNITORI).n_fornitori == 2
    con_nome = _offerta(
        piva="01244170526",
        cod="CON_NOME",
        componenti=_componente(macroarea="04", fascia="01", prezzo="0.12", unita="03"),
    )
    senza_nome = _offerta(
        piva="99999999999",
        cod="SENZA_NOME",
        componenti=_componente(macroarea="04", fascia="01", prezzo="0.13", unita="03"),
    )
    assert _carica(conn, con_nome, senza_nome) == 2

    riga = _riga(conn, "CON_NOME")
    assert riga["nome_fornitore"] == "+Energia S.p.A."
    assert riga["piva"] == "01244170526"
    assert riga["url_sito"] == "https://fornitore.example"

    sconosciuta = _riga(conn, "SENZA_NOME")
    assert sconosciuta["nome_fornitore"] is None
    assert sconosciuta["piva"] == "99999999999"
    assert sconosciuta["url_sito"] == "https://fornitore.example"


def test_etl_carica_fornitori_e_riconosce_file_non_valido(tmp_path: Path) -> None:
    raw = tmp_path / "offerte.xml"
    raw.write_bytes(_xml(_offerta(piva="01244170526", cod="ATTIVA1")))
    db = tmp_path / "offerte.db"
    esito = esegui(
        raw,
        db=db,
        snapshot_date=SNAPSHOT,
        parametri=FIXTURE_CSV,
        fornitori=FIXTURE_FORNITORI,
    )
    assert esito.esito == "ok"
    assert esito.n_fornitori == 2
    with sqlite3.connect(f"file:{db}?mode=ro", uri=True) as connessione:
        connessione.row_factory = sqlite3.Row
        riga = connessione.execute(
            "SELECT nome_fornitore, piva, url_sito FROM offerte_attive"
        ).fetchone()
        assert riga is not None
        assert riga["nome_fornitore"] == "+Energia S.p.A."
        assert riga["piva"] == "01244170526"
        assert riga["url_sito"] == "https://fornitore.example"

    rotto = tmp_path / "fornitori.zip"
    rotto.write_text("non è uno zip")
    errore = esegui(
        raw,
        db=tmp_path / "altro.db",
        snapshot_date=SNAPSHOT,
        parametri=FIXTURE_CSV,
        fornitori=rotto,
    )
    assert errore.esito == "errore"
    assert errore.codice == "fornitori_non_validi"
    assert not (tmp_path / "altro.db").exists()
