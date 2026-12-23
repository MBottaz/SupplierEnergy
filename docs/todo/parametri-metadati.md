# Parameter metadata table

Depends on: —
Open questions: Q3

## What
A dedicated metadata table compiled from the official parameter documentation:
unit of measure, customer category and BTA mapping for the `parametro` names.
The CSV units are not in the file and are not inferred from names.

## Done when
- Official source for units, categories and BTA is found, cited in code, and
  summarised in `docs/open_questions.md`.
- A schema change adds and populates the metadata without breaking the
  parameters load; unknown names degrade gracefully.
- `docs/database.md` updated; tests and `just check` pass.
