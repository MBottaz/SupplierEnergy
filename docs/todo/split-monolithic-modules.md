# Split monolithic CLI and ETL modules

Depends on: —
Open questions: TD4

## What
`etl/__main__.py` mixes argument parsing, command dispatch, downloads and JSON
output; `etl/esegui.py` mixes orchestration with validation, history copying and
atomic swap helpers. Split them into small modules with one responsibility each,
keeping the public `python -m etl` behaviour and `EsitoEsecuzione`/`esegui`
entry points unchanged.

## Done when
- CLI parsing/dispatch, command handlers, output, validation, history and swap
  live in separate modules; `__main__.py` is only the entry point.
- Existing CLI, ETL, lock and PUN tests pass without changing behaviour; TD4 is
  removed from `docs/open_questions.md`.
- `just check` passes.
