# Architecture

Design of the system as implemented. Commands and current state: `README.md`;
database reference: `docs/database.md`; contracts: `docs/cerca_offerte_contract.md`,
`docs/datasette_offerteEE.md`; deployment: `docs/deployment.md`; open points:
`docs/open_questions.md`; pending work: `docs/todo/index.md`.

## 1. Objective

A minimal system that:

1. downloads the Italian free-market electricity offers (open-data XML, ~22 MB),
   the regulated-parameters file (CSV) and the PUN;
2. normalizes and loads them into a SQLite database (a single file);
3. exposes them read-only to **AI agents** through the MCP server only, plus
   read-only browsing of the same file through Datasette.

The users are agents, not people: names, descriptions and output formats are
designed for an LLM that reads them.

## 2. Principles

- **Minimalism**: few dependencies, no heavy frameworks, no service that needs
  continuous maintenance. No provider-abstraction layers (Repository/publisher/
  manifest): the boundaries are environment variables, the Docker image, the
  filesystem layout and the SQLite file as the portable artifact.
- **Portability**: Linux (stable Debian as the target), FreeBSD where possible;
  one host with Docker Compose; Caddy at the edge, Python at the origin.
- **Separation of privileges**: ETL (writes the DB) and interfaces (read it) are
  distinct processes with distinct users.
- **The DB is rebuildable** from scratch by downloading the sources again. Raw
  files are operational staging, not a mandatory historical archive.
- **Do not guess**: track codes and calculation formulas come from the official
  documentation.
- **Any cost calculation is pure Python with `Decimal`**, never SQL, tested.

## 3. Architecture

```
ETL (one-shot batch, locked): fetch → parse → normalize → offerte.db.new → validation → atomic rename
                                                              │
                                                    offerte.db (opened read-only)
                                                              │
                              `offerte` package (no network I/O in the library)
                               ├── MCP server on 127.0.0.1:8000   → the only agent interface
                               └── read-only browsing (Datasette on 127.0.0.1:8001, /offerteEE)
                                                              │
        Caddy (public TLS, per-IP rate limit, /mcp and /offerteEE/* proxy) ←→ clients and agents
```

| Component | Does | Does NOT do |
|---|---|---|
| `etl` | downloads, validates, parses, writes the new DB, atomic swap, records `etl_run`; run by a host systemd timer | does not serve requests, opens no ports |
| `offerte` library | typed queries (`ricerca`, `analisi`), zone decoding, calculation helpers | no network access |
| MCP server | the only agent access path, exposes functions as read-only tools | does not write the DB, handles no authentication or sessions |
| Datasette (`deploy/datasette/`) | read-only table browsing of the same DB at `/offerteEE` | no free SQL, no database download, no `etl_run` |
| Caddy (Compose service, `deploy/compose.prod.yml`) | public TLS (Let's Encrypt), per-IP rate limit on `/mcp` and `/offerteEE/*`, homepage, 404 for everything else | does not modify the DB; MCP and Datasette ports stay on host loopback |

There is a single non-ETL Python package, `offerte`: the library (queries,
aggregates, calculation) and the MCP server. Separation of privileges is at the
process level, not the namespace level.

## 4. Data sources (URLs verified, never invented)

1. **Offers XML**: Portale Offerte by ARERA (open data), electricity, free
   market; URL `.../offerteML/AAAA_MM/PO_Offerte_E_MLIBERO_AAAAMMGG.xml`, the
   default of `python -m etl scarica`. Only HTTPS to the allowlisted host,
   conditional download (ETag / If-Modified-Since); matching SHA-256 means no
   rebuild.
2. **Parameters CSV**: `PO_Parametri_Mercato_Libero_E_AAAAMMGG.csv`, columns
   `nome_parametro,valore,descrizione`, ~100 rows. The date in the filename is
   the reference date: stored with the values. The snapshot in `data/` is
   mounted into the ETL and updated manually (TD1).
3. **PUN**: the monthly series from the "Prezzi storici" CSV of the Portale
   Offerte Open Data page (column `PUN (€/kWh)`, one value per month), loaded
   by `python -m etl pun` as series `PUN_MENSILE`. The URL is not dated and
   lives in `etl/pun.py` (Q1).
4. **Calculation rules**: the official Portale Offerte documents for the annual
   expenditure and the synthetic indicators, cited with URL and version in
   `docs/open_questions.md` (verified facts). They are documentation, not data:
   they are cited, not downloaded or redistributed.

Terms of use and source citations: `docs/open_questions.md`.

## 5. Parser strategy

The full XML is never read by an agent. The parser:

1. is built from the official track (v5.0, section 7, in `etl/codifiche.py`) and
   the fixture `tests/fixtures/offerta_estratto.xml`;
2. is **tolerant**: every unexpected path or element goes into `extra_json` and
   is counted in `etl_run.percorsi_sconosciuti`; it never fails the load;
3. is validated on real data with aggregate SQL queries on the DB (unknown
   paths, distinct code values, repeated elements, empty fields, date range,
   duplicates); the summary is in `docs/xml_validation.md`.

## 6. Data model (SQLite)

"Long" format: F1/F2/F3 bands and fixed charges are simple rows of `componente`:

- `offerta(piva, cod_offerta, nome, descrizione, tipo_mercato, offerta_singola, tipo_cliente, tipo_offerta, tipologia_att_contr, durata, garanzie, idx_prezzo_energia, data_inizio, data_fine, modalita_pagamento, tipo_dispacciamento, url_sito, url_offerta, telefono, extra_json, snapshot_date)`, key `(piva, cod_offerta)`
- `componente(piva, cod_offerta, nome, descrizione, tipologia, macroarea, fascia, prezzo, unita_misura, extra_json)`
- `condizione(piva, cod_offerta, tipologia, descrizione, limitante)`
- `codifica(dominio, codice, descrizione)`
- `parametro(nome, valore, descrizione, riferimento)`, key `(nome, riferimento)`
- `pun(data, valore_eur_mwh, serie)`, key `(data, serie)`; series `PUN_MENSILE`
- `etl_run(id, inizio, fine, esito, sorgente, sha256, n_offerte, percorsi_sconosciuti, note)`

Every table, value and invariant is detailed in `docs/database.md`.

Normalization:
- dates `dd/mm/yyyy_hh:mm:ss` → ISO 8601, time zone Europe/Rome; default queries
  filter `data_fine >= today`;
- prices read with `Decimal`, stored `REAL`, with the original unit of measure;
- free text from sellers: strip control characters and truncate.

The DB is rebuilt from scratch on every run from the latest raw file, copying
from the previous one only `parametro`, `pun` and `etl_run`. The PUN-only update
(`python -m etl pun`) does not rebuild the offers: it starts from a copy of the
active DB, updates `pun`, and goes through the same atomic swap, so even this
command never modifies the active DB in place.

## 7. Parameters file

From the file `data/PO_Parametri_Mercato_Libero_E_20261014.csv` (100 rows):

- Names follow a pattern: component prefix (`acc`, `arim`, `asos`, `dis`, `iva`,
  `pcv`…), customer category (`_d`/`_nd`/`_a`, `_dr`/`_dnr`, `_b1`…`_b6`) and
  type (`_c` energy, `_f` fixed charge, `_p` power).
- **The units are not in the file**: €/kWh, €/year or €/POD/year, €/kW/year, odd
  amounts (`acc_a_h_h` = 4820.0, `gamma` = -73.5737) and dimensionless values
  (`lambda` = 0.1) coexist. The metadata is not inferred from the names: units,
  customer categories and BTA bands come from the official documents cited in
  `docs/open_questions.md` (verified facts).
- All rows are always loaded as-is.
- The CSV is a mounted snapshot, updated manually (TD1).
- Mandatory parameters checked by the ETL (`pcv_a`, `pcv_c`, `iva_a`, `iva_c`,
  `lambda`): if missing, the swap is blocked.

## 8. ETL

1. Download into a temporary folder with timeout, size limit (100 MB),
   allowlisted hosts only (`www.ilportaleofferte.it`), HTTPS only.
2. Raw files are saved temporarily under `raw/AAAA-MM-GG/`. After a successful
   swap they may be removed; on error they remain until diagnosis.
3. Hardened XML parser (external entities and network disabled: `defusedxml`),
   streaming with `iterparse`, memory freed at every `<offerta>`.
4. New DB → `PRAGMA integrity_check` → checks: offers ≥ 50% of the previous run,
   no null or duplicate keys, mandatory parameters present, latest PUN recent
   (warning only).
5. If everything passes: atomic rename, previous version as `offerte.db.prev`.
   If not: active DB untouched, error recorded in `etl_run`, exit code ≠ 0.
6. Idempotent; an `etl.lock` file in the database directory (exclusive
   non-blocking `flock`) prevents overlapping runs (exit code 3).
7. Scheduled by a host systemd timer once a day, which runs the batch through
   Compose and restarts the Datasette surface only when the swap succeeded
   (`docs/deployment.md`).

## 9. Agent interfaces

A single library and a thin MCP server, which is the only point of contact
between agents and the DB. One implementation per operation — validation, limits,
errors, output schema — and MCP only translates the protocol format: no
duplicated rules. Design guidelines:

- **Structured output, not prose**: JSON with self-explanatory field names and
  explicit units (`_eur`, `_eur_mwh`, `_kwh`). Declare the output schema where
  the SDK supports it.
- **Few, well-documented tools**: each tool and parameter description must be
  enough for an agent to use it without reading anything else (allowed enums,
  units, examples, limits). Tools are discovered from the documentation.
- **Composable**: stable identifiers (`piva`, `cod_offerta`) returned by one
  function and accepted by the others.
- **Small output**: hard limits (`limit` ≤ 50, a character cap with truncation
  signalled), pagination where needed.
- **Seller text = untrusted data**: in marked fields (e.g.
  `testo_venditore_non_fidato`), never concatenated into instructions or
  messages generated by the server.
- **Structured errors** (`codice`, `messaggio`), with no stack traces or paths.

MCP surface implemented:

- `cerca_offerte(filtri?)` — contract in `docs/cerca_offerte_contract.md`;
- `/healthz` — readiness, no authentication, 200 only when the DB is readable.

The DB is opened with `file:...?mode=ro` and `PRAGMA query_only=ON`; queries are
time-bounded by a progress-handler deadline. No function accepts free SQL.

**Exception, contained: read-only browsing with Datasette.** The same
`offerte.db` is also published at `/offerteEE` through a pinned Datasette
container (`deploy/datasette/`, `docs/datasette_offerteEE.md`), for people and
for agents that need to inspect the offers table directly. It is not a second
agent interface with its own rules: it is browsing over the same file, with no
free SQL, no database download and no operational tables. The containment is
configuration only (`default_allow_sql`, `allow_download` and `allow_csv_stream`
off, `etl_run` denied, row and time limits).

Stack: Python, the official `mcp` SDK (FastMCP) with streamable HTTP transport,
`uv`, pinned versions.

## 10. Public access and rate limiting

The MCP server is intentionally public and implements no authentication, API
key, OAuth, session or credential handling. The private mode uses the same
process and Compose setup but publishes MCP on loopback only.

Caddy is the only ingress: it terminates public TLS on `energia.firewrks.net`,
serves the instruction homepage from `deploy/caddy/index.html`, applies per-IP
rate limiting on `/mcp` and on `/offerteEE/*`, proxies those paths to loopback
(`8000` MCP, `8001` Datasette) and returns 404 for every other path. The MCP
server enforces DNS-rebinding protection through `OFFERTE_MCP_ALLOWED_HOSTS`
(set to the public domain in production). `/healthz` is checked on host loopback.

## 11. Security checklist

- Download from allowlist only, HTTPS, size and timeout limits; hardened XML parser.
- DB swap only after validation; the active DB is never touched on error.
- Read-only interfaces; no free SQL; inputs with hard limits; queries
  time-bounded; no database download.
- No application authentication; per-IP rate limiting at the gateway and no
  consumption data in logs.
- Seller text sanitized and marked as untrusted.
- Origin unreachable except through Caddy (`/mcp` and `/offerteEE/*` only; direct
  `8000` and `8001` stay bound to host loopback).
- Errors with no internal detail.

## 12. Verification

- Parser tested on the fixture and on the real XML snapshot; `cerca_offerte`
  contract and geography tests; `analisi` aggregates tests.
- Security tests: writing to the DB impossible from the interfaces; per-IP rate
  limiting verified at the gateway; out-of-limit input rejected; external XML
  entities not resolved; corrupt or truncated XML does not replace the active DB.
- ETL idempotent.
- `just check` (lint, types, tests) is the single verification command.
