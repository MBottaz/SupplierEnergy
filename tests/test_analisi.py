"""Analisi strutturata della distribuzione geografica delle offerte."""

from __future__ import annotations

import json
from pathlib import Path

from offerte.analisi import distribuzione_geografica
from offerte.db import apri_db
from tests.fixture_db import crea_db, offerta


def test_distribuzione_geografica_separa_il_livello_piu_specifico(tmp_path: Path) -> None:
    db = crea_db(
        tmp_path / "offerte.db",
        [
            offerta("1", "N", data_fine="2026-12-31T00:00:00+01:00"),
            offerta(
                "1",
                "R",
                data_fine="2026-12-31T00:00:00+01:00",
                zone={"REGIONE": "03"},
            ),
            offerta(
                "1",
                "P",
                data_fine="2026-12-31T00:00:00+01:00",
                zone={"PROVINCIA": "015"},
            ),
            offerta(
                "1",
                "RP",
                data_fine="2026-12-31T00:00:00+01:00",
                zone={"REGIONE": "03", "PROVINCIA": "015"},
            ),
            offerta(
                "1",
                "C",
                data_fine="2026-12-31T00:00:00+01:00",
                zone={"COMUNE": "015146"},
            ),
            offerta(
                "1",
                "PC",
                data_fine="2026-12-31T00:00:00+01:00",
                zone={"PROVINCIA": "015", "COMUNE": "015146"},
            ),
            offerta("1", "SCADUTA", data_fine="2020-01-01T00:00:00+01:00"),
        ],
    )

    with apri_db(db) as conn:
        risultato = distribuzione_geografica(conn, data_riferimento="2026-10-15")

    assert risultato["numero_offerte"] == 6
    assert risultato["solo_valide"] is True
    assert risultato["data_riferimento"] == "2026-10-15"
    assert [(r["livello"], r["numero_offerte"]) for r in risultato["livelli"]] == [
        ("nazionale", 1),
        ("regionale", 1),
        ("provinciale", 2),
        ("comunale", 2),
    ]
    assert [r["numero_offerte"] for r in risultato["presenza_zone"]] == [2, 3, 2]
    assert sum(r["quota"] for r in risultato["livelli"]) == 1.0
    assert risultato["dati_aggiornati_al"] == "2026-10-14"
    json.dumps(risultato)


def test_distribuzione_geografica_puo_includere_le_scadute(tmp_path: Path) -> None:
    db = crea_db(
        tmp_path / "offerte.db",
        [
            offerta("1", "N", data_fine="2020-01-01T00:00:00+01:00"),
            offerta("1", "R", zone={"REGIONE": "03"}),
        ],
    )

    with apri_db(db) as conn:
        risultato = distribuzione_geografica(conn, solo_valide=False)

    assert risultato["numero_offerte"] == 2
    assert risultato["solo_valide"] is False
    assert risultato["data_riferimento"] is None
    assert [r["numero_offerte"] for r in risultato["livelli"]] == [1, 1, 0, 0]
