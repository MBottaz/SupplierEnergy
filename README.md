# EnergySuppliers

Publishes the Italian free-market electricity offers over one SQLite file as a
read-only Datasette surface at `/offerteEE`, browsable by people and queryable
via URL (JSON) by AI agents. Sources: the Portale Offerte open data (offers
XML, parameters CSV), the ARERA seller-name export and the ARERA PLACET
monthly PUN workbook.

Public service: <https://energia.firewrks.net> (Italian homepage with the live
snapshot sentence from `stato`, the Markdown guide for AI agents at
<https://energia.firewrks.net/guide.md>, and the Italian Offerte Overview at
<https://energia.firewrks.net/offerteEE> with its AND filter bar).

## Quick start

```bash
uv sync                 # locked environment
just check              # lint, format, types, tests
just etl-fixture        # load the checked-in fixture into build/offerte.db
just etl-scarica        # or: download the current sources and load them
just datasette-locale
curl -fsS 'http://127.0.0.1:8001/offerte/stato.json'
```

Requirements: Python 3.11+, [`uv`](https://docs.astral.sh/uv/),
[`just`](https://just.systems/) and, for the Docker part, Docker Engine with the
Compose v2 plugin. The fixture offer has a far-future validity end, so it
stays active for local smoke tests and browsing.

## Repository layout

| Path | Purpose |
| --- | --- |
| `etl/` | Download, XML parsing, parameters, ARERA seller names and PUN loading, schema, decision tables, validation, atomic swap. Entry point: `python -m etl`. |
| `tests/` | Unit and integration tests, including XML security, ETL swap and library contracts. |
| `deploy/` | Compose overrides, `caddy/`, `datasette/`, `systemd/` units, `aggiorna-vps.sh` production update. |
| `docs/` | Everything about the current state of the project. Start from `docs/index.md`. |
| `data/` | Parameter CSV snapshot used by local commands and as manual fallback. |
| `build/`, `raw/` | Generated database and dated downloads (ignored by Git). |

## Commands

| Command | Does |
| --- | --- |
| `just check` | Lint, format check, type check, tests — the single verification command |
| `just etl-fixture` | Load the checked-in fixture into `build/offerte.db` |
| `just etl-reale` | Load an already downloaded full XML from `raw/2026-10-25/` |
| `just etl-scarica` | Download the current XML, parameters CSV and seller export and load the DB (network) |
| `just etl-pun` / `just etl-pun-file FILE` | Update the monthly PUN series only |
| `just datasette-locale` | Serve `build/offerte.db` with Datasette on `127.0.0.1:8001` |

The ETL can also run directly; commands print structured JSON and a failed
validation leaves the active database unchanged with a non-zero exit code:

```bash
uv run python -m etl locale --db build/offerte.db --raw path/to/offerte.xml \
  --parametri path/to/PO_Parametri_Mercato_Libero_E_AAAAMMGG.csv \
  --fornitori path/to/arera-venditori.zip --snapshot YYYY-MM-DD
uv run python -m etl scarica --db build/offerte.db --raw-dir raw
uv run python -m etl pun --db build/offerte.db --raw-dir raw
```

`scarica` downloads the dated parameters CSV and the current ARERA seller-name
export alongside the XML (a failed seller export is only a note); `--parametri`
(or `OFFERTE_PARAMETRI`) and `--fornitori` (or `OFFERTE_FORNITORI`) use local
files instead as manual fallbacks. `pun` reads the current ARERA PLACET page,
downloads the linked monthly workbook and loads the PUN series; `--file` (or
`just etl-pun-file`) still accepts a local `.xlsx` or the legacy
"Prezzi storici" `.csv`, and `--url` overrides the direct download.

## Docker

```bash
docker compose build                          # the ETL batch image
docker compose --profile etl run --rm offerte-etl   # one-shot ETL job, exits when done
docker compose -f compose.yml -f deploy/compose.local.yml up -d offerte-datasette  # local surface on 127.0.0.1:8001
docker compose up -d offerte-datasette caddy  # with the production override: surface and ingress
```

Datasette reloads itself after an atomic database swap; no restart is required.
On the VPS, `./deploy/aggiorna-vps.sh` runs pull, build, restart, ETL and
verification in one command.

Production adds `COMPOSE_FILE=compose.yml:deploy/compose.prod.yml` (Datasette at
`/offerteEE` in a pinned container, Caddy as the only public ingress, local
systemd timer at 05:00 Europe/Rome). Deploy, update, backup and shut-down
runbooks: `docs/architecture/deployment.md`.

## Configuration

Paths, ports and the public hostname are environment variables with deployment
defaults; the full table is in `docs/architecture/deployment.md`. An explicit
command-line option always wins over its variable.

## Where to read more

- `docs/index.md` — the map of all documentation (one file per component).
- `docs/architecture/index.md` — what the system is, component map, security.
- `docs/architecture/database.md` — tables, columns, values, join recipes.
- `docs/architecture/etl.md` — sources, parser, parameters, ETL run.
- `docs/architecture/web.md` — homepage and `/offerteEE` (Datasette) for people and agents.
- `docs/architecture/deployment.md` — configuration, image, Compose, runbook.
- `docs/open_questions.md` — unresolved codes and formulas, known limitations.
- `docs/todo/index.md` — what is planned, in priority order; `docs/past/` — done.
