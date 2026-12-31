# Official VAT-to-supplier-name mapping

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
