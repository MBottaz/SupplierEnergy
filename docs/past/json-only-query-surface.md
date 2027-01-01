# Keep query surface JSON-only and data-only

Done: 2027-01-01 (commit e5632e9)
Outcome: JSON is the only advertised machine format; Datasette returns row
objects without response metadata, CSV links are removed, and clean URLs and
pagination headers remain intact.

Depends on: —
Open questions: —

## What
Commit to JSON as the single advertised machine format and keep the existing
clean, short URLs (`/offerteEE`, `/offerteEE/offerte/offerte_attive`,
`/offerteEE/offerte/stato.json`). Stop advertising or promoting CSV alongside
JSON in user-facing text and links (`deploy/caddy/index.html`,
`deploy/caddy/guide.md`, `deploy/datasette/metadata.yaml`), and ensure query
outputs contain data only (no embedded instructions or frontmatter; calculation
instructions belong only in `/guide.md`). Keep `allow_csv_stream off` in
`deploy/datasette/serve.py`.

## Done when
- No user-facing page, metadata description or agent guide promotes CSV links
  or examples alongside JSON.
- JSON responses from `/offerteEE/offerte/offerte_attive.json` and
  `/offerteEE/offerte/stato.json` contain data fields only, with no embedded
  instructions or frontmatter.
- Clean URLs (`/offerteEE`, table URL, `stato.json`) remain unchanged.
- `docs/architecture/web.md` and `tests/test_compose.py` match the JSON-only
  surface; `just check` passes.
