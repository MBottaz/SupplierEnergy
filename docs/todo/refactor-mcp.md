# Split `offerte/mcp.py`

Depends on: —
Open questions: —

## What
Separate the concerns already in one file: tool schema (`Filtri`/description),
server factory, host validation, CLI parsing/`main` (TD4). No behaviour change.

## Done when
- The concerns live in separate functions/modules with the same public names and
  the `python -m offerte.mcp` entry point unchanged (Dockerfile, Compose, tests).
- MCP tests and `just check` pass unchanged.
