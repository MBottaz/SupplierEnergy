# Architecture

Map of the system as implemented. Each component has its own file; this page
only says what the parts are, how they relate and the cross-cutting rules.

## 1. What the system does

1. downloads the Italian free-market electricity offers (open-data XML, ~22 MB),
   the regulated-parameters file (CSV) and the PUN;
2. normalizes and loads them into a single SQLite file (`offerte.db`);
3. exposes that file read-only: to **AI agents** through the MCP server
   (`/mcp`), and to **people** through a browsable table (`/offerteEE`) plus an
   instruction homepage (`/`).

The primary users are agents: names, descriptions and output formats are
designed for an LLM that reads them.

## 2. Principles

- **Minimalism**: few dependencies, no heavy frameworks, nothing that needs
  continuous maintenance. No provider-abstraction layers: the boundaries are
  environment variables, the Docker image, the filesystem layout and the SQLite
  file as the portable artifact.
- **Portability**: Linux (stable Debian as the target), one host with Docker
  Compose; Caddy at the edge, Python at the origin.
- **Separation of privileges**: the ETL (writes the DB) and the interfaces (read
  it) are distinct processes with distinct users.
- **The DB is rebuildable** from scratch by downloading the sources again. Raw
  files are operational staging, not a mandatory historical archive.
- **Do not guess**: track codes and calculation formulas come from the official
  documentation.
- **Any cost calculation is pure Python with `Decimal`**, never SQL, tested.

## 3. Component map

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

| Component | Does | Does NOT do | Documented in |
|---|---|---|---|
| `etl` | downloads, validates, parses, writes the new DB, atomic swap, records `etl_run`; run by a host systemd timer | serve requests, open ports | `etl.md` |
| `offerte` library | typed queries (`ricerca`, `analisi`), zone decoding, calculation helpers | network access | `mcp.md`, `database.md` |
| MCP server | the only agent access path, exposes functions as read-only tools | write the DB, handle authentication or sessions | `mcp.md` |
| Datasette (`deploy/datasette/`) | read-only table browsing of the same DB at `/offerteEE` | free SQL, database download, `etl_run` | `web.md` |
| Caddy (Compose service, `deploy/compose.prod.yml`) | public TLS (Let's Encrypt), per-IP rate limit on `/mcp` and `/offerteEE/*`, homepage, 404 for everything else | modify the DB; MCP and Datasette ports stay on host loopback | `web.md`, `deployment.md` |

There is a single non-ETL Python package, `offerte`: the library (queries,
aggregates, calculation) and the MCP server. Separation of privileges is at the
process level, not the namespace level.

## 4. Public access

The MCP server is intentionally public and implements no authentication, API
key, OAuth, session or credential handling. The private mode uses the same
process and Compose setup but publishes MCP on loopback only.

Caddy is the only ingress: it terminates public TLS on `energia.firewrks.net`,
serves the instruction homepage from `deploy/caddy/index.html`, applies per-IP
rate limiting on `/mcp` and on `/offerteEE/*`, proxies those paths to loopback
(`8000` MCP, `8001` Datasette) and returns 404 for every other path. The MCP
server enforces DNS-rebinding protection through `OFFERTE_MCP_ALLOWED_HOSTS`
(set to the public domain in production). `/healthz` is checked on host loopback.

## 5. Security checklist

- Download from allowlist only, HTTPS, size and timeout limits; hardened XML
  parser (`defusedxml`, no DTD, no external entities).
- DB swap only after validation; the active DB is never touched on error.
- Read-only interfaces; no free SQL; inputs with hard limits; queries
  time-bounded; no database download.
- No application authentication; per-IP rate limiting at the gateway and no
  consumption data in logs.
- Seller text sanitized and marked as untrusted.
- Origin unreachable except through Caddy (`/mcp` and `/offerteEE/*` only; direct
  `8000` and `8001` stay bound to host loopback).
- Errors with no internal detail.

## 6. Verification

- Parser tested on the fixture and on the real XML snapshot; `cerca_offerte`
  contract and geography tests; `analisi` aggregates tests.
- Security tests: writing to the DB impossible from the interfaces; per-IP rate
  limiting verified at the gateway; out-of-limit input rejected; external XML
  entities not resolved; corrupt or truncated XML does not replace the active DB.
- ETL idempotent.
- `just check` (lint, types, tests) is the single verification command.
