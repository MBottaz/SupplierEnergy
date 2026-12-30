# `confronta_offerte` MCP tool

Depends on: calc-stima-energia
Open questions: —

## What
`confronta_offerte(tipo_cliente, consumo_annuo_kwh, potenza_kw, residente?,
ripartizione_fasce?, tipo_prezzo?, pun_scenario_eur_mwh?, cod_offerte?, n=10)`
→ ranking with `costo_annuo_eur`, `dettaglio_componenti`, `ipotesi`,
`non_calcolabili`, `dati_aggiornati_al`, `avvertenze`. `potenza_kw` and
`residente` are required by the regulated components (BTA band, excise, VAT) and
by the power charges. MCP stays a thin adapter over the shared function.

## Done when
- Shared library function + MCP tool, with the same validation/limits/errors
  pattern as `cerca_offerte` (`n` ≤ 25, hard limits, structured errors, output
  schema); `non_calcolabili` lists the excluded offers with their reason code.
- Contract document in `docs/`; tests and `just check` pass.
