# Open questions and technical debt

Known unresolved points. Nothing is guessed: work continues on everything else.
Cards in `docs/todo/` link to the `Q…` and `TD…` ids below.

## Open questions

- **Q1. URL and schedule of the parameters CSV.** The XML has an official URL
  (CLI default), the CSV does not: the local file in `data/` is loaded. The
  publication frequency and the exact reference date handling are also needed
  for automatic download. The Open Data page links a dated CSV URL
  (`.../opendata/csv/parametriML/AAAA_MM/PO_Parametri_Mercato_Libero_E_AAAAMMGG.csv`);
  the date in the filename is the reference.
- **Q2. `TIPO_DISPACCIAMENTO = 03`** (12 variable offers). Track v5.0 does not
  define the code: legacy or common seller typo? Decide whether to ignore it or
  map it to "other" in the calculation.
- **Q3. BTA mapping and parameter units.** `_b1`…`_b6` → customer power/use and
  the units of measure of the parameters (absent from the CSV): the official
  documents of the parameter collection are needed. The metadata table does not
  exist (see `todo/parametri-metadati.md`).
- **Q4. "Other" codes** (`IDX_PREZZO_ENERGIA=99`, `TIPO_DISPACCIAMENTO=99`,
  `MODALITA_PAGAMENTO=99`…): the real value is in a free-text field. Decide how
  the calculation treats them (probably non-computable with a reason).
- **Q5. Fixed offers with an index and the mixed offer.** 16 offers with
  `tipo_offerta=01` still carry an `IDX_PREZZO_ENERGIA`, and the only `04` offer
  has `TIPO_PREZZO` on the intervals. Clarify before calculating their cost.
- **Q6. Discounts and promotions.** 968 offers carry `Sconto/*` in `extra_json`.
  Not included in the estimate; an official rule is needed to apply them.
- **Q7. Monthly PUN series definition.** The "Prezzi storici" file publishes one
  value per month without saying how it is weighted (arithmetic mean of daily
  PUNs, or quantity-weighted PUN Index GME). Confirm how to resolve
  `IDX_PREZZO_ENERGIA` for indexed offers before calculating a cost.
- **Q8. Stability of the Prezzi storici file URL.** It sits in
  `resources/cms/documents/` with an opaque name and is not dated: if the
  Portale replaces it, the download fails. The URL is a constant in `etl/pun.py`
  and can be overridden with `--url`.
- **Q9. Official Portale Offerte methodology for the total cost** with the
  regulated components: must be found and cited in the code.
- **Q10. VAT-number–seller-name mapping.** The offers track identifies the
  seller only by VAT number. Before adding a `fornitore` table, an official
  source, an update date and a policy for mergers/name changes/unrecognized VAT
  numbers are needed; no guessed names.
- **Q11. `TipoPrezzo/TIPOLOGIA_FASCE` values.** The loaded offers carry `01`,
  `03`, `07`, `91` in `extra_json`, undecoded by the track section in
  `etl/codifiche.py`. Needed to know the band structure when components are
  ambiguous.

## Technical debt

- **TD1. Parameters CSV is a manual snapshot.** `data/PO_Parametri_..._AAAAMMGG.csv`
  is mounted into the ETL and replaced by hand. Automatic download:
  `todo/parametri-download.md`.
- **TD2. Datasette serves the old snapshot until restarted.** Datasette has no
  swap detection and `--immutable` is not used. The daily `offerte-etl.service`
  restarts it after a successful swap; a manual `docker compose --profile etl
  run --rm offerte-etl` still needs the explicit restart
  (`docs/deployment.md`).
- **TD3. Deployments and updates are manual** (`git pull`, build, `up -d`):
  deliberate, no auto-deploy polling. See `todo/operations-runbook.md`.
- **TD4. Monolithic modules.** `offerte/mcp.py` (schema, server factory, host
  validation, CLI), `etl/__main__.py` (parsing, dispatch, printing) and
  `etl/esegui.py` (validation/swap helpers) mix concerns: see
  `todo/refactor-mcp.md`, `todo/refactor-etl-cli.md`, `todo/refactor-etl-esegui.md`.
- **TD5. Expired fixture.** `tests/fixtures/offerta_estratto.xml` expired on
  2026-10-10, so the default validity filter returns nothing on the fixture DB;
  it is only a smoke test. Real data is needed for non-empty searches.

## Verified sources and facts

- **Terms of use of the Portale Offerte open data** (site footer): “Fatta
  eccezione per i dati messi a disposizione nella sezione 'Open data', il cui
  uso è libero, il contenuto del presente sito è di proprietà di Acquirente
  Unico… La riproduzione… sono consentiti esclusivamente per uso personale, in
  nessun caso a fini commerciali, salvo consenso scritto… In ogni caso,
  l'utilizzo del contenuto del presente sito deve essere effettuato menzionando
  la fonte 'Portale Offerte'.” The ETL downloads only from the Open data section
  (offers XML, parameters CSV, "Prezzi storici" CSV). The citation duty is
  implemented as the `fonte` field of every `cerca_offerte` result and in the
  tool description: “Portale Offerte (Acquirente Unico), sezione Open data”.
  The non-commercial wording governs the rest of the site: re-check before any
  commercial use.
- **Track decodings**: from "Funzionamento e Specifiche del Processo di
  Trasmissione Offerte Mercato Retail" v5.0 (Acquirente Unico, 15/12/2025),
  section 7; 82 entries in `etl/codifiche.py` (source and URL in the module),
  including the frequency in `IDX_PREZZO_ENERGIA`.
- **Geographic zone codes**: `ZoneOfferta/REGIONE|PROVINCIA|COMUNE` are ISTAT
  codes (2, 3 and 6 digits, leading zeros significant); absent `ZoneOfferta`
  means whole national territory. Name/code tables in `offerte/zone.py` (source
  and URL in the module); contract in `cerca_offerte_contract.md`.
- **XML open-data URL**: `.../offerteML/AAAA_MM/PO_Offerte_E_MLIBERO_AAAAMMGG.xml`,
  default of `python -m etl scarica`.
- **"Prezzi storici" as the source of the monthly PUN**: `;`-separated CSV in
  cp1252, columns `AnnoMese` (`AAAAMM`) and `PUN (€/kWh)`, one value per month
  since 2020, converted to €/MWh, stored series `PUN_MENSILE` (`etl/pun.py`).
