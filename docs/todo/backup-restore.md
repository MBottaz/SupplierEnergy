# Backup, restore, rollback

Depends on: —
Open questions: —

## What
A documented, tested procedure to back up and restore the active and previous
database plus the host configuration, and to roll back a bad deployment. Raw
downloads are not a functional requirement.

## Done when
- Backup command/script and restore steps are in the repository and
  `docs/architecture/deployment.md`.
- A clean-machine restore test is executed and recorded, producing a readable
  database (`python -m offerte.mcp --verifica` exits 0).
- Rollback of a bad release is documented; `just check` passes.
