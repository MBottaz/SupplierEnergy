"""Datasette hooks for the `offerte_attive` table.

- `render_cell` on `nome`: safe link to the offer page, with display and URL
  fallbacks, escaping seller-provided text and rejecting non-http(s) schemes.
  JSON output bypasses cell rendering and is unchanged.
- `extra_template_vars`: live `snapshot_date` and `n_offerte_attive` read from
  `stato` so the table template can show the public snapshot sentence.
"""

from __future__ import annotations

import html
import importlib
from collections.abc import Callable
from typing import Any
from urllib.parse import urlsplit

TABLE = "offerte_attive"
COLUMN = "nome"


def _hookimpl(function: Callable[..., Any]) -> Callable[..., Any]:
    """Apply Datasette's marker when available, including in local tests."""
    try:
        datasette = importlib.import_module("datasette")
    except ModuleNotFoundError:
        return function
    datasette.hookimpl(function)
    return function


def _markupsafe() -> Any | None:
    try:
        return importlib.import_module("markupsafe")
    except ModuleNotFoundError:
        return None


def _escape(value: Any) -> Any:
    markupsafe = _markupsafe()
    if markupsafe is not None:
        return markupsafe.escape(str(value))
    return html.escape(str(value), quote=True)


def _html(value: str) -> Any:
    markupsafe = _markupsafe()
    if markupsafe is not None:
        return markupsafe.Markup(value)
    return value


def _column(row: Any, name: str) -> Any:
    try:
        return row[name]
    except (KeyError, IndexError, TypeError):
        return None


def _non_empty(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value)
    return text if text.strip() else None


def display_name(row: Any, value: Any = None) -> str:
    """Display `nome`, falling back to seller name and offer code."""
    for candidate in (
        value,
        _column(row, "nome"),
        _column(row, "nome_fornitore"),
        _column(row, "cod_offerta"),
    ):
        text = _non_empty(candidate)
        if text is not None:
            return text
    return ""


def safe_url(value: Any) -> str | None:
    """Return the stripped URL only when it is an absolute http(s) URL."""
    text = _non_empty(value)
    if text is None:
        return None
    candidate = text.strip()
    parts = urlsplit(candidate)
    if parts.scheme.lower() not in ("http", "https") or not parts.netloc:
        return None
    return candidate


def render_offer_cell(row: Any, value: Any = None) -> Any | None:
    """Render the `nome` cell as escaped text, linked when a URL is safe."""
    text = display_name(row, value)
    if not text:
        return None
    href = None
    for key in ("url_offerta", "url_sito"):
        href = safe_url(_column(row, key))
        if href is not None:
            break
    label = _escape(text)
    if href is None:
        return _html(str(label))
    return _html(f'<a href="{_escape(href)}">{label}</a>')


@_hookimpl
def render_cell(
    row: Any,
    value: Any,
    column: str,
    table: str | None,
    database: str | None,
    datasette: Any,
) -> Any | None:
    if table != TABLE or column != COLUMN:
        return None
    return render_offer_cell(row, value)


def stato_row_vars(row: Any) -> dict[str, Any]:
    """Map one `stato` row to the template variables, date only."""
    snapshot = row["snapshot_date"]
    return {
        "snapshot_date": str(snapshot)[:10],
        "n_offerte_attive": int(row["n_offerte_attive"]),
    }


async def _stato_vars(datasette: Any, database: str) -> dict[str, Any]:
    db = datasette.get_database(database)
    results = await db.execute("SELECT snapshot_date, n_offerte_attive FROM stato LIMIT 1")
    row = results.first()
    if row is None:
        return {}
    return stato_row_vars(row)


@_hookimpl
def extra_template_vars(
    template: Any,
    database: str | None,
    table: str | None,
    columns: Any,
    view_name: str | None,
    request: Any,
    datasette: Any,
) -> Any:
    if view_name != "table" or table != TABLE or not database:
        return {}

    async def load() -> dict[str, Any]:
        return await _stato_vars(datasette, database)

    return load()
