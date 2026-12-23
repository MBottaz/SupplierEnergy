# `dettaglio_offerta` MCP tool

Depends on: —
Open questions: —

## What
`dettaglio_offerta(piva, cod_offerta)`: full detail of one offer (offer row,
components, conditions, decoded codes), accepting the stable identifiers returned
by `cerca_offerte`.

## Done when
- Shared library function + MCP tool with structured errors (offer not found,
  invalid input) and untrusted seller text marked.
- Contract documented in `docs/`; tests and `just check` pass.
