# Remove the unused `offerte` package

Done: 2026-12-31

Depends on: remove-mcp-server
Open questions: —

## What
Move the three ETL environment helpers (`OFFERTE_DB`, `OFFERTE_RAW_DIR`,
`OFFERTE_PARAMETRI`) from `offerte/config.py` into `etl/`, and preserve only
the static ISTAT region/province code-to-name dicts from `offerte/zone.py` if
needed by `offerte-decision-table`. Delete the rest of `offerte/` (`ricerca.py`,
`zone.py`, `analisi.py`, `db.py`, `errori.py`, `config.py`) and their tests.

## Done when
- `etl/` has zero imports from `offerte`; the `offerte/` directory and its tests
  are gone.
- `pyproject.toml` (`mypy` targets), `Dockerfile`, `justfile` and `docs/` no
  longer reference `offerte/`.
- `just check` passes.
