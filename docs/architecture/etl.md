# ETL

The batch process that turns the four public sources into `offerte.db`. Tables
and columns: `database.md`. Image, Compose service, timer and lock: see
`deployment.md`. Facts about the real XML: `../reference/xml-validation-2026-12-31.md`.

## Sources (URLs verified, never invented)

1. **Offers XML**: Portale Offerte by ARERA (open data), electricity, free
   market; URL `.../offerteML/AAAA_MM/PO_Offerte_E_MLIBERO_AAAAMMGG.xml`, the
   default of `python -m etl scarica`. Only HTTPS to the allowlisted host,
   conditional download (ETag / If-Modified-Since); matching SHA-256 means no
   rebuild.
2. **Parameters CSV**: `PO_Parametri_Mercato_Libero_E_AAAAMMGG.csv`, columns
   `nome_parametro,valore,descrizione`, ~100 rows. `python -m etl scarica`
   downloads it from the dated open-data path `.../parametriML/AAAA_MM/` at the
   same time as the XML. The date in the filename is the reference date:
   stored with the values. `--parametri` (or `OFFERTE_PARAMETRI`) overrides it
   with a local file as manual fallback.
3. **Seller names**: the ARERA "Ricerca operatori" export of free-market
   electricity sellers (Anagrafica Operatori), a zip with one `.xlsx` carrying
   `RAGIONE SOCIALE` and `PARTITA IVA`. The page publishes a timestamped link
   that `python -m etl scarica` reads on each run; source URL, cadence and
   merger/unmatched-VAT policy are in `../open_questions.md` (verified facts).
   `--fornitori` (or `OFFERTE_FORNITORI`) overrides the download with a local
   zip/xlsx.
4. **PUN**: the monthly series from the ARERA PLACET workbook linked by the
   PLACET page (`.../offerte_placet/MM-YY_pubblicazione_prezzo_PLACET_EEL.xlsx`).
   `python -m etl pun` reads the current link from the page, parses the xlsx
   with the standard library (`zip` + XML) and loads the monorario `Media
   mensile` values (`P_INGM monorario (€/kWh)`, converted to €/MWh) as series
   `PUN_MENSILE`. The old Portale Offerte "Prezzi storici" CSV is still accepted
   via `--file`/`--url`; the format is detected from the content. Source,
   cadence and licence: `../open_questions.md` (verified facts).
5. **Calculation rules**: the official Portale Offerte documents for the annual
   expenditure and the synthetic indicators, cited with URL and version in
   `../open_questions.md` (verified facts). They are documentation, not data:
   they are cited, not downloaded or redistributed.

Terms of use and source citations: `../open_questions.md`.

## Parser

The full XML is never read by an agent. The parser:

1. is built from the official track (v5.0, section 7, in `etl/codifiche.py`) and
   the fixture `tests/fixtures/offerta_estratto.xml`;
2. is **streaming** (`iterparse`, memory freed at every `<offerta>`) and hardened
   against DTD/external entities (`defusedxml`: external entities and network
   disabled);
3. is **tolerant**: every unexpected path or element goes into `extra_json` and
   is counted in `etl_run.percorsi_sconosciuti`; it never fails the load;
4. is validated on real data with aggregate SQL queries on the DB (unknown
   paths, distinct code values, repeated elements, empty fields, date range,
   duplicates); the summary is in `../reference/xml-validation-2026-12-31.md`.

## Normalization

- dates `dd/mm/yyyy_hh:mm:ss` → ISO 8601, time zone Europe/Rome; default queries
  filter `data_fine >= today`;
- prices read with `Decimal`, stored `REAL`, with the original unit of measure;
- free text from sellers: strip control characters and truncate.

The DB is rebuilt from scratch on every run from the latest raw file, copying
from the previous one only `parametro`, `pun` and `etl_run`; `fornitore` is
rebuilt from the current ARERA export and left empty if none is supplied. The
decision tables `offerte_attive` and `stato` are materialized in the new DB
before the swap (`database.md` §12). The PUN-only update (`python -m etl pun`)
does not rebuild the offers: it starts from a copy of the active DB, updates
`pun`, refreshes `stato`, and goes through the same atomic swap, so even this
command never modifies the active DB in place. `pun` is the only command that
downloads from the ARERA PLACET page and workbook; a failed link extraction or
invalid workbook leaves the active DB unchanged.

## Parameters file

From the file `data/PO_Parametri_Mercato_Libero_E_20261014.csv` (100 rows):

- Names follow a pattern: component prefix (`acc`, `arim`, `asos`, `dis`, `iva`,
  `pcv`…), customer category (`_d`/`_nd`/`_a`, `_dr`/`_dnr`, `_b1`…`_b6`) and
  type (`_c` energy, `_f` fixed charge, `_p` power).
- **The units are not in the file**: €/kWh, €/year or €/POD/year, €/kW/year, odd
  amounts (`acc_a_h_h` = 4820.0, `gamma` = -73.5737) and dimensionless values
  (`lambda` = 0.1) coexist. The metadata is not inferred from the names: units,
  customer categories and BTA bands come from the official documents cited in
  `../open_questions.md` (verified facts).
- All rows are always loaded as-is.
- `python -m etl scarica` downloads the dated CSV together with the XML; a
  local file passed with `--parametri` (or `OFFERTE_PARAMETRI`) overrides it.
- The filename date is validated before loading; a malformed name blocks the
  swap.
- Mandatory parameters checked by the ETL (`pcv_a`, `pcv_c`, `iva_a`, `iva_c`,
  `lambda`): if missing, the swap is blocked.

## Seller names

`etl/fornitori.py` reads the current export with the standard library (`zip` +
XML, no new dependency) and replaces `fornitore` with `(piva, ragione_sociale)`
rows. It is a lookup, not a join that can fail: a `piva` absent from the export
gets `nome_fornitore = NULL` in `offerte_attive`, while `piva` and `url_sito`
stay unchanged. Duplicate VAT numbers with different names, a malformed zip/xlsx
or missing columns make the explicit file invalid (`fornitori_non_validi`,
swap blocked). If `scarica` cannot download the ARERA page/export, the run still
succeeds with an empty mapping and a note in `etl_run`.

## Run

1. Download the XML and, when not overridden, the dated parameters CSV and the
   ARERA seller export into a temporary folder with timeout, size limit
   (100 MB), allowlisted hosts only (`www.ilportaleofferte.it`,
   `ilportaleofferte.it`, `www.arera.it`), HTTPS only. A failed seller-export
   download is only a note; the XML and parameters failures are fatal.
2. Raw files are saved temporarily under `raw/AAAA-MM-GG/`. After a successful
   swap they may be removed; on error they remain until diagnosis.
3. New DB → load `fornitore` (if present) → materialize `offerte_attive` and
   `stato` → `PRAGMA integrity_check` → checks: offers ≥ 50% of the previous
   run, no null or duplicate keys, mandatory parameters present, latest PUN
   recent (warning only).
4. If everything passes: atomic rename, previous version as `offerte.db.prev`,
   and the non-DB `stato.txt` homepage snippet is written atomically from the
   new `stato` row (`OFFERTE_STATO_FILE`, by default beside the DB). If not:
   active DB and previous snippet untouched, error recorded in `etl_run`, exit
   code ≠ 0.
5. Idempotent; overlapping runs are refused by the lock in the database
   directory (exit code 3, `deployment.md`).
6. Scheduled by a host systemd timer once a day, which runs the batch through
   Compose; Datasette detects the replaced DB file and reloads itself only after
   a successful swap (`deployment.md`, `web.md`).

`offerte.db`, `.new`, `.prev` and `etl.lock` must stay in the same directory, on
the same persistent volume, so that the rename is atomic and the lock is shared.
The homepage snippet is a separate non-DB file (`stato.txt` plus its `.new`
temporary during the atomic replace) in its own `offerte-stato` volume.

## Entry point

`python -m etl` with the subcommands `locale`, `scarica` and `pun`; commands
print structured JSON, and a failed validation leaves the active database
unchanged and returns a non-zero exit code. Command lines: `README.md`.
