# Todo

Features not yet implemented, highest priority first. One card per markdown file
in this folder; each file appears exactly once. Move the card to `docs/done/`
when implemented (`docs/AGENTS.md`).

1. [parametri-download](parametri-download.md) — automatic download of the parameters CSV.
2. [backup-restore](backup-restore.md) — backup, restore, rollback and clean-machine restore test.
3. [operations-runbook](operations-runbook.md) — idempotent host bootstrap, monitoring criteria, release management.
4. [licence-terms](licence-terms.md) — verify licence and terms of use before offering the service to third parties.
5. [refactor-mcp](refactor-mcp.md) — split the concerns in `offerte/mcp.py`.
6. [refactor-etl-cli](refactor-etl-cli.md) — split parsing, dispatch and printing in `etl/__main__.py`.
7. [refactor-etl-esegui](refactor-etl-esegui.md) — extract validation and swap helpers from `etl/esegui.py`.
8. [trim-docstrings](trim-docstrings.md) — remove docstrings/comments that duplicate docs.
9. [parametri-metadati](parametri-metadati.md) — parameter metadata table (unit, customer category, BTA).
10. [calc-stima-energia](calc-stima-energia.md) — energy-supply cost estimate with `Decimal` and `non_calcolabili`.
11. [calc-costo-totale](calc-costo-totale.md) — total cost with regulated components.
12. [mcp-confronta-offerte](mcp-confronta-offerte.md) — `confronta_offerte` ranking tool.
13. [mcp-dettaglio-offerta](mcp-dettaglio-offerta.md) — `dettaglio_offerta` tool.
14. [mcp-pun](mcp-pun.md) — `pun` tool for the monthly series (scenario index).
15. [mcp-decodifica](mcp-decodifica.md) — `decodifica` tool.
16. [mcp-stato-dati](mcp-stato-dati.md) — `stato_dati` tool.
17. [cli-debug](cli-debug.md) — optional local debug CLI (never an agent interface).
