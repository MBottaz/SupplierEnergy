# Parameter metadata table

Depends on: —
Open questions: —

## What
A dedicated metadata table compiled from the official parameter documentation:
unit of measure, customer category and BTA mapping for the `parametro` names.
The units are not in the CSV and are not inferred from names.

Sources and facts: `docs/open_questions.md`, verified facts (calculation rules,
appendix). BTA bands by committed power in kW: 1 ≤ 1.5, 2 1.5–3, 3 3–6, 4 6–10,
5 10–16.5, 6 > 16.5; the printed boundaries overlap, so the table must state the
lower bound strictly.

## Done when
- Every name has unit, category and, for `_b1`…`_b6`, the BTA band; unknown
  names degrade gracefully (no swap block, no guessed unit).
- The metadata load does not break the parameters load; tests and `just check`
  pass; `docs/architecture/database.md` updated.
