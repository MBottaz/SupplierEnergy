# Configure minimal Datasette surface

Done: 2026-12-31 (commit 280af6f)
Outcome: `/offerteEE` redirects to `offerte_attive` with the four default
facets, `stato` is advertised, raw tables are hidden and `etl_run` stays denied.

Depends on: simplify-datasette-stack, offerte-decision-table
Open questions: —

## What
Point `/offerteEE` (Caddy redirect) and `deploy/datasette/metadata.yaml` at
`offerte_attive` as the primary table with default facets (`tipo_cliente`,
`tipo_offerta`, `struttura_fasce`, `ambito_geografico`), default sort on
`quota_fissa_eur_anno` or `prezzo_f1_eur_kwh`, and `stato` visible as the
freshness/reference table. Keep `default_allow_sql off`, `allow_download off`,
`allow_csv_stream off`, row/time limits, `etl_run` denied (`allow: false`), and
source attribution (*Portale Offerte (Acquirente Unico), sezione Open data*)
in metadata. Keep raw tables (`offerta`, `componente`, `condizione`, `codifica`,
`parametro`, `pun`) unadvertised or hidden (`hidden: true`) so agents land
directly on decision-ready data. Add minimal, high-density CSS only if needed
(no fragile template forks).

## Done when
- `GET /offerteEE` redirects to `/offerteEE/offerte/offerte_attive` with facets
  active; `.json` and `.csv` return the flat decision fields with no
  `extra_json` clutter.
- `GET /offerteEE/offerte/stato.json` returns the 1-row freshness/PUN/lambda
  object.
- `etl_run`, arbitrary SQL and database download still return 403.
- `tests/test_compose.py`, `docs/architecture/web.md` and `just check` pass.
