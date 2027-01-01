# Architecture

Map of the system as implemented. Each component has its own file; this page
only says what the parts are, how they relate and the cross-cutting rules.

## 1. What the system does

1. downloads the Italian free-market electricity offers (open-data XML, ~22 MB),
   the regulated-parameters file (CSV), the ARERA seller names and the PUN;
2. normalizes and loads them into a single SQLite file (`offerte.db`);
3. exposes that file read-only through **Datasette** at `/offerteEE`: a
   browsable table for people and a URL-queryable JSON API for **AI agents**,
   fronted by an instruction homepage at `/`.

## 2. Principles

- **Minimalism**: few dependencies, no heavy frameworks, nothing that needs
  continuous maintenance. No provider-abstraction layers: the boundaries are
  environment variables, the Docker image, the filesystem layout and the SQLite
  file as the portable artifact.
- **Portability**: Linux (stable Debian as the target), one host with Docker
  Compose; Caddy at the edge, Datasette at the origin.
- **Separation of privileges**: the ETL (writes the DB) and the interface (reads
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
                                   Datasette on 127.0.0.1:8001 (/offerteEE)
                                                              │
              Caddy (public TLS, per-IP rate limit, /offerteEE/* proxy, homepage) ←→ clients and agents
```

| Component | Does | Does NOT do | Documented in |
|---|---|---|---|
| `etl` | downloads, validates, parses, writes the new DB, atomic swap, records `etl_run`; run by a host systemd timer | serve requests, open ports | `etl.md` |
| Datasette (`deploy/datasette/`) | the only query surface: read-only table browsing and URL-based JSON output of the same DB at `/offerteEE` | free SQL, database download, `etl_run` writes | `web.md` |
| Caddy (Compose service, `deploy/compose.prod.yml`) | public TLS (Let's Encrypt), per-IP rate limit on `/offerteEE/*`, homepage, 404 for everything else | modify the DB; Datasette stays on host loopback | `web.md`, `deployment.md` |

The only Python package is `etl`; Datasette is a pinned third-party container.
Separation of privileges is at the process level.

## 4. Public access

The public service implements no authentication, API key, OAuth, session or
credential handling.

Caddy is the only ingress: it terminates public TLS on `energia.firewrks.net`,
serves the Italian homepage (server-rendered with the live `stato` sentence)
and the Markdown agent guide (`/guide.md`) from `deploy/caddy/`, applies per-IP
rate limiting on `/offerteEE/*`, proxies that path to loopback (`8001`,
Datasette) and returns an Italian 404 for every other path.

## 5. Security checklist

- Download from allowlist only, HTTPS, size and timeout limits; hardened XML
  parser (`defusedxml`, no DTD, no external entities).
- DB swap only after validation; the active DB is never touched on error.
- Read-only interfaces; no free SQL; inputs with hard limits; queries
  time-bounded; no database download.
- No application authentication; per-IP rate limiting at the gateway and no
  consumption data in logs.
- Seller text sanitized and marked as untrusted.
- Origin unreachable except through Caddy (`/offerteEE/*` only; direct `8001`
  stays bound to host loopback).
- Errors with no internal detail.

## 6. Verification

- Parser tested on the fixture and on the real XML snapshot; ETL, parameters,
  ARERA seller names, PUN and swap tests.
- Security tests: writing to the DB impossible from the interface; per-IP rate
  limiting verified at the gateway; out-of-limit input rejected; external XML
  entities not resolved; corrupt or truncated XML does not replace the active DB.
- ETL idempotent.
- `just check` (lint, types, tests) is the single verification command.
