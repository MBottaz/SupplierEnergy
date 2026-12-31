# Operations: bootstrap, monitoring, releases

Depends on: —
Open questions: —

## What
Idempotent host bootstrap, basic monitoring/observability criteria and a release
management procedure for the production host (TD3).

## Done when
- Host bootstrap is reproducible/idempotent and documented in `docs/architecture/deployment.md`.
- Monitoring criteria (what is checked: readiness, DB freshness, ETL outcome,
  disk) and the release procedure (build, deploy, verify, rollback) are written
  in `docs/architecture/deployment.md`.
- `just check` passes; no code change outside `deploy/` unless needed.
