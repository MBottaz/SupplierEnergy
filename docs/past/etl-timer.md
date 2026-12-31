# Daily ETL timer on the host

Done: 2026-12-30 (commit 1f94273)
Units `deploy/systemd/offerte-etl.{service,timer}`: 05:00 Europe/Rome,
`Persistent=true`, `ExecStartPost` restarts `offerte-datasette` only on success
(verified on a user unit: no `ExecStartPost` when `ExecStart` exits non-zero;
`docker compose run` propagates the exit 3 of the lock). `systemd-analyze verify`
clean, exposure 5.7 MEDIUM, installation documented in `docs/architecture/deployment.md`.
Installing and firing the units on the production host is the operator's step.

Depends on: —
Open questions: —

## What
A host systemd timer runs the `offerte-etl` Compose profile once a day
(Europe/Rome) and then restarts `offerte-datasette` (TD2). Units use the
hardening already described in `docs/architecture/deployment.md`.

## Done when
- Timer and service units are in the repository and installed on the host.
- Overlapping runs are refused by the existing lock (exit 3), the swap is
  atomic, and Datasette serves the new snapshot after the run.
- Procedure and unit files documented in `docs/architecture/deployment.md`; `just check` passes.
