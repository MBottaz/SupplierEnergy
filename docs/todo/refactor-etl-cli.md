# Split `etl/__main__.py`

Depends on: —
Open questions: —

## What
Separate argument parsing, command dispatch (`locale`/`scarica`/`pun`) and JSON
result printing (TD4). No behaviour change.

## Done when
- The three concerns are separate functions/modules; CLI stdout JSON and exit
  codes are unchanged.
- CLI tests and `just check` pass.
