# Validation of the real XML (snapshot 2026-10-25)

Generated snapshot: aggregate facts about the real open-data XML loaded by the
ETL (no raw data). Do not edit by hand; create a new dated file in this folder
when the parser or the schema changes, and point `../architecture/etl.md` to it.
This is evidence, not a rule: the authoritative facts live in `etl.md` and
`database.md`.

## How it was produced

| Item | Value |
|---|---|
| File | `raw/2026-10-25/PO_Offerte_E_MLIBERO_20261025.xml` (21.0 MB) |
| SHA-256 | `bcf0ef506726fd17d45b732963d41f4a1c30e212441a7a69abc5482fa33588f2` |
| Parameters | `raw/2026-10-25/PO_Parametri_Mercato_Libero_E_20261025.csv` — SHA-256 `801bb798d551656be3e7e9db45431d81fc0bb5df147dfb4f94b722e577e639d0` |
| Reference track | SII, "Trasmissione Offerte Mercato Retail" v5.0, 15/12/2025, §7 (in `etl/codifiche.py`) |
| Command | `python -m etl locale --db /tmp/td6-check.db --raw raw/2026-10-25/PO_Offerte_E_MLIBERO_20261025.xml --parametri raw/2026-10-25/PO_Parametri_Mercato_Libero_E_20261025.csv --snapshot 2026-10-25` |

The DB is rebuildable from scratch from the same raw file; the run recorded in `etl_run` has `esito = ok` and `percorsi_sconosciuti = 0`.

## 1. Coverage

- 3,647 offers, 15,659 components, 5,365 conditions, 1,689 discount blocks, 1,699 discount price tiers, 347 distinct sellers, 100 parameters, 95 decodings.
- 1 offers have no `ComponenteImpresa`; they load with no rows in `componente`.
- Validity: `data_inizio` 2022-11-08 → 2026-10-24; `data_fine` absent for 0 offers, far-future sentinels cover the rest.
- 1006 offers have at least one discount block.

## 2. Unknown paths: zero

No path outside the track and the parser (`percorsi_sconosciuti = 0`). The published XML uses a default namespace (`http://www.acquirenteunico.it/schemas/SII_AU/OffertaRetail/01`): the parser compares paths without the namespace and handles both forms.

## 3. Structured tables added for discounts

- `sconto`: 1,689 rows (one per `<Sconto>` block), 1006 offers; `extra_json` non-null on 71 blocks (e.g. repeated `CODICE_COMPONENTE_FASCIA`).
- `sconto_prezzo`: 1,699 rows (one per `<PrezziSconto>`), 0 with null price; up to 3 tiers per block.
- `offerte_attive.sconto_presente` is `1` for offers with at least one `sconto` row.

## 4. Known fields without a column (`extra_json`)

Top `offerta.extra_json` keys:
- `offerta/TipoPrezzo/TIPOLOGIA_FASCE` (3,647)
- `offerta/MetodoPagamento/MODALITA_PAGAMENTO` (3,647)
- `offerta/Dispacciamento/TIPO_DISPACCIAMENTO` (3,647)
- `offerta/Dispacciamento/NOME` (3,647)
- `offerta/DettaglioOfferta/TIPOLOGIA_ATT_CONTR` (3,647)
- `offerta/DettaglioOfferta/ModalitaAttivazione/MODALITA` (3,647)
- `offerta/MetodoPagamento/DESCRIZIONE` (1,794)
- `offerta/Dispacciamento/DESCRIZIONE` (1,540)
- `offerta/DettaglioOfferta/DOMESTICO_RESIDENTE` (1,469)
- `offerta/CondizioniContrattuali/ALTRO` (902)
- `offerta/DettaglioOfferta/ModalitaAttivazione/DESCRIZIONE` (600)
- `offerta/Dispacciamento/VALORE_DISP` (457)

Inside `componente.extra_json`, the known paths are `CONSUMO_DA`, `CONSUMO_A`, `PeriodoValidita/VALIDO_FINO`, `PeriodoValidita/DURATA` and `TIPO_PREZZO`.

## 5. Code values

All encoded fields use the track codes, except values outside the track that the tolerant parser keeps visible (e.g. `tipo_dispacciamento = 03`).

| Field | Observed values (offer) |
|---|---|
| `tipo_mercato` | `01` 3,647 |
| `tipo_cliente` | `01` 1,980, `02` 1,667 |
| `tipo_offerta` | `02` 2,952, `01` 695 |
| `offerta_singola` | `SI` 3,608, `NO` 39 |
| `tipologia_att_contr` | `99` 2,553, `01` 1,052, `04` 19, `02` 18, `03` 5 |
| `idx_prezzo_energia` | `12` 2,851, assente 680, `01` 106, `08` 9, `05` 1 |
| `modalita_pagamento` | `01` 2,436, `04` 670, `99` 438, `03` 55, `02` 48 |
| `tipo_dispacciamento` | `14` 1,945, `01` 1,129, `11` 314, `09` 111, `02` 63, `13` 36, `99` 20, `10` 12, `03` 12, `12` 5 |
| `componente.macroarea` | `04` 8,478, `01` 4,053, `06` 1,621, `02` 1,496, `05` 11 |
| `componente.fascia` | `01` 4,785, assente 4,147, `03` 3,290, `02` 3,290, `91` 107, `08` 20, `07` 20 |
| `componente.unita_misura` | `03` 11,512, `01` 4,068, `02` 42, `05` 37 |
| `condizione.tipologia` | `01` 2,781, `99` 1,512, `03` 411, `04` 285, `02` 236, `05` 140 |
| `condizione.limitante` | `02` 4,357, `01` 1,008 |

## 6. Repeated elements

Within the same offer, fields without a dedicated column are stored as lists in `extra_json` while a matching column holds the first value: `MetodoPagamento/MODALITA_PAGAMENTO`, `DettaglioOfferta/TIPOLOGIA_ATT_CONTR`, `Dispacciamento/TIPO_DISPACCIAMENTO`, `DettaglioOfferta/ModalitaAttivazione/MODALITA` and `ZoneOfferta/COMUNE`. Discounts are no longer flattened: each `<Sconto>` is a `sconto` row and each `<PrezziSconto>` is a `sconto_prezzo` row.

## 7. Duplicates and dates

- Duplicated `(piva, cod_offerta)`: 0; offers without a key: 0.
- Dates are converted to ISO 8601 with the `Europe/Rome` time zone; far-future sentinels (2099-12-31 and similar) mean no expiry.

## 8. Consequences

- The schema holds: a calculation can read `componente` by macroarea/fascia and `extra_json` for band structure (`TIPOLOGIA_FASCE`) and duration.
- Discounts live in `sconto`/`sconto_prezzo` with block boundaries preserved; applying them still requires an official calculation rule.
- Other fields outside the data model (zones, additional products/services, power/consumption characteristics, regulated components chosen by the seller) remain in `extra_json`.
- `TIPO_DISPACCIAMENTO` codes other than `01`/`02`/`14`/`15`/`99`/`13` are seller-declared extras and stay out of the estimate; the residual ambiguity is Q3 in `docs/open_questions.md`.
