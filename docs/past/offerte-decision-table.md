# Materialize active decision table and status table

Done: 2026-12-31 (commit 059cb61)
Outcome: `etl/decisionale.py` materializes indexed `offerte_attive` and 1-row
`stato` inside `offerte.db.new` before the swap, decoded from `etl/codifiche.py`
(including verified `TIPOLOGIA_FASCE`/`DOMESTICO_RESIDENTE`); `just check` passes.

Depends on: remove-offerte-package
Open questions: Q2

## What
Because Datasette runs with `default_allow_sql=off`, agents cannot join raw
tables or parse `extra_json`. During the atomic ETL build, materialize two flat,
indexed tables in `offerte.db`:

1. `offerte_attive`: active offers only (`data_fine` null or >= snapshot/today),
   one row per offer, decoded and unit-explicit with the minimum fields needed
   to compare and choose a supplier: `piva`, `cod_offerta`, `nome` (seller text,
   untrusted), `url_offerta`, `url_sito`, `tipo_cliente`, `tipo_offerta`,
   `struttura_fasce` (from `TIPOLOGIA_FASCE`), `durata_mesi`, `indice`,
   `coeff_indice`, `prezzo_f1_eur_kwh`, `prezzo_f2_eur_kwh`,
   `prezzo_f3_eur_kwh`, `prezzo_f23_eur_kwh`, `quota_fissa_eur_anno`,
   `quota_potenza_eur_kw`, `una_tantum_eur`, `modalita_pagamento`,
   `ambito_geografico` (`Nazionale` or decoded zone summary),
   `sconto_presente`, `tipo_dispacciamento`, `data_fine`, `snapshot_date`.
   Sum standard `€/kWh` components per band (spread for variable offers, energy
   price for fixed offers); include `DOMESTICO_RESIDENTE` only after verifying
   its code meanings from the official track v5.0 (never guess).
2. `stato`: one row with `snapshot_date`, `n_offerte_attive`,
   `ultimo_pun_mese`, `ultimo_pun_eur_kwh`, `lambda_perdite`, and `fonte`.

## Done when
- ETL builds and indexes both tables atomically inside `offerte.db.new` before
  swap, with no expired offers in `offerte_attive` and decoded labels matching
  `etl/codifiche.py`.
- Unit tests cover fixed monorario, variable triorario (spread + `coeff_indice`),
  biorario `91`, national vs regional `ambito_geografico`, `sconto_presente`,
  expired offer exclusion and `stato` freshness values.
- `docs/architecture/database.md` updated; `just check` passes.
