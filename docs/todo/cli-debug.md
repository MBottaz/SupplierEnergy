# Local debug CLI

Depends on: —
Open questions: —

## What
An optional CLI to call library functions locally for debugging. It is never an
agent interface, is not part of the deployment, and does not need contractual
parity with MCP.

## Done when
- A `python -m offerte ...` debug adapter exists only if useful to developers.
- Documented in `README.md` as local-only; tests and `just check` pass.
