# Extract helpers from `etl/esegui.py`

Depends on: —
Open questions: —

## What
Extract the validation and atomic-swap helpers from `esegui()` (the PUN path
`esegui_pun` is already separate) (TD4). No behaviour change.

## Done when
- Validation and swap are separate helpers with the existing error codes and
  notes unchanged.
- ETL tests and `just check` pass.
