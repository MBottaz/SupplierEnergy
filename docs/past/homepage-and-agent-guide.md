# Minimal homepage and public Markdown agent guide

Done: 2026-12-31 (commit fc1ba7e)
Outcome: `GET /` is the minimal Italian homepage linking `/offerteEE` and
`/guide.md`; Caddy serves `/guide.md` as `text/markdown; charset=utf-8` from the
image; the guide documents the schema, formula, URL examples, attribution and
caveats; `just check` passes.

Depends on: datasette-minimal-surface
Open questions: —

## What
Redesign `deploy/caddy/index.html` (Italian, user-facing) to be clean,
minimal, high-information-density and pleasant for humans, removing all `/mcp`
references. Publish a concise, publicly accessible Markdown guide at `/guide.md`
(`deploy/caddy/guide.md`, copied in `deploy/caddy/Dockerfile` and routed by
`deploy/caddy/Caddyfile`) and link it prominently from the homepage.

The guide gives AI agents everything needed in one fetch:
- Datasette base URL, `.json` / `.csv` format, and `/offerteEE/offerte/stato.json`
  (freshness, latest monthly PUN, `lambda`).
- Table columns, units, decoded filter values, untrusted seller-text notice, and
  how to compare variable vs fixed offers using
  `PUN × (1 + lambda) × coeff_indice + spread`.
- Ready-to-use URL filter examples (domestic fixed monorario, domestic variable
  triorario, non-domestic, national-only, sorted JSON, pagination).
- Mandatory attribution (*Portale Offerte (Acquirente Unico), sezione Open
  data*) and clear caveats (regulated charges excluded because identical across
  suppliers; discounts flagged by `sconto_presente` are not subtracted).

## Done when
- `GET /` serves the minimal homepage with direct links to `/offerteEE` and
  `/guide.md`, and zero references to `/mcp`.
- `GET /guide.md` returns `text/markdown` (or `text/plain`) with accurate
  column names, filter examples verified against the live Datasette schema, and
  source attribution.
- `tests/test_compose.py` verifies the `/guide.md` route and `Dockerfile` copy;
  `just check` passes.
