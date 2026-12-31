# Monthly PUN from the ARERA PLACET workbook

Done: 2026-12-31 (commit 413ed0a)
Outcome: `python -m etl pun` reads the current ARERA PLACET workbook link, parses
both xlsx sheets with the standard library (`zip` + XML) and loads `PUN_MENSILE`
through the latest published month (2026-11 checked); the legacy "Prezzi storici"
CSV remains accepted via `--file`/`--url`; Q1 is removed from
`docs/open_questions.md` and attribution updated to ARERA (PLACET), CC BY-SA 4.0.

Depends on: —
Open questions: Q1

## What
The Portale Offerte "Prezzi storici" CSV is a stale CMS document: its URL is
opaque and its last value stops at 2026-09 while the ARERA PLACET workbook
already publishes 2026-10 and 2026-11. Read the monthly PUN from the workbook
linked by the ARERA PLACET page, which is updated monthly and exposes the
current link in its HTML, while keeping CSV files accepted via `--file`/`--url`.
Parse xlsx with the standard library (`zip` + XML).

## Done when
- `python -m etl pun` extracts the current `.xlsx` link from the ARERA PLACET
  page, downloads it, and loads the monthly monorario PUN values as `PUN_MENSILE`
  in €/MWh (latest published month included).
- A local or overridden CSV in the Prezzi storici format is still accepted;
  duplicate or malformed periods and invalid files fail without touching the DB.
- Tests cover the xlsx parser, link extraction, the default CLI download and the
  existing CSV path; `just check` passes.
- Q1 is resolved in `docs/open_questions.md`, source and attribution are updated
  in the docs and public surface (ARERA, CC BY-SA 4.0), and `README.md` matches.
