"""Schema SQLite: tabelle, chiavi e vincoli minimi (docs/architecture/database.md)."""

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from etl.db import apri_db

COLONNE_ATTESE: dict[str, tuple[str, ...]] = {
    "offerta": (
        "piva",
        "cod_offerta",
        "nome",
        "descrizione",
        "tipo_mercato",
        "offerta_singola",
        "tipo_cliente",
        "tipo_offerta",
        "tipologia_att_contr",
        "durata",
        "garanzie",
        "idx_prezzo_energia",
        "data_inizio",
        "data_fine",
        "modalita_pagamento",
        "tipo_dispacciamento",
        "url_sito",
        "url_offerta",
        "telefono",
        "extra_json",
        "snapshot_date",
    ),
    "componente": (
        "piva",
        "cod_offerta",
        "nome",
        "descrizione",
        "tipologia",
        "macroarea",
        "fascia",
        "prezzo",
        "unita_misura",
        "extra_json",
    ),
    "condizione": ("piva", "cod_offerta", "tipologia", "descrizione", "limitante"),
    "sconto": (
        "piva",
        "cod_offerta",
        "posizione",
        "nome",
        "descrizione",
        "validita",
        "iva_sconto",
        "condizione_applicazione",
        "condizione_descrizione",
        "periodo_durata",
        "periodo_mese_validita",
        "periodo_valido_fino",
        "extra_json",
    ),
    "sconto_prezzo": (
        "piva",
        "cod_offerta",
        "sconto_posizione",
        "posizione",
        "tipologia",
        "unita_misura",
        "prezzo",
        "valido_da",
        "valido_fino",
        "extra_json",
    ),
    "codifica": ("dominio", "codice", "descrizione"),
    "fornitore": ("piva", "ragione_sociale"),
    "parametro": ("nome", "valore", "descrizione", "riferimento"),
    "pun": ("data", "valore_eur_mwh", "serie"),
    "etl_run": (
        "id",
        "inizio",
        "fine",
        "esito",
        "sorgente",
        "sha256",
        "n_offerte",
        "percorsi_sconosciuti",
        "note",
    ),
    "offerte_attive": (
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
    ),
    "stato": (
        "snapshot_date",
        "n_offerte_attive",
        "ultimo_pun_mese",
        "ultimo_pun_eur_kwh",
        "lambda_perdite",
        "fonte",
    ),
}


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    connessione = apri_db(tmp_path / "offerte.db")
    yield connessione
    connessione.close()


def test_tabelle_e_colonne(conn: sqlite3.Connection) -> None:
    righe = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
    ).fetchall()
    assert {riga["name"] for riga in righe} == set(COLONNE_ATTESE)

    for tabella, attese in COLONNE_ATTESE.items():
        presenti = tuple(
            riga["name"] for riga in conn.execute(f"PRAGMA table_info({tabella})").fetchall()
        )
        assert presenti == attese, tabella


def test_indice_offerte_attive_fornitore(conn: sqlite3.Connection) -> None:
    indici = {riga["name"] for riga in conn.execute("PRAGMA index_list(offerte_attive)").fetchall()}
    assert "idx_offerte_attive_fornitore" in indici
    colonne = conn.execute("PRAGMA index_info(idx_offerte_attive_fornitore)").fetchall()
    assert [riga["name"] for riga in colonne] == ["nome_fornitore"]


def test_chiavi_primarie(conn: sqlite3.Connection) -> None:
    chiavi = {
        tabella: tuple(
            riga["name"]
            for riga in conn.execute(f"PRAGMA table_info({tabella})").fetchall()
            if riga["pk"]
        )
        for tabella in COLONNE_ATTESE
    }
    assert chiavi["offerta"] == ("piva", "cod_offerta")
    assert chiavi["codifica"] == ("dominio", "codice")
    assert chiavi["fornitore"] == ("piva",)
    assert chiavi["parametro"] == ("nome", "riferimento")
    assert chiavi["pun"] == ("data", "serie")
    assert chiavi["etl_run"] == ("id",)
    assert chiavi["componente"] == ()
    assert chiavi["condizione"] == ()
    assert chiavi["sconto"] == ("piva", "cod_offerta", "posizione")
    assert chiavi["sconto_prezzo"] == ("piva", "cod_offerta", "sconto_posizione", "posizione")
    assert chiavi["offerte_attive"] == ("piva", "cod_offerta")
    assert chiavi["stato"] == ("snapshot_date",)


def test_offerta_richiede_chiave_e_snapshot(conn: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO offerta (piva, cod_offerta) VALUES ('1', 'x')")


def test_extra_json_deve_essere_json(conn: sqlite3.Connection) -> None:
    conn.execute(
        "INSERT INTO offerta (piva, cod_offerta, snapshot_date) VALUES ('1', 'x', '2026-10-14')"
    )
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE offerta SET extra_json = 'non-json' WHERE cod_offerta = 'x'")


def test_componente_orfano_rifiutato(conn: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO componente (piva, cod_offerta, nome) VALUES ('1', 'assente', 'SPREAD')"
        )


def test_apri_db_e_ricreabile(tmp_path: Path) -> None:
    percorso = tmp_path / "offerte.db"
    apri_db(percorso).close()
    apri_db(percorso).close()  # idempotente: nessun errore la seconda volta
    assert percorso.exists()


def test_sconto_prezzo_cascade_sull_offerta(conn: sqlite3.Connection) -> None:
    conn.execute(
        "INSERT INTO offerta (piva, cod_offerta, snapshot_date) VALUES ('1', 'x', '2026-10-14')"
    )
    conn.execute(
        "INSERT INTO sconto (piva, cod_offerta, posizione, nome) VALUES ('1', 'x', 1, 'Sconto')"
    )
    conn.execute(
        "INSERT INTO sconto_prezzo (piva, cod_offerta, sconto_posizione, posizione, prezzo)"
        " VALUES ('1', 'x', 1, 1, 6.0)"
    )
    conn.execute("DELETE FROM offerta WHERE piva = '1' AND cod_offerta = 'x'")
    assert conn.execute("SELECT count(*) FROM sconto").fetchone()[0] == 0
    assert conn.execute("SELECT count(*) FROM sconto_prezzo").fetchone()[0] == 0


def test_sconto_prezzo_orfano_rifiutato(conn: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO sconto_prezzo (piva, cod_offerta, sconto_posizione, posizione)"
            " VALUES ('1', 'x', 1, 1)"
        )
