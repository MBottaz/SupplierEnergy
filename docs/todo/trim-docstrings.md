# Trim duplicated docstrings and comments

Depends on: —
Open questions: —

## What
Remove docstrings and comments in `etl/` and `offerte/` that duplicate
`README.md`/`docs/` verbatim; keep only non-obvious intent. No behaviour change.

## Done when
- No docstring repeats rules or tables already documented in `docs/`.
- Tests and `just check` pass.
