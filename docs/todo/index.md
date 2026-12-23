# Todo

Features not yet implemented, highest priority first. One card per markdown file
in this folder; each file appears exactly once. Move the card to `docs/done/`
when implemented (`docs/AGENTS.md`).

1. [etl-timer](etl-timer.md) — daily host systemd timer for the ETL and Datasette restart.
2. [parametri-download](parametri-download.md) — automatic download of the parameters CSV (Q1).
3. [backup-restore](backup-restore.md) — backup, restore, rollback and clean-machine restore test.
4. [operations-runbook](operations-runbook.md) — idempotent host bootstrap, monitoring criteria, release management.
5. [licence-terms](licence-terms.md) — verify licence and terms of use before offering the service to third parties.
6. [refactor-mcp](refactor-mcp.md) — split the concerns in `offerte/mcp.py`.
7. [refactor-etl-cli](refactor-etl-cli.md) — split parsing, dispatch and printing in `etl/__main__.py`.
8. [refactor-etl-esegui](refactor-etl-esegui.md) — extract validation and swap helpers from `etl/esegui.py`.
9. [trim-docstrings](trim-docstrings.md) — remove docstrings/comments that duplicate docs.
10. [parametri-metadati](parametri-metadati.md) — parameter metadata table (unit, customer category, BTA) (Q3).
11. [calc-stima-energia](calc-stima-energia.md) — energy-supply cost estimate with `Decimal` and `non_calcolabili`.
12. [calc-costo-totale](calc-costo-totale.md) — total cost with regulated components (Q9).
13. [mcp-confronta-offerte](mcp-confronta-offerte.md) — `confronta_offerte` ranking tool.
14. [mcp-dettaglio-offerta](mcp-dettaglio-offerta.md) — `dettaglio_offerta` tool.
15. [mcp-pun](mcp-pun.md) — `pun` tool for the monthly series.
16. [mcp-decodifica](mcp-decodifica.md) — `decodifica` tool.
17. [mcp-stato-dati](mcp-stato-dati.md) — `stato_dati` tool.
18. [cli-debug](cli-debug.md) — optional local debug CLI (never an agent interface).
