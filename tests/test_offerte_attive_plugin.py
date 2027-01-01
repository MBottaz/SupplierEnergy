"""The `offerte_attive` Datasette plugin renders safe links and live stato vars."""

from __future__ import annotations

import asyncio
from typing import Any

from deploy.datasette.plugins import offerte_attive


def _cell(row: dict[str, Any], value: Any = None) -> Any:
    return offerte_attive.render_cell(
        row=row,
        value=row.get("nome") if value is None else value,
        column="nome",
        table="offerte_attive",
        database="offerte",
        datasette=None,
    )


def test_nome_is_linked_to_url_offerta() -> None:
    html = str(
        _cell(
            {
                "nome": "Luce Casa",
                "nome_fornitore": "Fornitore",
                "cod_offerta": "C1",
                "url_offerta": "https://example.test/offerta",
                "url_sito": "https://example.test/",
            }
        )
    )

    assert html == '<a href="https://example.test/offerta">Luce Casa</a>'


def test_display_fallbacks_to_fornitore_then_cod_offerta() -> None:
    fornitore = str(
        _cell(
            {
                "nome": "",
                "nome_fornitore": "Fornitore Uno",
                "cod_offerta": "C1",
                "url_offerta": "https://example.test/offerta",
            }
        )
    )
    codice = str(
        _cell(
            {
                "nome": None,
                "nome_fornitore": "   ",
                "cod_offerta": "COD-9",
                "url_offerta": "https://example.test/offerta",
            }
        )
    )

    assert ">Fornitore Uno</a>" in fornitore
    assert ">COD-9</a>" in codice


def test_url_fallbacks_to_url_sito_then_plain_text() -> None:
    sito = str(
        _cell(
            {
                "nome": "Luce",
                "cod_offerta": "C1",
                "url_offerta": "",
                "url_sito": "https://example.test/sito",
            }
        )
    )
    testo = str(
        _cell(
            {
                "nome": "Luce",
                "cod_offerta": "C1",
                "url_offerta": None,
                "url_sito": None,
            }
        )
    )

    assert sito == '<a href="https://example.test/sito">Luce</a>'
    assert testo == "Luce"


def test_rejects_non_http_schemes() -> None:
    fallback = str(
        _cell(
            {
                "nome": "Luce",
                "cod_offerta": "C1",
                "url_offerta": "javascript:alert(1)",
                "url_sito": "https://example.test/sito",
            }
        )
    )
    unsafe = str(
        _cell(
            {
                "nome": "Luce",
                "cod_offerta": "C1",
                "url_offerta": "data:text/html,<script>",
                "url_sito": "//example.test/relative",
            }
        )
    )

    assert fallback == '<a href="https://example.test/sito">Luce</a>'
    assert unsafe == "Luce"
    assert "javascript:" not in str(_cell({"nome": "Luce", "url_offerta": "javascript:alert(1)"}))


def test_escapes_untrusted_seller_text_and_url() -> None:
    html = str(
        _cell(
            {
                "nome": '<script>alert("x")</script> & Co',
                "cod_offerta": "C1",
                "url_offerta": 'https://example.test/?a="b"&c=<d>',
            }
        )
    )

    assert "<script" not in html
    assert "&lt;script&gt;" in html
    assert "&amp; Co" in html
    assert "a=&quot;b&quot;&amp;c=&lt;d&gt;" in html


def test_other_tables_and_columns_are_untouched() -> None:
    row = {"nome": "Luce", "url_offerta": "https://example.test/"}

    assert (
        offerte_attive.render_cell(
            row=row,
            value="Luce",
            column="nome",
            table="offerta",
            database="offerte",
            datasette=None,
        )
        is None
    )
    assert (
        offerte_attive.render_cell(
            row=row,
            value="Luce",
            column="nome_fornitore",
            table="offerte_attive",
            database="offerte",
            datasette=None,
        )
        is None
    )


class _Results:
    def __init__(self, row: dict[str, Any] | None) -> None:
        self._row = row

    def first(self) -> dict[str, Any] | None:
        return self._row


class _Database:
    def __init__(self, row: dict[str, Any] | None) -> None:
        self._row = row
        self.sql: list[str] = []

    async def execute(self, sql: str) -> _Results:
        self.sql.append(sql)
        return _Results(self._row)


class _Datasette:
    def __init__(self, row: dict[str, Any] | None) -> None:
        self.database = _Database(row)

    def get_database(self, name: str) -> _Database:
        assert name == "offerte"
        return self.database


def test_extra_template_vars_reads_live_stato_date_only() -> None:
    datasette = _Datasette({"snapshot_date": "2026-10-14T05:00:00+02:00", "n_offerte_attive": 123})
    hook = offerte_attive.extra_template_vars(
        template="table.html",
        database="offerte",
        table="offerte_attive",
        columns=[],
        view_name="table",
        request=None,
        datasette=datasette,
    )

    assert asyncio.run(hook) == {
        "snapshot_date": "2026-10-14",
        "n_offerte_attive": 123,
    }
    assert "FROM stato" in datasette.database.sql[0]
    assert "SELECT" in datasette.database.sql[0].upper()


def test_extra_template_vars_ignores_other_tables() -> None:
    datasette = _Datasette({"snapshot_date": "2026-10-14", "n_offerte_attive": 1})

    for table in ("stato", "offerta"):
        assert (
            offerte_attive.extra_template_vars(
                template="table.html",
                database="offerte",
                table=table,
                columns=[],
                view_name="table",
                request=None,
                datasette=datasette,
            )
            == {}
        )
    assert datasette.database.sql == []
