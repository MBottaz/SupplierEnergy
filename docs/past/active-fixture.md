# Keep the fixture offer active

Done: 2026-12-31 (commit 4269bfb)
Outcome: fixture ends on `2099-12-31T23:59:59+01:00`, loads one active offer
into `offerte_attive`, and TD5 is removed from `docs/open_questions.md`.

Depends on: —
Open questions: TD5

## What
`tests/fixtures/offerta_estratto.xml` expires on 2026-10-10, so the fixture
database has an empty `offerte_attive` table and the local surface shows no
active offers. Give the fixture a far-future validity end so it stays usable as
a smoke fixture and for local browsing.

## Done when
- The fixture offer has a no-expiry sentinel (`2099-12-31`), parses to that ISO
  date, and appears in `offerte_attive` after `just etl-fixture`.
- Parser/loader tests assert the new date; docs and README no longer describe
  the fixture as expired; TD5 is removed from `docs/open_questions.md`.
- `just check` passes.
