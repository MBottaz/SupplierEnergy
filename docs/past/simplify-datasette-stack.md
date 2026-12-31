# Simplify the Docker and Datasette stack

Done: 2026-12-31
Outcome: `offerte-datasette` lives in `compose.yml` with the local bind-mount
override; `Dockerfile` is ETL-only without the MCP user; Compose/env/docs/tests
are aligned.

Depends on: remove-mcp-server, remove-offerte-package
Open questions: —

## What
Make the repository a single minimal stack for local and production: move
`offerte-datasette` into `compose.yml`, keep `deploy/compose.local.yml` as a
thin bind-mount override over the same services, slim `Dockerfile` down to the
one-shot `offerte-etl` batch image (no `offerte-mcp` user or default server
CMD), and drop unused MCP settings from `.env.example` and
`deploy/compose.prod.yml`.

## Done when
- `docker compose -f compose.yml -f deploy/compose.local.yml up -d offerte-datasette`
  serves `build/offerte.db` on `127.0.0.1:8001` using the same config as prod.
- `Dockerfile` copies only `etl/` and has no `offerte-mcp` user.
- `tests/test_compose.py`, `tests/test_docker_image.py`, `docs/architecture/deployment.md`,
  `README.md` and `just check` pass.
