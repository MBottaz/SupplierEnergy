# EnergySuppliers

Publishes the Italian free-market electricity offers as two read-only surfaces
over one SQLite file: a browsable table for people at `/offerteEE` and an API
for AI agents at `/mcp`. Sources: the Portale Offerte open data (offers XML,
parameters CSV) and the monthly PUN.

Public service: <https://energia.firewrks.net> (homepage with the instructions
for humans and agents).

## Quick start

```bash
uv sync                 # locked environment
just check              # lint, format, types, tests
just etl-fixture        # load the checked-in fixture into build/offerte.db
just etl-scarica        # or: download the current XML and load it
docker compose -f compose.yml -f deploy/compose.local.yml up --build -d offerte-mcp
curl -fsS http://127.0.0.1:8000/healthz
```

Requirements: Python 3.11+, [`uv`](https://docs.astral.sh/uv/),
[`just`](https://just.systems/) and, for the Docker part, Docker Engine with the
Compose v2 plugin. The fixture offer expired on 2026-10-10, so searches over it
return nothing: it only smoke-tests that the ETL and the server start.

## Repository layout

| Path | Purpose |
| --- | --- |
| `etl/` | Download, XML parsing, parameters and PUN loading, schema, validation, atomic swap. Entry point: `python -m etl`. |
| `offerte/` | Read-only query and calculation library plus the MCP server (`offerte.mcp`). |
| `tests/` | Unit and integration tests, including XML security, ETL swap, MCP discovery and a stdio MCP test. |
| `deploy/` | Compose overrides, `caddy/`, `datasette/`, `systemd/` units. |
| `docs/` | Everything about the current state of the project. Start from `docs/index.md`. |
| `data/` | Parameter CSV snapshot, mounted into the ETL and updated manually. |
| `build/`, `raw/` | Generated database and dated downloads (ignored by Git). |

## Commands

| Command | Does |
| --- | --- |
| `just check` | Lint, format check, type check, tests — the single verification command |
| `just etl-fixture` | Load the checked-in fixture into `build/offerte.db` |
| `just etl-reale` | Load an already downloaded full XML from `raw/2026-10-14/` |
| `just etl-scarica` | Download the current XML and load the DB (network) |
| `just etl-pun` / `just etl-pun-file FILE` | Update the monthly PUN series only |
| `just datasette-locale` | Serve `build/offerte.db` with Datasette on `127.0.0.1:8001` |

The ETL can also run directly; commands print structured JSON and a failed
validation leaves the active database unchanged with a non-zero exit code:

```bash
uv run python -m etl locale --db build/offerte.db --raw path/to/offerte.xml \
  --parametri path/to/PO_Parametri_Mercato_Libero_E_AAAAMMGG.csv --snapshot YYYY-MM-DD
uv run python -m etl scarica --db build/offerte.db --raw-dir raw --parametri path/to/parametri.csv
uv run python -m etl pun --db build/offerte.db --raw-dir raw
```

## Docker

```bash
docker compose build                          # the single image used by both processes
docker compose up -d offerte-mcp              # read-only MCP service on 127.0.0.1:8000
docker compose --profile etl run --rm offerte-etl   # one-shot ETL job, exits when done
docker compose restart offerte-datasette      # production: it keeps the replaced file open
```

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
- `docs/architecture/mcp.md` — the agent interface and the `cerca_offerte` contract.
- `docs/architecture/database.md` — tables, columns, values, join recipes.
- `docs/architecture/etl.md` — sources, parser, parameters, ETL run.
- `docs/architecture/web.md` — homepage and `/offerteEE`.
- `docs/architecture/deployment.md` — configuration, image, Compose, runbook.
- `docs/open_questions.md` — unresolved codes and formulas, known limitations.
- `docs/todo/index.md` — what is planned, in priority order; `docs/past/` — done.
