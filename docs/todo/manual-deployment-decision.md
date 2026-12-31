# Reclassify manual deployments as a deliberate decision

Depends on: —
Open questions: TD3

## What
TD3 lists manual deployments (`git pull`, build, `up -d`) as technical debt and
points to a non-existent `todo/operations-runbook.md`, while the deployment
architecture already documents the deploy/update runbook and says auto-deploy
polling is deliberately absent. Remove the false debt entry and keep the choice
explicit in the deployment document.

## Done when
- `docs/open_questions.md` contains no technical-debt entry (no `TD…` items)
  and no dangling reference to `todo/operations-runbook.md`.
- `docs/architecture/deployment.md` states manual deployments/no auto-deploy
  polling as a deliberate choice and has no `(TD3)` reference.
- `just check` passes.
