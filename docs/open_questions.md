# Open questions and technical debt

Known unresolved points. Nothing is guessed: work continues on everything else.
Cards in `docs/todo/` link to the `Q…` and `TD…` ids below.

## Open questions

- **Q1. Stability of the Prezzi storici file URL and its update cadence.** The
  monthly PUN CSV sits in `resources/cms/documents/` with an opaque name and no
  date: if the Portale replaces it, the download fails. The Open Data page still
  links the same URL and states “Ultimo aggiornamento: 07-10-2026”; the CSV
  responds with `Last-Modified: Wed, 07 Oct 2026 11:29:41 GMT` and its series
  ends at 2026-09 (checked 2026-12-31), while the ARERA PLACET workbook already
  publishes PUN Index GME for 2026-10 and 2026-11. The update cadence is
  therefore not monthly/reliable. The URL is a constant in `etl/pun.py` and can
  be overridden with `--url`; the failure is contained (a stale series, not a
  broken DB). A staleness warning (last month in series vs. today) is the
  accepted mitigation.
- **Q3. How `01` and `99` combine when both `TIPO_DISPACCIAMENTO` codes are
  declared.** Track v5.0 §1 point 10 makes the section repeatable: different
  codes may coexist, the same code cannot repeat (validation error 15), code
  `14` is the only one allowed for domestic offers (error 583), codes `11`–`13`
  are applied alternatively according to the customer's tutela service, and
  code `99` “può includere o aggiungersi ai precedenti”. Codes `09` and `10`
  are capacity-market charges (STG/MT) and `13` is DispBT (commercializzazione,
  rules v4.4 §3.5.2). Rules v4.4 §3.5.3.2 still give separate formulas for
  `01`, `02`, `14`, `15` and `99` only. The remaining ambiguity is whether a
  declared `99` value is already included in `01` or must be added: in the
  current load 164 offers declare both `01` and `99`, and their `NOME`/value
  pairs are mostly capacity-market-like but not distinguishable by an official
  rule; 65 offers declare none of `01`/`02`/`14`/`15`/`99`. A convention is
  needed before pricing them.

## Technical debt

- **TD2. Datasette serves the old snapshot until restarted.** Datasette has no
  swap detection and `--immutable` is not used. The daily `offerte-etl.service`
  restarts it after a successful swap; a manual `docker compose --profile etl
  run --rm offerte-etl` still needs the explicit restart
  (`docs/architecture/deployment.md`).
- **TD3. Deployments and updates are manual** (`git pull`, build, `up -d`):
  deliberate, no auto-deploy polling. See `todo/operations-runbook.md`.
- **TD4. Monolithic modules.** `etl/__main__.py`
  (parsing, dispatch, printing) and `etl/esegui.py` (validation/swap helpers) mix
  concerns.
- **TD5. Expired fixture.** `tests/fixtures/offerta_estratto.xml` expired on
  2026-10-10, so the default validity filter returns nothing on the fixture DB;
  it is only a smoke test. Real data is needed for non-empty searches.
- **TD6. `Sconto/*` is stored as parallel lists.** `extra_json` keeps each
  discount field as its own list, and in 55 offers the lists have different
  lengths: pairing the fields of one discount by index is lossy. Structured
  discount blocks are needed before applying discounts.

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
  homepage and Datasette metadata: “Portale Offerte (Acquirente Unico), sezione
  Open data”.
  The non-commercial wording governs the rest of the site: re-check before any
  commercial use. The calculation rules below are **outside** the Open data
  section: cite them, do not redistribute the files.
- **Seller names (Q2 resolved)**: ARERA "Ricerca operatori"
  (`https://www.arera.it/area-operatori/ricerca-operatori`), export "Estrai
  tutti i venditori del mercato libero elettrico in formato excel"
  (`https://www.arera.it/fileadmin/ricercaoperatori/export-mercato-vend<data_ora>.zip`).
  The page generates the link with a timestamp in the file name and states no
  fixed update cadence; the ETL reads the current link from the page on every
  `scarica` run. The zip contains one `.xlsx` with `RAGIONE SOCIALE` and
  `PARTITA IVA` (plus address, site and contacts). Policy: the latest exported
  name for each VAT number; after a merger or rename the current VAT number
  keeps the current name, and an old VAT number absent from the export falls
  back to `NULL` (`piva` and `url_sito` stay in the offer and are never used to
  guess a name); duplicate VAT numbers with different names reject the file.
  `url_sito` is not a proxy (352 distinct domains for 344 VAT numbers, 33 with
  several variants). Implementation: `etl/fornitori.py`.
- **Official calculation rules** (source of every formula used by the estimate):
  “Regole per il calcolo della Spesa annua stimata per l'energia elettrica”,
  Acquirente Unico, v4.4 of 23/12/2026, 50 pages, sections 3.5 (free market EE),
  3.1.4 (network tariff), 3.1.5 (system charges), 3.1.6 (taxes), 5 (forwards),
  appendix (parameter units, BTA table);
  `https://www.ilportaleofferte.it/portaleOfferte/resources/cms/documents/b943924c94e11c905fd24042726275d1.pdf`.
  “Regole per il calcolo degli indicatori sintetici di prezzo”, v2.0 of
  17/03/2026, 35 pages (synthetic indicators, band profiles, discount rule);
  `https://www.ilportaleofferte.it/portaleOfferte/resources/cms/documents/0f7a9b80925931637af9050c90350ee2.pdf`.
- **Track decodings**: from "Funzionamento e Specifiche del Processo di
  Trasmissione Offerte Mercato Retail" v5.0 (Acquirente Unico, 15/12/2025),
  section 7; 95 entries in `etl/codifiche.py` (source and URL in the module),
  including the frequency in `IDX_PREZZO_ENERGIA`, `TIPOLOGIA_FASCE` structures
  and `DOMESTICO_RESIDENTE` (`01` residente, `02` non residente, `03` tutte).
- **Band structures** (`TipoPrezzo/TIPOLOGIA_FASCE`), confirmed by the `fascia`
  of the components: `01` monorario (F1), `03` triorario (F1, F2, F3), `91`
  biorario (F1, F23); `07` is a Peak/OffPeak structure (fasce `07`, `08`) that
  the official formulas do not define.
- **Scope of the estimate**: only the electricity supply contract for domestic
  and non-domestic customers (`tipo_cliente` `01` and `02`, the only values in
  the data).
- **Geographic zone codes**: `ZoneOfferta/REGIONE|PROVINCIA|COMUNE` are ISTAT
  codes (2, 3 and 6 digits, leading zeros significant); absent `ZoneOfferta`
  means whole national territory. Name/code tables in `etl/zone.py` (source
  and URL in the module).
- **XML open-data URL**: `.../offerteML/AAAA_MM/PO_Offerte_E_MLIBERO_AAAAMMGG.xml`,
  default of `python -m etl scarica`.
- **Parameters CSV URL**: `.../opendata/csv/parametriML/AAAA_MM/PO_Parametri_Mercato_Libero_E_AAAAMMGG.csv`,
  listed on the Open Data page; the `parametri/PO_Parametri_E_…` URL serves the
  same content. The date in the filename is the reference date.
- **"Prezzi storici" as the source of the monthly PUN**: `;`-separated CSV in
  cp1252, columns `AnnoMese` (`AAAAMM`) and `PUN (€/kWh)`, one value per month
  since 2020, converted to €/MWh, stored series `PUN_MENSILE` (`etl/pun.py`).
- **Monthly PUN weighting (Q5 resolved)**: the monthly PUN Index GME is the
  arithmetic monthly mean of the interval PUN Index GME values, not a
  month-level quantity-weighted average. GME DTF n. 25 MPE of 31/12/2024
  defines the PUN Index GME for each minimum market time interval as the
  average of zonal prices weighted by the quantities purchased on the MGP.
  ARERA's PLACET publication (“Valore consuntivo medio aritmetico mensile del
  PUN Index GME differenziato per fasce”, comma 20.1 of deliberation
  555/2017/R/com,
  `https://www.arera.it/fileadmin/allegati/consumatori/offerte_placet/11-26_pubblicazione_prezzo_PLACET_EEL.xlsx`)
  labels the monthly value “media aritmetica mensile” and matches the Prezzi
  storici column exactly for 2025-01–2026-09 (e.g. 2026-09: 0.207542 €/kWh);
  the same workbook already has 2026-10 (0.230817) and 2026-11 (0.248848).
  The Portale does not use this index for variable offers (it uses quarterly
  forwards); the series is only a scenario index for us.
- **Dispacciamento parameter composition (Q4 resolved)**: TIDE rev. 4
  (227/2025/R/eel Allegato A, art. 4–25.2) defines the dispacciamento charge as
  the sum of the Terna components (uplift/MSD, essential units, Terna costs,
  modulation, missed production, other items); capacity production
  (`capprod`) was removed and replaced by the capacity market. In the
  2026-10-14 parameter file, `cdispd` = average of `cpty_mrkt_1..3`
  (0.005899) + `msd` + `modeol` + `uniess` + `terna` + `interr` + `capprod`
  (0.010877) = 0.016776 exactly; its description matches the rules' `CdispD`
  (code `14`, TIDE + capacity average). Hence `cdispd` already includes the
  listed Terna components and must not be summed with them: code `01` prices
  the TIDE value (the Terna components, without capacity), code `14` prices
  `cdispd`.
- **Track semantics of `TIPO_DISPACCIAMENTO`**: track v5.0 §1 point 10 and
  §7: the section is repeatable, different codes coexist and the same code
  cannot repeat (error 15); `14` is the only code allowed for domestic offers
  (error 583); `11`–`13` are applied alternatively according to the customer's
  tutela service; `99` may include or add to the previous codes; `09` and `10`
  are capacity-market charges (STG/MT) and `13` is DispBT. See Q3 for the
  unresolved `01` + `99` combination.
