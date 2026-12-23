# Daily ETL timer on the host

Depends on: —
Open questions: —

## What
A host systemd timer runs the `offerte-etl` Compose profile once a day
(Europe/Rome) and then restarts `offerte-datasette` (TD2). Units use the
hardening already described in `docs/deployment.md`.

## Done when
- Timer and service units are in the repository and installed on the host.
- Overlapping runs are refused by the existing lock (exit 3), the swap is
  atomic, and Datasette serves the new snapshot after the run.
- Procedure and unit files documented in `docs/deployment.md`; `just check` passes.
