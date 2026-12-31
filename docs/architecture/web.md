# Web surface: homepage and `/offerteEE`

The human-facing side of the service on the public domain: an instruction
homepage at `/` and the electricity offers table at **`/offerteEE`**, served by
Datasette. The MCP server (`/mcp`, `mcp.md`) is unchanged: Datasette is an
additional read-only surface over the same SQLite file, and it is the one
contained exception to "no free SQL" (`index.md` §5).

Related: `index.md` §4 public access, `deployment.md` for the runbook,
`mcp.md`, `../open_questions.md`.

## 1. URL layout

The homepage is the index; `/offerteEE` is the table to query.

| URL | What it is |
|---|---|
| `https://energia.firewrks.net/` | Instruction index, served by Caddy from `deploy/caddy/index.html`: what the service is, how to query the offers (link to `/offerteEE`), the MCP endpoint for agents (`/mcp`), the Portale Offerte source citation and the contact. |
| `https://energia.firewrks.net/offerteEE` | Caddy `302` to `/offerteEE/offerte/offerta?_facet=tipo_offerta&_facet=tipo_cliente&_facet=idx_prezzo_energia&_nocol=extra_json`. This is the clean URL to share: the offers table with the useful facets already on and the raw `extra_json` column hidden. |
| `https://energia.firewrks.net/offerteEE/offerte/offerta?...` | The table itself, queryable via URL: `?_facet=tipo_offerta`, `?tipo_offerta__exact=02` column filters, sorting, pagination, `.../offerta.json`, `.../offerta.csv`. |
| `https://energia.firewrks.net/offerteEE/offerte/<other-table>` | The remaining tables (`componente`, `condizione`, `codifica`, `pun`, `parametro`), reachable but not advertised from the homepage. |

The redirect lives in Caddy, so no Datasette template or plugin override is
needed, and Datasette's own links stay under `/offerteEE` through the `base_url`
setting. The database slug in the URL comes from the file name, so the ETL file
must stay `offerte.db` (→ slug `offerte`).

## 2. Free SQL: the explicit decision

MCP is the only agent interface and no tool accepts free SQL. Datasette is an
**exception for read-only table browsing only**, contained by configuration (`deploy/datasette/serve.sh`, pinned image):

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
pagination and JSON/CSV export still work — the "queryable via URL" behaviour —
without anonymous free SQL.

Other posture: DB mounted read-only, no authentication (as with MCP), per-IP
rate limiting at Caddy on `/offerteEE/*`, seller text stays HTML-escaped by
default (no raw-HTML plugins), no consumption data in logs. The container runs
as UID `1002` and GID `1000` (the shared `offerte-db` group) of the database
volume, with a read-only root filesystem, all capabilities dropped and no
`new privileges`.

## 3. What is published

Same `offerte.db` the MCP server reads; restrictions live in
`deploy/datasette/metadata.yaml` and in the settings only — no schema change.

- **Advertised:** `offerta` — the table behind `/offerteEE`, sorted by `nome`.
  The facets on `tipo_offerta`, `tipo_cliente`, `idx_prezzo_energia` are set in
  the Caddy redirect, because Datasette 0.65 has no per-table facet
  configuration.
- **Reachable, not advertised:** `componente`, `condizione`, `codifica`, `pun`,
  `parametro`; the metadata carries a short description, including the note that
  parameter values are published as-is because the CSV carries no units.
- **Denied:** `etl_run` (operational internals) via `allow: false` in the
  metadata → `403` on the direct URL.
- **Hidden by default:** `extra_json` (raw unknown XML paths / discount
  fragments) through `_nocol=extra_json` in the landing redirect. Datasette
  0.65 has no column configuration, so a hand-written `.../offerta` URL without
  `_nocol` still shows the column.
- Source cited in the metadata and on the homepage: *Portale Offerte (Acquirente
  Unico), sezione Open data*.

Canned queries and FTS text search are deliberately out: table filters cover the
need.

## 4. Deployment

Service `offerte-datasette` in `deploy/compose.prod.yml`, from the third-party
image pinned by version and digest (never `latest`), kept out of the
`offerte:local` image:

```yaml
offerte-datasette:
  image: datasetteproject/datasette:0.65.7@sha256:6df4504c1fc76f8439a2deb906f2587c3290b6881bef4a8870b79afd2bf50709
  user: "65534:65534"
  entrypoint: ["/config/serve.sh"]
  ports: ["127.0.0.1:8001:8001"]        # loopback only, like MCP
  volumes:
    - offerte-db:/var/lib/offerte/db:ro # same volume as MCP, read-only
    - ./deploy/datasette:/config:ro
```

`deploy/datasette/serve.sh` is the single place holding the settings (Compose
and the local run both use it). Datasette 0.65 has **no configuration file**: its
`--config` option is the deprecated `name:value` setting form, so all settings
are `--setting` flags in that script.

Caddy route order in `deploy/caddy/Caddyfile`:

```caddyfile
redir /offerteEE "/offerteEE/offerte/offerta?_facet=...&_nocol=extra_json" 302

handle_path /offerteEE/* {
	rate_limit { zone datasette_per_ip { key {remote_host} events 60 window 1m } }
	reverse_proxy 127.0.0.1:8001
}
```

Two details that matter:

- **`handle_path`, not `handle`**: Datasette receives the path without the
  `/offerteEE` prefix and adds it back to every generated link through
  `base_url`. Proxying the prefixed path instead makes Datasette emit doubled
  links (`/offerteEE/offerteEE/offerte/offerta.json`).
- **`redir` at site-block level**: inside a `handle` block Caddy reads the first
  argument as a path matcher (`redir "/x" 302` becomes matcher `/x`, target
  `302`).

**ETL swap:** the ETL atomically replaces `offerte.db`, but Datasette keeps the
old file open: after a run it keeps serving the previous snapshot (row count
unchanged until restart). Every ETL run must therefore be followed by
`docker compose restart offerte-datasette` (TD2, `deployment.md`).
`--immutable` is not used.

**Local run (no Compose):**

```bash
just datasette-locale          # serve build/offerte.db on 127.0.0.1:8001
curl -i http://127.0.0.1:8001/offerte/offerta.json?_size=1
```

Without the Caddy prefix, the redirect is not exercised: request the table
directly (`/offerte/offerta`, not `/offerteEE/offerte/offerta`), because
Datasette rewrites prefixed paths as if the proxy had stripped them.
