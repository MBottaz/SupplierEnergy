# Documentation index

`docs/` holds only the **current** architecture and reference of what exists in
the codebase. Past and future do not live here: future work is a card in
`docs/todo/`, completed work is in `docs/done/` (workflow: `docs/AGENTS.md`).
The root `README.md` is the overview, commands and current state.

## Current design and reference

- `architecture.md` — design: objective, principles, sources, parser strategy, data model, ETL, agent interfaces, public access, security and verification.
- `database.md` — the SQLite artifact in detail: every table and column, possible values, `extra_json` conventions, join recipes and invariants.
- `cerca_offerte_contract.md` — contract of the `cerca_offerte` function and MCP tool.
- `xml_validation.md` — aggregate facts about the real XML loaded by the ETL; regenerate it when parser or schema changes.
- `deployment.md` — Docker image, Compose services, runtime layout, runbook (local machine and VPS), lock, readiness, Caddy ingress.
- `datasette_offerteEE.md` — the `/offerteEE` read-only browsing surface: Datasette settings and containment, Caddy routes, deployment.

## Open points

- `open_questions.md` — unresolved codes, formulas, sources and terms of use (`Q…`), plus known technical debt (`TD…`).

## Work queue

- `todo/index.md` — features not yet implemented, in priority order; one card per file in `todo/`.
- `done/` — cards moved from `todo/` once implemented.

## Reference data

- `../data/PO_Parametri_Mercato_Libero_E_20261014.csv` — parameter CSV snapshot used by the `etl-*` commands.
