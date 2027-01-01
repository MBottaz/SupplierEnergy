"""Configurazione dei percorsi runtime per l'ETL."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from etl import config
from etl.__main__ import main

FIXTURE_XML = Path(__file__).parent / "fixtures" / "offerta_estratto.xml"
FIXTURE_CSV = Path(__file__).parent / "fixtures" / "PO_Parametri_Mercato_Libero_E_20261014.csv"
FIXTURE_FORNITORI = Path(__file__).parent / "fixtures" / "arera_venditori_estratto.zip"


def test_etl_usa_i_percorsi_runtime_dall_ambiente(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "db" / "attivo.db"
    parametri = tmp_path / "PO_Parametri_Mercato_Libero_E_20261014.csv"
    parametri.write_bytes(FIXTURE_CSV.read_bytes())
    monkeypatch.setenv("OFFERTE_DB", str(db))
    monkeypatch.setenv("OFFERTE_PARAMETRI", str(parametri))
    monkeypatch.setenv("OFFERTE_FORNITORI", str(FIXTURE_FORNITORI))

    assert main(["locale", "--raw", str(FIXTURE_XML), "--snapshot", "2026-10-14"]) == 0

    risultato: dict[str, Any] = json.loads(capsys.readouterr().out)
    assert risultato["esito"] == "ok"
    assert risultato["n_parametri"] == 6
    assert risultato["n_fornitori"] == 2
    assert db.is_file()
    assert not (tmp_path / "db" / "attivo.db.new").exists()


def test_ambiente_configura_db_raw_e_parametri(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OFFERTE_DB", "/srv/offerte/db/attivo.db")
    monkeypatch.setenv("OFFERTE_RAW_DIR", "/srv/offerte/raw")
    monkeypatch.setenv("OFFERTE_PARAMETRI", "/srv/offerte/parametri.csv")
    monkeypatch.setenv("OFFERTE_FORNITORI", "/srv/offerte/fornitori.zip")
    monkeypatch.setenv("OFFERTE_STATO_FILE", "/srv/offerte/stato/stato.txt")

    assert config.percorso_db_da_ambiente() == Path("/srv/offerte/db/attivo.db")
    assert config.percorso_raw_da_ambiente() == Path("/srv/offerte/raw")
    assert config.percorso_parametri_da_ambiente() == Path("/srv/offerte/parametri.csv")
    assert config.percorso_fornitori_da_ambiente() == Path("/srv/offerte/fornitori.zip")
    assert config.percorso_stato_da_ambiente(Path("/srv/offerte/db/attivo.db")) == Path(
        "/srv/offerte/stato/stato.txt"
    )
    monkeypatch.delenv("OFFERTE_STATO_FILE")
    assert config.percorso_stato_da_ambiente(Path("/srv/offerte/db/attivo.db")) == Path(
        "/srv/offerte/db/stato.txt"
    )
