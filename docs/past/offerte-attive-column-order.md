# Reorder `offerte_attive` columns and sort by supplier

Done: 2027-01-01 (commit ef9f891)
Outcome: `offerte_attive` now puts human-facing columns first, adds the supplier
index and sorts Datasette by `nome_fornitore`; `just check` passes.

Depends on: —
Open questions: —

## What
Reorder the columns of `offerte_attive` in `etl/schema.sql` and
`etl/decisionale.py` so useful human-facing fields come first, without removing
any column (agents still need all of them): `nome`, `nome_fornitore`,
`tipo_cliente`, `tipo_offerta`, `ambito_geografico`, `data_fine` (ISO format as
stored, no sentinel translation), the full seven-column price set
(`prezzo_f1_eur_kwh`, `prezzo_f2_eur_kwh`, `prezzo_f3_eur_kwh`,
`prezzo_f23_eur_kwh`, `quota_fissa_eur_anno`, `quota_potenza_eur_kw`,
`una_tantum_eur`), then the remaining columns (`struttura_fasce`, `durata_mesi`,
`indice`, `coeff_indice`, `modalita_pagamento`, `sconto_presente`,
`tipo_dispacciamento`, `domestico_residente`, `piva`, `cod_offerta`,
`url_offerta`, `url_sito`, `snapshot_date`). Add an index on `nome_fornitore`
and change Datasette's default sort in `deploy/datasette/metadata.yaml` from
`prezzo_f1_eur_kwh` to `nome_fornitore`.

## Done when
- `PRAGMA table_info(offerte_attive)` returns the exact column order above with
  no columns removed, and `idx_offerte_attive_fornitore` exists.
- `deploy/datasette/metadata.yaml` sets `sort: nome_fornitore` on
  `offerte_attive`.
- `tests/test_schema.py`, `tests/test_decisionale.py` and `tests/test_compose.py`
  assert the new column order, index and default sort.
- `docs/architecture/database.md` and `docs/architecture/web.md` reflect the
  order and default sort; `just check` passes.
