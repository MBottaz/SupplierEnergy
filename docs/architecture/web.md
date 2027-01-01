# Web surface: homepage and `/offerteEE`

The public side of the service: an instruction homepage at `/` and the
electricity offers table at **`/offerteEE`**, served by Datasette. Datasette is
the single read-only query surface over the SQLite file for both people and AI
agents, contained by configuration (`index.md` §5).

Related: `index.md` §4 public access, `deployment.md` for the runbook,
`../open_questions.md`.

## 1. URL layout

The homepage is the index; `/offerteEE` is the table to query.

| URL | What it is |
|---|---|
| `https://energia.firewrks.net/` | Minimal Italian homepage served by Caddy from `deploy/caddy/index.html`: what the service is, the live `stato` snapshot sentence, direct links to `/offerteEE` and `/guide.md`, the sources and the `firewrks.net` project link; two colours, two body links, no contact email. |
| `https://energia.firewrks.net/guide.md` | Public Italian Markdown guide for AI agents served by Caddy from `deploy/caddy/guide.md` (`text/markdown; charset=utf-8`): URL-parameter-only query surface, every `offerte_attive`/`stato` column in order with decoded values, units and `null` meaning, decoded filter values, variable-vs-fixed comparison formula, ready JSON-only URL examples, attribution and caveats; no technical limits. |
| `https://energia.firewrks.net/offerteEE` | Caddy `302` to `/offerteEE/offerte/offerte_attive`. This is the clean URL to share: the Italian Offerte Overview with the simple AND filter bar. |
| `https://energia.firewrks.net/offerteEE/offerte/offerte_attive?...` | The table itself, queryable via URL: `?tipo_cliente__exact=Domestico&tipo_offerta__exact=Fisso&ambito_geografico__contains=Lombardia` column filters, sorting, manual 50-row pagination and `.../offerte_attive.json`. JSON responses are lists of row objects containing only decision fields. |
| `https://energia.firewrks.net/offerteEE/offerte/stato.json` | One-row JSON list with freshness and reference fields: snapshot date, active-offer count, latest monthly PUN and `lambda_perdite`. |
| `https://energia.firewrks.net/offerteEE/offerte/<raw-table>` | The raw tables (`offerta`, `componente`, `condizione`, `sconto`, `sconto_prezzo`, `codifica`, `fornitore`, `pun`, `parametro`): hidden from the index and metadata listings, reachable at their direct URL. |

The redirect lives in Caddy, so no Datasette template override is needed for
it. Datasette's own links stay under `/offerteEE` through the `base_url` setting. The database slug in the URL comes from the file name, so the ETL file
must stay `offerte.db` (→ slug `offerte`).

The homepage snapshot sentence is server-rendered: the ETL writes the non-DB
`stato.txt` snippet atomically after each successful swap and Caddy templates
include it through the internal `/_stato` route (fixed rewrite to `/stato.txt`
in the `offerte-stato` volume, never `offerte.db` under the web root). The
replaceable fields are `n_offerte_attive` and the ISO date-only `snapshot_date`
from `stato`; Caddy returns an Italian 404 for unknown paths.

## 2. Free SQL: the explicit decision

Datasette is the only query interface and accepts no free SQL: URL parameters
cover table browsing, filters, facets, sorting, pagination and JSON export,
contained by configuration (`deploy/datasette/serve.sh`, pinned image):

| Capability | Setting | Value |
|---|---|---|
| Arbitrary SQL / SQL editor / `?_where=` | `default_allow_sql` | `off` → `403` |
| Download the `.db` file | `allow_download` | `off` → `403` |
| Unbounded CSV streaming | `allow_csv_stream` | `off` → `400` |
| Rows per page / per query | `default_page_size`, `max_returned_rows` | 50 / 200 (a larger `_size` is rejected with `400`) |
| Query time budget | `sql_time_limit_ms` | 2000 |
| CSV export size | `max_csv_mb` | 20 |
| URL prefix | `base_url` | `/offerteEE/` |

With `default_allow_sql=off`, table browsing, facets, column filters, sorting,
pagination and JSON export still work — the "queryable via URL" behaviour —
without anonymous free SQL.

JSON is the only advertised machine format. The renderer in
`deploy/datasette/plugins/json_only.py` returns row objects without Datasette's
query metadata or human descriptions; pagination remains available through the
HTTP `Link` header.

The HTML table plugin `deploy/datasette/plugins/offerte_attive.py` adds two
hooks for `offerte_attive`: `render_cell` on `nome` renders a safe link
(display fallback `nome` → `nome_fornitore` → `cod_offerta`, target fallback
`url_offerta` → `url_sito`, only `http`/`https` schemes, seller text escaped)
without affecting JSON; `extra_template_vars` exposes the live `snapshot_date`
(date only) and `n_offerte_attive` from `stato` to the table template.

Minimal template and static overrides live in `deploy/datasette/templates/`
(`table.html`, `_footer.html`) and `deploy/datasette/static/` (`offerte.css`),
wired in `serve.py` with `--template-dir` and `--static offerte-static:...`
(no fork of Datasette, no custom viewer). The Offerte Overview is in Italian:
intro with source, the same live `stato` snapshot sentence as the homepage and
plain-language limits (seller texts unverified, regulated charges excluded,
discounts not subtracted); an AND filter bar with fixed `tipo_cliente__exact`
and `tipo_offerta__exact` dropdowns and a free-text
`ambito_geografico__contains` input; manual 50-row pagination in Italian; no
Datasette navigation crumbs or primary-key `Link` column; and no
CSV/download/SQL/facet links. The wide table scrolls horizontally on narrow
screens, `data_fine` renders the stored ISO value, and all seven price columns
are shown together whenever the table is rendered.

Other posture: DB mounted read-only, no authentication, per-IP rate limiting at
Caddy on `/offerteEE/*`, seller text stays HTML-escaped by default (no raw-HTML
plugins), no consumption data in logs. The container runs as UID `1002` and GID
`1000` (the shared `offerte-db` group) of the database volume, with a read-only
root filesystem, all capabilities dropped and no `new privileges`.

## 3. What is published

The same `offerte.db` built by the ETL; restrictions live in
`deploy/datasette/metadata.yaml` and in the settings only — no schema change.

- **Advertised:** `offerte_attive` — the flat decision table behind
  `/offerteEE`, sorted by `nome_fornitore`, with decoded prices, fixed
  charge, band structure, geographic scope and the official ARERA seller name
  (`nome_fornitore`, null when the VAT number is not in the export); and
  `stato` — the one-row freshness/PUN/lambda reference table. `offerte_attive`
  uses the Italian Offerte Overview template with the AND filter bar
  (`tipo_cliente__exact`, `tipo_offerta__exact`,
  `ambito_geografico__contains`); no facets are enabled.
- **Hidden from the index:** the raw tables `offerta`, `componente`,
  `condizione`, `sconto`, `sconto_prezzo`, `codifica`, `fornitore`,
  `parametro`, `pun` (`hidden: true`). They remain reachable at their direct
  URL, and `parametro` carries a short description noting that values are
  published as-is because the parameters file carries no units.
- **Denied:** `etl_run` (operational internals) via `allow: false` in the
  metadata → `403` on the direct URL.
- **No `extra_json` clutter:** `offerte_attive` is a flat table with one column
  per decision field, so JSON responses carry no raw `extra_json`
  column; raw XML paths stay in the hidden `offerta`/`componente` tables.
- Source cited in the metadata, on the homepage, in `/guide.md` and in
  `stato.fonte`: *Portale Offerte (Acquirente Unico), sezione Open data*, with
  the monthly PUN attributed to ARERA PLACET under CC BY-SA 4.0.

Canned queries and FTS text search are deliberately out: table filters cover the
need.

## 4. Deployment

Service `offerte-datasette` in `compose.yml`, from the third-party image pinned
by version and digest (never `latest`), kept out of the `offerte:local` image:

```yaml
offerte-datasette:
  image: datasetteproject/datasette:0.65.7@sha256:6df4504c1fc76f8439a2deb906f2587c3290b6881bef4a8870b79afd2bf50709
  user: "1002:1000"
  entrypoint: ["/config/serve.sh"]
  ports: ["127.0.0.1:8001:8001"]        # loopback only
  volumes:
    - offerte-db:/var/lib/offerte/db:ro # same volume as the ETL, read-only
    - ./deploy/datasette:/config:ro
```

`deploy/compose.local.yml` only replaces the database volume with the `build/`
bind mount (and runs as the host UID/GID), so local runs use the same image,
entrypoint, settings and metadata as production.

`deploy/datasette/serve.sh` is the container entrypoint; it delegates to
`serve.py`, the single place holding the Datasette settings and the database
supervisor. Datasette 0.65 has **no configuration file**: its `--config` option
is the deprecated `name:value` setting form, so all settings are `--setting`
flags in `serve.py`. The same entrypoint loads `deploy/datasette/plugins/` with
`--plugins-dir` and the minimal template/static overrides with `--template-dir`
and `--static`; the JSON renderer delegates to Datasette with its data-only
row-object shape.

Caddy route order in `deploy/caddy/Caddyfile`:

```caddyfile
redir /offerteEE /offerteEE/offerte/offerte_attive 302

handle_path /offerteEE/* {
	rate_limit { zone datasette_per_ip { key {remote_host} events 60 window 1m } }
	reverse_proxy 127.0.0.1:8001
}

handle /_stato {
	root * /var/lib/offerte/stato
	rewrite * /stato.txt
	file_server
}

handle /guide.md {
	header Content-Type "text/markdown; charset=utf-8"
	file_server
}

handle / {
	templates
	file_server
}
```

Two details that matter:

- **`handle_path`, not `handle`**: Datasette receives the path without the
  `/offerteEE` prefix and adds it back to every generated link through
  `base_url`. Proxying the prefixed path instead makes Datasette emit doubled
  links (`/offerteEE/offerteEE/offerte/offerte_attive.json`).
- **`redir` at site-block level**: inside a `handle` block Caddy reads the first
  argument as a path matcher (`redir "/x" 302` becomes matcher `/x`, target
  `302`).

**ETL swap:** the ETL atomically replaces `offerte.db`; Datasette would keep
the old inode open, so `serve.py` watches the file identity (device and inode)
and restarts its Datasette child when it changes. Manual and scheduled ETL runs
both become visible within the poll interval (`OFFERTE_DATASETTE_POLL`, default
2 s), without an operator restart. `--immutable` is not used.

**Local run (local Compose override):**

```bash
just datasette-locale          # wraps `docker compose -f compose.yml -f deploy/compose.local.yml up -d offerte-datasette`
curl -i http://127.0.0.1:8001/offerte/offerte_attive.json?_size=1
```

Without the Caddy prefix, the redirect is not exercised: request the table
directly (`/offerte/offerte_attive`, not `/offerteEE/offerte/offerte_attive`), because
Datasette rewrites prefixed paths as if the proxy had stripped them.
