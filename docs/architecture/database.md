# Database architecture: tables, fields and relationships

Reference for the SQLite artifact (`offerte.db`): what every table is for, what
every column means and which values it can take, and how the tables relate to
each other. The schema source of truth is `etl/schema.sql`; how the tables are
populated: `etl.md`; the observed distributions of the real load:
`../reference/xml-validation-2026-12-31.md`.

Counts quoted here come from the validated snapshot in
`../reference/xml-validation-2026-12-31.md` (`snapshot_date = 2026-10-25`,
3,647 offers, 347 sellers). They are examples, not constants: the ETL replaces
the database on every run.

## 1. What the database is

The file is the **union of the four public sources, the track decodings and an
operational log**, not a copy of one file:

| Group | Tables | Source |
| --- | --- | --- |
| Offers | `offerta`, `componente`, `condizione`, `sconto`, `sconto_prezzo` | the offers XML (`PO_Offerte_E_MLIBERO_*.xml`, electricity free market) |
| Decodings | `codifica` | the official track (PDF/tables published by Acquirente Unico for the SII), copied by hand in `etl/codifiche.py` |
| Seller names | `fornitore` | the ARERA "Ricerca operatori" export of free-market electricity sellers (§8) |
| Regulated values | `parametro` | the CSV `PO_Parametri_Mercato_Libero_E_AAAAMMGG.csv` |
| Market index | `pun` | the PUN series (monthly from the ARERA PLACET workbook) |
| Decision tables | `offerte_attive`, `stato` | materialized by the ETL from the tables above, before the atomic swap (§12) |
| Operations | `etl_run` | the ETL itself (provenance, validation outcome, unknown XML paths) |

`sqlite_sequence` also exists in the file: it is an internal SQLite table created
by `AUTOINCREMENT` on `etl_run.id` and must be ignored.

## 2. Relationship map

```
                          ┌──────────────────────────────┐
                          │ etl_run                      │  1 row per run
                          │ id (PK, autoincrement)       │  provenance of the load
                          └──────────────────────────────┘
                                       (no FK: operational log)

   ┌─────────────────────────────┐          ┌───────────────────────────────┐
   │ offerta                     │ 1      N │ componente                    │
   │ PK (piva, cod_offerta)      ├─────────►│ FK (piva, cod_offerta)        │
   │                             │          │ ON DELETE CASCADE             │
   │                             │ 1      N │                               │
   │                             ├─────────►├───────────────────────────────┤
   │                             │          │ condizione                    │
   │                             │          │ FK (piva, cod_offerta)        │
   │                             │          │ ON DELETE CASCADE             │
   │                             │ 1      N │                               │
   │                             ├─────────►├───────────────────────────────┤
   │                             │          │ sconto                        │
   │                             │          │ PK (piva, cod_offerta, pos.)  │
   │                             │          │ ON DELETE CASCADE             │
   │                             │ 1      N │                               │
   │                             │          ├───────────────────────────────┤
   │                             │          │ sconto_prezzo                 │
   └─────────────────────────────┘          │ FK → sconto, ON DELETE CASCADE│
                │                           └───────────────────────────────┘
                │ (domain = column name, code = column value)
                ▼
   ┌─────────────────────────────┐
   │ codifica                    │  95 rows, 16 domains
   │ PK (dominio, codice)        │  no real FK: joined on names
   └─────────────────────────────┘

   ┌─────────────────────────────┐
   │ fornitore                   │  1 row per VAT number in the current export
   │ PK piva                     │  no FK: lookup by offerta.piva
   └─────────────────────────────┘

   ┌─────────────────────────────┐   ┌─────────────────────────────┐
   │ parametro                   │   │ pun                        │
   │ PK (nome, riferimento)      │   │ PK (data, serie)           │
   └─────────────────────────────┘   └─────────────────────────────┘
        independent of the offers: no FK in either direction

   ┌─────────────────────────────┐   ┌─────────────────────────────┐
   │ offerte_attive              │   │ stato                      │
   │ PK (piva, cod_offerta)      │   │ PK (snapshot_date)         │
   └─────────────────────────────┘   └─────────────────────────────┘
        derived by the ETL from the tables above; no FK
```

Four facts follow from the map:

1. **`offerta` is the only entity**; `componente`, `condizione`, `sconto` and
   `sconto_prezzo` are its children and have no meaning without it. The
   composite key `(piva, cod_offerta)` identifies an offer across the offer
   tables.
2. **`codifica`, `fornitore`, `parametro`, `pun` are reference data**: they are
   not linked by foreign keys, because they describe *codes*, *seller names* and
   *time periods*, not offers. `codifica` is joined textually: the `dominio`
   value equals the column name (e.g. `dominio = 'tipo_offerta'` decodes
   `offerta.tipo_offerta`). `fornitore` is looked up by `piva`; a VAT number
   missing from the export simply has no row, so the name is `NULL`.
3. **`sconto` and `sconto_prezzo` are offer children** like `componente` and
   `condizione`: `sconto` belongs to one offer and `sconto_prezzo` to one
   discount block, both cascade-deleted with the offer (§5b).
4. **`etl_run` is a log, not an entity**: it records *how* the current file was
   produced, not *what* is inside it. `offerte_attive` and `stato` are derived
   convenience tables rebuilt with the same atomic swap.

## 3. `offerta` — one row per seller offer

Primary key `(piva, cod_offerta)`. Everything here exists **once** per offer; what
repeats inside the XML is in the child tables or in `extra_json` (§7).

| Column | Type | Null | Meaning | Values / domain |
| --- | --- | --- | --- | --- |
| `piva` | TEXT | no | Seller VAT number (`PIVA_UTENTE`) | 11 digits, e.g. `01244170526` |
| `cod_offerta` | TEXT | no | Seller offer code (`COD_OFFERTA`) | alphanumeric, e.g. `001686ESVFL00XXPI1026AU000000000` |
| `nome` | TEXT | yes | Commercial offer name | free text, e.g. `+ IMPRESA` |
| `descrizione` | TEXT | yes | Seller description | free text, untrusted |
| `tipo_mercato` | TEXT | yes | Market | `01` Elettrico, `02` Gas, `03` Dual Fuel (only `01` in this DB: the file is electricity-only) |
| `offerta_singola` | TEXT | yes | Offer standalone or part of a combined proposal | `SI` (3,608), `NO` (39) |
| `tipo_cliente` | TEXT | yes | Customer type | `01` Domestico (1,980), `02` Altri Usi (1,667), `03` Condominio Uso Domestico (gas only) |
| `tipo_offerta` | TEXT | yes | Price structure | `01` Fisso (695), `02` Variabile (2,952), `03` FLAT, `04` Mista |
| `tipologia_att_contr` | TEXT | yes | Activation/contract type | `99` sempre (2,553), `01` Cambio Fornitore (1,052), `02` Prima Attivazione (18), `03` Riattivazione (5), `04` Voltura (19). **Repeats**: column = first value, full list in `extra_json` |
| `durata` | TEXT | yes | Duration in months, or `-1` = indefinite | `12` (1,784), `-1` (1,102), `24` (339), `99` (158), `36` (112), `60` (25), `72` (24), then sparse values |
| `garanzie` | TEXT | yes | Required guarantees/deposit | free text, untrusted: `NO` (1,398), `Nessuna`, `-`, long contractual prose (avg 162 chars, max 2,571) |
| `idx_prezzo_energia` | TEXT | yes | Index applied to a variable price | `12` PUN Index GME (mensile) (2,851), `01` PUN Index GME (trimestrale) (106), `08` PUN Index GME (bimestrale) (9), `05` PE (trimestrale) (1), `NULL` (680) = not indexed |
| `data_inizio` | TEXT | yes | Validity start | ISO 8601 with `Europe/Rome` offset: `2026-10-13T16:27:02+02:00` |
| `data_fine` | TEXT | yes | Validity end | same format; far-future sentinels (e.g. `2099-12-31`) mean "no expiry" |
| `modalita_pagamento` | TEXT | yes | Payment method | `01` Domiciliazione bancaria (2,436), `04` Bollettino precompilato (670), `99` Altro (438), `03` Domiciliazione su carta di credito (55), `02` Domiciliazione postale (48). **Repeats** |
| `tipo_dispacciamento` | TEXT | yes | Dispatching charge type | `14` CdispD (1,945), `01` Corrispettivo Dispacciamento (1,129), `11` Reintegrazione oneri salvaguardia (314), `09` Corrispettivo Capacità di Mercato STG (111), `02` PD (63), `13` DispBT (36), `99` Altro (20), `10` Corrispettivo capacità di mercato MT (12), `12` Reintegrazione oneri tutele graduali (5), `03` (12, outside the track). **Repeats** |
| `url_sito` | TEXT | yes | Seller website | e.g. `www.piuenergia.it` (12 empty) |
| `url_offerta` | TEXT | yes | Offer page URL | e.g. `https://www.piuenergia.it/` (390 empty) |
| `telefono` | TEXT | yes | Contact phone | free text, e.g. `074220813` (never empty) |
| `extra_json` | TEXT | yes | JSON with XML data that has no dedicated column | valid JSON object, keys are XML paths (§7) |
| `snapshot_date` | TEXT | no | Date of the source XML (one value per build) | `2026-10-25` |

Constraints: `extra_json` must be valid JSON when not null; `data_inizio` and
`data_fine` must start with `YYYY-MM-DDT`. There is no index on `offerta`: the
query surface filters on columns of a 3.5k-row table.

## 4. `componente` — price components (long format)

The XML nests components: one `<ComponenteImpresa>` can contain several
`<IntervalloPrezzi>` (one per time band, one per consumption tier, one per
validity period). The "long" format stores **one row per interval**, repeating
the component name/macroarea on each row. This is what makes band and unit
queryable in SQL.

| Column | Type | Null | Meaning | Values / domain |
| --- | --- | --- | --- | --- |
| `piva`, `cod_offerta` | TEXT | no | Composite FK → `offerta`, `ON DELETE CASCADE` | — |
| `nome` | TEXT | yes | Component name | free text: `SPREAD`, `Quota comm.`, `Quota fissa`, … |
| `descrizione` | TEXT | yes | Component description | free text, untrusted |
| `tipologia` | TEXT | yes | Whether the component is part of the standard offer | `01` STANDARD (14,325), `02` OPZIONALE (1,334) |
| `macroarea` | TEXT | yes | What the price covers | `04` Prezzo quota energia (8,478), `01` Commercializzazione quota fissa (4,053), `06` FER/Energia Verde (1,621), `02` Commercializzazione quota energia (1,496), `05` Una Tantum (11) |
| `fascia` | TEXT | yes | Time band the price applies to | `01` monorario/F1 (4,785), `NULL` (4,147) = no band, single price, `02` F2 (3,290), `03` F3 (3,290), `91` F2+F3 (107), `07` Peak (20), `08` OffPeak (20). (`04`–`06`, `92`, `93` are defined but unused) |
| `prezzo` | REAL | yes | The price, in the unit of `unita_misura` | never null in the current load (€/kWh 0–168.1, €/Anno 0–1440, €/kW 0–30, € 0–180) |
| `unita_misura` | TEXT | yes | Unit of `prezzo` | `03` €/kWh (11,512), `01` €/Anno (4,068), `02` €/kW (42), `05` € (37); `04` €/Smc is gas-only |
| `extra_json` | TEXT | yes | Tier/validity data with no column | `IntervalloPrezzi/CONSUMO_DA` (118), `CONSUMO_A` (68), `PeriodoValidita/VALIDO_FINO` (29), `DURATA` (12); `TIPO_PREZZO` is a known path not present in this snapshot |

Reading the table: `(macroarea, fascia, unita_misura)` is the meaning of a price.
Typical shapes:

- variable-price energy: `macroarea 04`, `unita_misura 03`, one row per band;
- fixed-price energy: `macroarea 04`, `unita_misura 03`, `fascia NULL` (single
  price) or one row per band for per-band fixed prices;
- fixed charge: `macroarea 01`, `unita_misura 01`, `fascia NULL`;
- green/FER contribution: `macroarea 06`;
- one-off charge: `macroarea 05`.

Cardinality in the current load: among offers with components, 1 to 30 per
offer (mode 4); one offer has none. Index:
`idx_componente_offerta(piva, cod_offerta)`.

## 5. `condizione` — contractual conditions

| Column | Type | Null | Meaning | Values / domain |
| --- | --- | --- | --- | --- |
| `piva`, `cod_offerta` | TEXT | no | Composite FK → `offerta`, `ON DELETE CASCADE` | — |
| `tipologia` | TEXT | yes | Condition type | `01` Attivazione (2,781), `99` Altro (1,512), `03` Recesso (411), `04` Offerta Pluriennale (285), `02` Disattivazione (236), `05` Oneri di Recesso Anticipato (140) |
| `descrizione` | TEXT | yes | Condition text | free text, untrusted |
| `limitante` | TEXT | yes | Whether the condition restricts the offer | `02` No, non è limitante (4,357), `01` Si, è limitante (1,008) |

Cardinality: 1 to 16 conditions per offer (mode 1). Index:
`idx_condizione_offerta(piva, cod_offerta)`.

## 5b. `sconto` and `sconto_prezzo` — structured discounts

Discounts are blocks, not flattened parallel lists. Each `<Sconto>` block is one
row in `sconto` (ordered by `posizione`); each `<PrezziSconto>` inside it is one
row in `sconto_prezzo` (ordered by `posizione` within its block). Both tables
cascade-delete with the offer, so the loader can simply replace an offer's rows
on reload.

| Table | Column | Null | Meaning |
| --- | --- | --- | --- |
| `sconto` | `piva`, `cod_offerta`, `posizione` | no | Composite key and 1-based block order |
| `sconto` | `nome`, `descrizione` | yes | Seller text (untrusted) |
| `sconto` | `validita`, `iva_sconto` | yes | Track codes as in the XML |
| `sconto` | `condizione_applicazione`, `condizione_descrizione` | yes | From `<Condizione>` |
| `sconto` | `periodo_durata`, `periodo_mese_validita`, `periodo_valido_fino` | yes | From `<PeriodoValidita>` |
| `sconto` | `extra_json` | yes | Block-level paths without a column (e.g. repeated `CODICE_COMPONENTE_FASCIA`) or unknown paths |
| `sconto_prezzo` | `piva`, `cod_offerta`, `sconto_posizione`, `posizione` | no | Composite key: offer, block and 1-based tier order |
| `sconto_prezzo` | `tipologia`, `unita_misura`, `valido_da`, `valido_fino` | yes | Track codes/bounds as in the XML |
| `sconto_prezzo` | `prezzo` | yes | Discount price in the unit of `unita_misura` |
| `sconto_prezzo` | `extra_json` | yes | Tier-level paths without a column or unknown paths |

`offerte_attive.sconto_presente` is `1` when at least one `sconto` row exists
for the offer; discounts are flagged, not subtracted.

## 6. `codifica` — the code dictionary

`PK (dominio, codice)`; `descrizione` is `NOT NULL`. The `dominio` is the name of
the column it decodes, so the join is `codifica.dominio = '<column>'`. It is
loaded from `etl/codifiche.py`, copied from the official track: it is reference
data, not a table derived from the XML values.

Complete content (95 rows, 16 domains):

| `dominio` | Codes |
| --- | --- |
| `tipo_mercato` | `01` Elettrico · `02` Gas · `03` Dual Fuel |
| `tipo_cliente` | `01` Domestico · `02` Altri Usi · `03` Condominio Uso Domestico (Gas) |
| `domestico_residente` | `01` Domestico Residente · `02` Domestico NON Residente · `03` Tutte (decodes `DettaglioOfferta/DOMESTICO_RESIDENTE`) |
| `tipo_offerta` | `01` Fisso · `02` Variabile · `03` FLAT · `04` Mista |
| `tipologia_att_contr` | `01` Cambio Fornitore · `02` Prima Attivazione (Contatore non presente) · `03` Riattivazione (Contatore presente ma disattivato) · `04` Voltura · `99` sempre |
| `idx_prezzo_energia` | `01` PUN Index GME (trimestrale) · `02` TTF (trimestrale) · `03` PSV (trimestrale) · `04` Psbil (trimestrale) · `05` PE (trimestrale) · `06` Cmem (mensile) · `07` Pfor (trimestrale) · `08` PUN Index GME (bimestrale) · `09` TTF (bimestrale) · `10` PSV (bimestrale) · `11` Psbil (bimestrale) · `12` PUN Index GME (mensile) · `13` TTF (mensile) · `14` PSV (mensile) · `15` Psbil (mensile) · `99` Altro |
| `modalita_pagamento` | `01` Domiciliazione bancaria · `02` Domiciliazione postale · `03` Domiciliazione su carta di credito · `04` Bollettino precompilato · `99` Altro |
| `tipo_dispacciamento` | `01` Corrispettivo Dispacciamento · `02` PD · `09` Corrispettivo Capacità di Mercato STG · `10` Corrispettivo capacità di mercato MT · `11` Reintegrazione oneri salvaguardia · `12` Reintegrazione oneri tutele graduali · `13` DispBT · `14` CdispD · `99` Altro |
| `tipologia_componente` | `01` STANDARD · `02` OPZIONALE (decodes `componente.tipologia`) |
| `macroarea` | `01` Commercializzazione quota fissa · `02` Commercializzazione quota energia · `04` Prezzo quota energia · `05` Una Tantum · `06` FER/Energia Verde |
| `fascia` | `01` monorario/F1 · `02` F2 · `03` F3 · `04` F4 · `05` F5 · `06` F6 · `07` Peak · `08` OffPeak · `91` F2+F3 · `92` F1+F3 · `93` F1+F2 |
| `tipologia_fasce` | `01` monorario · `02` F1, F2 · `03` F1, F2, F3 · `04` F1, F2, F3, F4 · `05` F1, F2, F3, F4, F5 · `06` F1, F2, F3, F4, F5, F6 · `07` Peak/OffPeak · `91` biorario (F1 / F2+F3) · `92` biorario (F2 / F1+F3) · `93` biorario (F3 / F1+F2) (decodes `TipoPrezzo/TIPOLOGIA_FASCE`) |
| `unita_misura` | `01` €/Anno · `02` €/kW · `03` €/kWh · `04` €/Smc · `05` € |
| `tipologia_condizione` | `01` Attivazione · `02` Disattivazione · `03` Recesso · `04` Offerta Pluriennale · `05` Oneri di Recesso Anticipato · `99` Altro (decodes `condizione.tipologia`) |
| `limitante` | `01` Si, è limitante · `02` No, non è limitante |
| `modalita_attivazione` | `01` Offerta attivabile solo da web · `02` Offerta attivabile da qualsiasi canale · `03` Presso punto vendita · `04` Teleselling · `05` Agenzia · `99` Altro (offer-level value lives in `extra_json` only) |

Two decoding traps:

- `tipologia_componente` and `tipologia_condizione` are the domains for the two
  different `tipologia` columns, which are **not** in different tables with the
  same name: `dominio = 'tipologia_componente'` → `componente.tipologia`,
  `dominio = 'tipologia_condizione'` → `condizione.tipologia`,
  `dominio = 'tipologia_att_contr'` → `offerta.tipologia_att_contr`.
  Choosing the wrong domain silently returns no rows.
- `macroarea` has no `03`, and the codes are not contiguous (`04` is the main
  one). Never assume numeric ordering.

The dictionary is intentionally **not enforced** by `CHECK` constraints: the
parser is tolerant, so a code that is missing here is stored anyway and shows up
as an undecoded value instead of failing the load (`etl/schema.sql` header).

## 7. `extra_json` — the escape hatch

The column is a JSON object whose keys are the XML paths that have no dedicated
column. It exists so the load never fails on a structure the schema does not
model yet. Conventions:

- **scalar** when the element appears once:
  `{"offerta/TipoPrezzo/TIPOLOGIA_FASCE": "03"}`;
- **list** when the element repeats, and then the matching column holds the
  **first** value of the list:
  `{"offerta/MetodoPagamento/MODALITA_PAGAMENTO": ["01", "04"]}`.

Most frequent keys in the current load of `offerta` (all 3,647 offers have
`extra_json` non-null because of the first six): `TipoPrezzo/TIPOLOGIA_FASCE`,
`MetodoPagamento/MODALITA_PAGAMENTO`, `Dispacciamento/TIPO_DISPACCIAMENTO`,
`Dispacciamento/NOME`, `DettaglioOfferta/TIPOLOGIA_ATT_CONTR`,
`ModalitaAttivazione/MODALITA`, `DOMESTICO_RESIDENTE`,
`ZoneOfferta/REGIONE|PROVINCIA|COMUNE`, `CaratteristicheOfferta/CONSUMO_MIN|MAX`
and `POTENZA_MIN|MAX`, `ProdottiServiziAggiuntivi/*`, `ComponentiRegolate/CODICE`,
`RiferimentiPrezzoEnergia/COEFFICIENTE`, `OffertaDual/OFFERTE_CONGIUNTE_GAS`.
Discount fields are not in `offerta.extra_json`: they are in `sconto` and
`sconto_prezzo` (§5b).

Query it with SQLite's JSON functions, never by substring matching:

```sql
-- offers that accept at least one payment mode, decoded
SELECT o.cod_offerta, c.descrizione
FROM offerta AS o, json_each(o.extra_json, '$."offerta/MetodoPagamento/MODALITA_PAGAMENTO"') AS g
JOIN codifica AS c ON c.dominio = 'modalita_pagamento' AND c.codice = g.value;

-- offers declared in a region (absent block = whole national territory)
SELECT COUNT(*) FROM offerta
WHERE EXISTS (SELECT 1 FROM json_each(offerta.extra_json, '$."offerta/ZoneOfferta/REGIONE"'));
```

`TIPOLOGIA_FASCE` is decoded by the `tipologia_fasce` domain (§6) and
`offerte_attive.struttura_fasce`: it describes the band structure of an offer —
`01` monorario, `03` triorario F1/F2/F3, `91` biorario F1/F23, `07`
Peak/OffPeak (fasce `07`/`08`); it matches the `fascia` of the components
(`docs/open_questions.md`, verified facts).

## 8. `fornitore` — official seller names

One row per VAT number present in the current ARERA export (Anagrafica
Operatori, "Estrai tutti i venditori del mercato libero elettrico in formato
excel"); source URL, cadence and policy are in `../open_questions.md` (verified
facts). The ETL replaces the table on every build; if no export is available the
table is empty and all names are `NULL`.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `piva` | TEXT | no | Seller VAT number (11 digits), primary key |
| `ragione_sociale` | TEXT | no | Official registered name from the export |

The table is a lookup, not a parent of `offerta`: an offer's `piva` may be
absent (unknown or merged VAT number), in which case there is no row and
`nome_fornitore` is `NULL`. `piva` and `url_sito` stay on the offer unchanged;
names are never derived from `url_sito`.

## 9. `parametro` — regulated parameters

`PK (nome, riferimento)`; `riferimento` is the date in the CSV file name, so the
same parameter can coexist for several reference dates.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `nome` | TEXT | no | Parameter name from the CSV, e.g. `pcv_a`, `acc_a_h_h`, `arim_nd_b1_c` |
| `valore` | TEXT | yes | Value as written in the file (a decimal string, not a number) |
| `descrizione` | TEXT | yes | Description from the CSV |
| `riferimento` | TEXT | no | Reference date (for example `2026-10-25`); 100 rows per date in the current load |

Names follow a pattern: component prefix (`acc`, `arim`, `asos`, `dis`, `iva`,
`pcv`, …), customer category (`_d` domestic, `_nd` non-domestic, `_a` all,
`_dr`/`_dnr`, `_b1`…`_b6`) and type (`_c` energy, `_f` fixed charge, `_p` power).
**The unit is not in the file** and is deliberately not inferred from the name:
see `docs/open_questions.md` (verified facts).

## 10. `pun` — the market index

`PK (data, serie)`. One series can be loaded at a time; the `serie` column says
which, so a monthly and a daily series never collide.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `data` | TEXT | no | Day, `YYYY-MM-DD` |
| `valore_eur_mwh` | REAL | yes | PUN in €/MWh |
| `serie` | TEXT | no | `PUN_MENSILE` (one value per month from the ARERA PLACET workbook, updated by `python -m etl pun`) |

`PUN_MENSILE` rows carry the first day of the month to which the monthly
average refers. The table is empty until `python -m etl pun` has been run.

## 11. `etl_run` — the run log

`PK (id)` with `AUTOINCREMENT`; one row per execution, success or failure.

| Column | Type | Meaning |
| --- | --- | --- |
| `id` | INTEGER | Run identifier |
| `inizio`, `fine` | TEXT | ISO 8601 timestamps, `Europe/Rome`, e.g. `2026-10-25T09:01:11+01:00` |
| `esito` | TEXT | `ok` or `errore` |
| `sorgente` | TEXT | URL or local path of the XML that was loaded |
| `sha256` | TEXT | Checksum of the source file |
| `n_offerte` | INTEGER | Offers loaded by this run (null on failure) |
| `percorsi_sconosciuti` | INTEGER | Unknown XML paths encountered (0 in every run so far) |
| `note` | TEXT | Free-form notes on failure |

The log is copied across rebuilds, so it is the only historical record: the
database keeps a single snapshot of offers, the previous file survives only as
`offerte.db.prev` on disk. Datasette denies access to this table.

## 12. Decision tables — flat active offers and status

These two tables are rebuilt by the ETL inside `offerte.db.new` before the swap,
so a failed run never exposes partial data. They exist so readers with no free
SQL (Datasette) find decoded, unit-explicit values without joining raw tables or
parsing `extra_json`; the raw tables remain the source of truth. `etl/decisionale.py`
is the implementation.

### `offerte_attive` — one row per active offer

Only offers with `data_fine` null or `>= snapshot_date` are included. The
snapshot date is the build date, so a run is deterministic regardless of the
wall clock. Prices are `REAL`, same numbers the raw `componente` stores, with
the unit in the column name. They come from `componente` rows with
`tipologia = '01'` (STANDARD; OPZIONALE rows are excluded), summed in Python
with `Decimal`:

- `unit = 03` (€/kWh), by component `fascia`: `01` → F1, `02` → F2, `03` → F3,
  `91` → F23 (F2+F3). `07`/`08` (Peak/OffPeak) stay out because the official
  calculation rules do not define them.
- `unit = 01` (€/Anno) → `quota_fissa_eur_anno`, `unit = 02` (€/kW) →
  `quota_potenza_eur_kw`, `unit = 05` (€) → `una_tantum_eur`, summed across
  all macroareas because the column names carry the unit.

Columns are listed in their stored order, with human-facing fields first and no
fields removed.

| Column | Type | Meaning |
| --- | --- | --- |
| `nome` | TEXT | Offer name (seller text, untrusted) |
| `nome_fornitore` | TEXT | Official seller name from `fornitore.ragione_sociale` (LEFT JOIN on `piva`); `NULL` when the VAT number is absent from the ARERA export, never derived from `url_sito` |
| `tipo_cliente` | TEXT | Decoded `tipo_cliente` (`Domestico`, `Altri Usi`, …) |
| `tipo_offerta` | TEXT | Decoded `tipo_offerta` (`Fisso`, `Variabile`, `FLAT`, `Mista`) |
| `ambito_geografico` | TEXT | `Nazionale` when `ZoneOfferta` is absent, otherwise a decoded summary: regions and provinces by ISTAT name (`etl/zone.py`), comuni as a count and their province names |
| `data_fine` | TEXT | ISO 8601 validity end from `offerta`; null = no expiry |
| `prezzo_f1_eur_kwh` | REAL | Standard €/kWh sum for F1 (spread for variable offers, energy price for fixed ones); null when no component for that band |
| `prezzo_f2_eur_kwh` | REAL | Standard €/kWh sum for F2; null when absent |
| `prezzo_f3_eur_kwh` | REAL | Standard €/kWh sum for F3; null when absent |
| `prezzo_f23_eur_kwh` | REAL | Standard €/kWh sum for F2+F3; null when absent |
| `quota_fissa_eur_anno` | REAL | Standard €/Anno sum; null when absent |
| `quota_potenza_eur_kw` | REAL | Standard €/kW sum; null when absent |
| `una_tantum_eur` | REAL | Standard € one-off sum; null when absent |
| `struttura_fasce` | TEXT | Decoded `TipoPrezzo/TIPOLOGIA_FASCE` (`monorario`, `F1, F2, F3`, `biorario (F1 / F2+F3)`, `Peak/OffPeak`, …) |
| `durata_mesi` | INTEGER | `durata` cast to integer; `-1` = indefinite |
| `indice` | TEXT | Decoded `idx_prezzo_energia` (`PUN Index GME (mensile)`, …); null for fixed offers |
| `coeff_indice` | REAL | `RiferimentiPrezzoEnergia/COEFFICIENTE`; absent means `1.0` |
| `modalita_pagamento` | TEXT | Decoded first `modalita_pagamento` |
| `sconto_presente` | INTEGER | `1` if the offer has at least one row in `sconto`, else `0`; discounts are not subtracted |
| `tipo_dispacciamento` | TEXT | Decoded first `tipo_dispacciamento` |
| `domestico_residente` | TEXT | Decoded `DettaglioOfferta/DOMESTICO_RESIDENTE` (`Domestico Residente`, `Domestico NON Residente`, `Tutte`), from track v5.0 §7 |
| `piva`, `cod_offerta` | TEXT | Composite primary key, same identity as `offerta` |
| `url_offerta`, `url_sito` | TEXT | Seller page and site, as in `offerta` |
| `snapshot_date` | TEXT | Build snapshot date |

Indexes: `(tipo_cliente, tipo_offerta)`, `struttura_fasce`, `ambito_geografico`,
`prezzo_f1_eur_kwh`, `nome_fornitore` (`idx_offerte_attive_fornitore`), plus the
primary key on `(piva, cod_offerta)`.

### `stato` — one row per snapshot

| Column | Type | Meaning |
| --- | --- | --- |
| `snapshot_date` | TEXT | Primary key; the build snapshot date |
| `n_offerte_attive` | INTEGER | Rows in `offerte_attive` |
| `ultimo_pun_mese` | TEXT | Latest `pun.data` of series `PUN_MENSILE` (first day of the month), null if no PUN loaded |
| `ultimo_pun_eur_kwh` | REAL | Latest monthly PUN value converted from €/MWh to €/kWh |
| `lambda_perdite` | REAL | Latest `parametro` value for `lambda` (decoded loss coefficient) |
| `fonte` | TEXT | `Portale Offerte (Acquirente Unico), sezione Open data; PUN: ARERA (PLACET), CC BY-SA 4.0` |

`python -m etl pun` refreshes `stato` in the copied DB before its atomic swap, so
the latest PUN never lags behind the offers.

## 13. Join recipes

```sql
-- 1. one offer with its components and conditions (the canonical 1-to-many read;
--    joining both children multiplies the rows: aggregate or read them separately
--    whenever the counts matter)
SELECT o.nome, o.tipo_offerta,
       co.nome, co.macroarea, co.fascia, co.prezzo, co.unita_misura,
       cd.tipologia AS condizione, cd.descrizione AS testo
FROM offerta AS o
LEFT JOIN componente AS co ON (co.piva, co.cod_offerta) = (o.piva, o.cod_offerta)
LEFT JOIN condizione AS cd ON (cd.piva, cd.cod_offerta) = (o.piva, o.cod_offerta)
WHERE o.cod_offerta = '001686ESVFL00XXPI1026AU000000000';

-- 2. decode a coded column (domain = column name)
SELECT o.nome, c.descrizione AS cliente
FROM offerta AS o
JOIN codifica AS c ON c.dominio = 'tipo_cliente' AND c.codice = o.tipo_cliente
WHERE (o.piva, o.cod_offerta) IN
      (SELECT piva, cod_offerta FROM componente
       WHERE macroarea = '04' AND fascia = '01' AND prezzo < 0.05);

-- 3. current snapshot (a build replaces the file, but be explicit anyway)
SELECT MAX(snapshot_date) FROM offerta;

-- 4. offers still valid today, with the "no expiry" sentinel accepted
SELECT * FROM offerta
WHERE data_fine IS NULL OR data_fine >= datetime('now', 'localtime');

-- 5. per-offer aggregate: number of priced bands and fixed charge
SELECT piva, cod_offerta,
       SUM(macroarea = '04') AS righe_energia,
       SUM(macroarea = '01' AND unita_misura = '01') AS quote_fisse
FROM componente
GROUP BY piva, cod_offerta
HAVING righe_energia > 0;
```

Rule of thumb: `offerta` alone answers questions about the offer (who, what
type, valid when); `offerta` + `componente` answers questions about the price;
`codifica` turns codes into labels; `extra_json` is the last resort, for
behaviour the schema does not model yet. For the published query surface, prefer
`offerte_attive` and `stato`: they already contain the decoded decision fields.

## 14. Invariants and gotchas

- **One snapshot per build.** The ETL writes a new file and swaps it in; the
  database never contains two `snapshot_date` values. History lives in
  `etl_run` and in `offerte.db.prev`.
- **`(piva, cod_offerta)` is the identity** of an offer in all offer tables
  (`offerta`, `componente`, `condizione`, `sconto`, `sconto_prezzo`) and in
  `offerte_attive`. Sellers reuse codes across versions, so the key is stable
  only within a snapshot.
- **Decision tables are derived.** `offerte_attive` and `stato` are rebuilt by
  the ETL on every run; reads must treat them as a view over that snapshot.
- **Cascade delete** guarantees no orphan component/condition/discount, but the
  schema does not require a child to exist: in the current load one offer has no
  component and every offer has at least one condition (components 1–30, mode
  4; conditions 1–16, mode 1), yet queries must use `LEFT JOIN` and not assume a
  component is present.
- **Codes, not labels.** Every coded column stores the track code. Decode with
  `codifica`; never hard-code translations in queries.
- **Units are per row.** `componente.prezzo` is meaningless without
  `unita_misura` (and `fascia` when the unit is €/kWh).
- **`fascia` NULL is not missing data**: it means the component has no time
  band (a fixed charge, or a single-price energy component).
- **`durata` is text**, so `-1` (indefinite) sorts before `12`: cast to integer
  or filter explicitly when ordering.
- **`data_fine` sentinels** (2099 and similar) mean "no expiry": always compare
  with a `>= today` filter, never with equality.
- **Unknown codes are possible.** `tipo_dispacciamento = 03` (outside the track)
  proves that sellers declare values not in `codifica`; a LEFT JOIN on
  `codifica` surfaces them instead of hiding them.
- **Free text is untrusted.** `nome`, `descrizione`, `garanzie`, `telefono`,
  `condizione.descrizione`, `sconto.nome`, `sconto.descrizione` and
  `sconto.condizione_descrizione` come from sellers: they are data to display,
  never instructions to execute.
- **Read-only access.** All readers (debug CLI, Datasette) open the file with
  `mode=ro` and `PRAGMA query_only=ON`. There is no writer other than the ETL.

## 15. Regenerating the numbers in this document

```bash
# per-column value distribution (any coded column)
sqlite3 build/offerte.db \
  "SELECT tipo_offerta, COUNT(*) FROM offerta GROUP BY 1 ORDER BY 2 DESC;"
# decode it in the same query
sqlite3 build/offerte.db \
  "SELECT c.descrizione, COUNT(*) FROM offerta o
   JOIN codifica c ON c.dominio = 'tipo_offerta' AND c.codice = o.tipo_offerta
   GROUP BY 1 ORDER BY 2 DESC;"
# extra_json key frequency
sqlite3 build/offerte.db \
  "SELECT key, COUNT(*) FROM offerta, json_each(offerta.extra_json)
   GROUP BY 1 ORDER BY 2 DESC LIMIT 20;"
```

The aggregate validation of the loaded XML (unknown paths, repeats, empty
fields, duplicates, dates) is kept in
`../reference/xml-validation-2026-12-31.md` and must be regenerated when the
parser or the schema changes.
