# Remove the MCP server

Done: 2026-12-31

Depends on: —
Open questions: —

## What
Remove the MCP server so Datasette is the single query interface for both humans
and AI agents. Delete `offerte/mcp.py`, `tests/test_mcp_*.py`, the `offerte-mcp`
service in `compose.yml` / `deploy/compose.local.yml` / `deploy/compose.prod.yml`,
the `/mcp*` route in `deploy/caddy/Caddyfile`, and the `mcp`, `pydantic` and
`starlette` dependencies from `pyproject.toml` / `uv.lock` (leaving only
`defusedxml`).

## Done when
- No `offerte/mcp.py`, MCP tests, `/mcp` route or `OFFERTE_MCP_*` variables
  remain in code or Compose files.
- `pyproject.toml` runtime dependencies contain only `defusedxml`; `uv sync`
  and `just check` pass.
- `docs/architecture/mcp.md` is removed and `docs/index.md`, `docs/architecture/`,
  and `README.md` reflect a Datasette-only service.
