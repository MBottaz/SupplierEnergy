# `pun` MCP tool

Depends on: —
Open questions: Q1, Q5

## What
`pun(da, a, aggregazione="mensile")`: read the `pun` table over a date range.
Only the `PUN_MENSILE` series is available. It is the index declared by the
offers with `IDX_PREZZO_ENERGIA` `12`; the Portale's own estimate uses forward
quotations, so the tool description must say "scenario index" and carry the
series' freshness (last month loaded vs. today, Q1).

## Done when
- Shared library function + MCP tool with bounded output, structured errors and
  explicit units (`_eur_mwh`); an empty range is an empty list, not an error.
- Contract documented in `docs/`; tests and `just check` pass.
