# End-to-end UX verification and docs alignment

Done: 2027-01-01 (commit a4f64d4)
Outcome: verified all four UX surfaces against Datasette 0.65.7 with the
production entrypoint (Docker/Caddy unavailable here; Caddy contracts checked
statically); removed leftover English chrome and aligned the snapshot sentence,
schema counts, table lists and 403 checks in the architecture docs and README.

Depends on: agent-guide-italian-revision, landing-page-minimal, datasette-offerte-overview-ui
Open questions: —

## What
Run a final verification pass across all four components (Landing Page, Offerte
Overview, Guide for AI agents, Query output) against the live Caddy + Datasette
stack (or note clearly if Docker is unavailable in the environment) and align
`docs/architecture/web.md`, `docs/architecture/database.md` and `README.md`
with the final implemented state.

## Done when
- Landing Page (`GET /`): Italian only, strictly two colours, underlined links
  only, exactly two body links, live dynamic snapshot sentence matching
  `stato.json`, footer with sources + CC BY-SA 4.0 + `https://firewrks.net` and
  no email address.
- Guide (`GET /guide.md`): Italian only, JSON only, accurate column docs in
  order, no technical limits, attribution + caveats + untrusted-text warning.
- Offerte Overview (`GET /offerteEE`): Italian only (no leftover English
  chrome), matching dynamic snapshot sentence, default sort `nome_fornitore`,
  linked offer names with safe fallbacks, combined AND filters work
  (`Domestico` + `Fisso` + `Lombardia`), horizontal scroll on narrow viewport,
  all seven price columns or none, 50-row manual pagination.
- Query output: clean short URLs, JSON data only (no instructions or
  frontmatter), and `etl_run`, arbitrary SQL and DB download still return
  `403`.
- `just check` passes with updated architecture docs and `README.md`.
