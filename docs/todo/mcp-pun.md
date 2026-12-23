# `pun` MCP tool

Depends on: —
Open questions: —

## What
`pun(da, a, aggregazione="mensile")`: read the `pun` table over a date range.
Only the `PUN_MENSILE` series is available.

## Done when
- Shared library function + MCP tool with bounded output, structured errors and
  explicit units (`_eur_mwh`).
- Contract documented in `docs/`; tests and `just check` pass.
