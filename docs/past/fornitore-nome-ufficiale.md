# Official VAT-to-supplier-name mapping

Done: 2026-12-31 (commit db6591b)
Outcome: `etl/fornitori.py` downloads and parses the ARERA Anagrafica
Operatori export and loads `fornitore`; `offerte_attive.nome_fornitore` uses
a LEFT JOIN with NULL fallback while preserving `piva` and `url_sito`; Q2 is
resolved in `docs/open_questions.md`.

Depends on: offerte-decision-table
Open questions: Q2

## What
Populate an optional `fornitore` lookup (or `nome_fornitore` column in
`offerte_attive`) mapping seller VAT numbers (`piva`) to human-readable supplier
names from a verified official source (candidates in `docs/open_questions.md`
Q2: ARERA Anagrafica Operatori or MASE EVE list). Never guess names or derive
them from `url_sito`.

## Done when
- `Q2` is resolved in `docs/open_questions.md` with the official source URL,
  update cadence, and policy for mergers/unmatched VAT numbers.
- ETL joins the official mapping cleanly without failing on unknown `piva`
  (falls back to `NULL` with `piva` and `url_sito` preserved).
- Tests, `docs/architecture/database.md` and `just check` pass.
