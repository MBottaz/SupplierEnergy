# Documentation

The current state of the project: what exists, as implemented. Future work is a
card in `todo/`, completed work is in `past/`; the workflow is in `../AGENTS.md`.
Each concept is described in exactly one file — read only what your task needs.

## Start here

| You need | File |
|---|---|
| What the system is, component map, public access, security checklist | `architecture/index.md` |
| SQLite tables, columns, code values, `extra_json`, join recipes | `architecture/database.md` |
| Data sources, parser, normalization, parameters, ETL run | `architecture/etl.md` |
| The agent interface and the `cerca_offerte` contract | `architecture/mcp.md` |
| The human surface: homepage and `/offerteEE` (Datasette) | `architecture/web.md` |
| Configuration, Docker image, Compose, systemd timer, runbook | `architecture/deployment.md` |
| Aggregate facts about the real XML (generated snapshot) | `reference/xml-validation-2026-10-14.md` |
| Unresolved codes, formulas, terms of use (`Q…`), accepted debt (`TD…`) | `open_questions.md` |
| What to do next, highest priority first | `todo/index.md` |
| What has been done (archived cards) | `past/` |

Reference data: `../data/PO_Parametri_Mercato_Libero_E_20261014.csv` is the
parameter CSV snapshot used by the `etl-*` commands.
