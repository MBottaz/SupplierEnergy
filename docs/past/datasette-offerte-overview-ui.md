# Style Offerte Overview in Italian with AND filters and horizontal scroll

Done: 2027-01-01 (commit b7c8562)
Outcome: minimal Italian Offerte Overview template, AND filter bar, horizontal
scroll and Caddy redirect to `/offerteEE/offerte/offerte_attive`; `just check`
passes.

Depends on: offerte-attive-column-order, json-only-query-surface, datasette-offerte-plugin
Open questions: —

## What
Keep Datasette as the only query surface and add minimal overrides under
`deploy/datasette/templates/` (`--template-dir`) and `deploy/datasette/static/`
(`--static`) wired in `deploy/datasette/serve.py` — no full template fork and
no custom viewer. Keep all visible text on Offerte Overview (and shared chrome
reached from it) strictly in Italian, hiding CSV/download/SQL/facet clutter and
preserving Datasette's default 50-row manual pagination in Italian. On
`offerte_attive`:
- Show a short Italian intro with the source, the dynamic snapshot sentence
  from `stato` (via the plugin's `extra_template_vars`), and plain-language
  limits (seller texts unverified, regulated charges excluded, discounts not
  subtracted).
- Provide a simplified AND filter bar: fixed dropdowns for `tipo_cliente` and
  `tipo_offerta` with exact decoded values, and a free-text input for
  `ambito_geografico` (`__contains` matching region or province name, never a
  dropdown).
- Make the layout responsive with horizontal scrolling on the wide table for
  narrow screens. Evaluate all seven price columns together against table
  width: show the full set when readable with horizontal scrolling, or drop all
  seven from the HTML table if not (never a subset, and never removed from DB
  or JSON). Keep `data_fine` exactly as stored in ISO format.
Update the Caddy `/offerteEE` redirect in `deploy/caddy/Caddyfile` so it lands
on `/offerteEE/offerte/offerte_attive` without forcing the old four facets.

## Done when
- `deploy/datasette/serve.py` wires `--template-dir` and `--static`; no custom
  viewer or extra dependencies are introduced.
- The Offerte Overview template renders the Italian intro, dynamic `stato`
  sentence, AND filter form (`tipo_cliente__exact` select,
  `tipo_offerta__exact` select, `ambito_geografico__contains` text input),
  50-row manual pagination, and zero CSV links or English chrome.
- Table scrolling works horizontally on narrow screens, `data_fine` renders raw
  ISO values, and the HTML view shows either all seven price columns or none.
- `deploy/caddy/Caddyfile` redirects `/offerteEE` to
  `/offerteEE/offerte/offerte_attive`.
- `tests/test_compose.py`, `docs/architecture/web.md`, `README.md` and
  `just check` pass.
