# Replace landing page with two-colour, two-link Italian page

Done: 2027-01-01 (commit a127c86)
Outcome: `deploy/caddy/index.html` is a plain Italian two-colour, two-link
page whose snapshot sentence is server-rendered by Caddy from the ETL-written
`stato.txt` snippet; the 404 is in Italian and the DB is never under the web root.

Depends on: json-only-query-surface
Open questions: —

## What
Rewrite `deploy/caddy/index.html` as an extremely simple, responsive,
Italian-only plain-text page (minimal CSS, no tables, no cards; lists allowed).
Use strictly two colours (text and background only); links are distinguished by
underline only, never colour, and divider lines may use the text colour. Put
exactly two links in the body: Offerte Overview (`/offerteEE`) and Guide for AI
agents (`/guide.md`) — no rapid access, no JSON/CSV links, no extra
navigation. Introduce the service in a few sentences and include the dynamic
sentence generated from `stato` (`n_offerte_attive`, `snapshot_date`, date only,
never hard-coded): `Questo sito include le {n_offerte_attive} offerte attive
pubblicate da ARERA sul Portale Offerte, con snapshot al {snapshot_date}.`
Render it server-side (for example via Caddy `templates` reading
`/offerteEE/offerte/stato.json`, or a tiny non-DB snapshot snippet written
atomically on each ETL run) without exposing `offerte.db` under Caddy's web
root. The footer (exempt from the two-link rule) carries sources (*Portale
Offerte (Acquirente Unico), sezione Open data*; PUN: *ARERA (PLACET)*,
*CC BY-SA 4.0*), no email address anywhere, and a link to
`https://firewrks.net` presented in Italian as a project from `firewrks.net`.
Also translate Caddy's 404 response in `deploy/caddy/Caddyfile` to Italian.

## Done when
- `deploy/caddy/index.html` contains Italian text only, uses strictly two
  colours (text and background), underlines links without colouring them, and
  has no tables, cards, email addresses or rapid-access links.
- The body contains exactly two links (`/offerteEE` and `/guide.md`); the
  footer cites both sources with CC BY-SA 4.0 and links to
  `https://firewrks.net`.
- The dynamic snapshot sentence is never hard-coded and renders the live
  `n_offerte_attive` and ISO date-only `snapshot_date` from `stato` in the HTML
  response.
- `deploy/caddy/Caddyfile` returns an Italian 404 message;
  `tests/test_compose.py`, `docs/architecture/web.md` and `just check` pass.
