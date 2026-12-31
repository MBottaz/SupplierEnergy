# Todo

Minimal ordered plan to reach a functioning, polished Datasette-only service for
AI agents and humans. Simplifications come first. One card per markdown file in
this folder; each file appears exactly once. Move completed cards to
`docs/past/` (`../AGENTS.md`).

1. [offerte-decision-table](offerte-decision-table.md) — materialize flat, active-only, decoded `offerte_attive` and 1-row `stato` tables at ETL time.
2. [datasette-minimal-surface](datasette-minimal-surface.md) — point `/offerteEE` and Datasette metadata at `offerte_attive`/`stato`, hide internals, keep hardening.
3. [homepage-and-agent-guide](homepage-and-agent-guide.md) — minimal homepage at `/` linking to a public `/guide.md` with Datasette URL query instructions and recipes.
4. [parametri-download](parametri-download.md) — auto-download the parameters CSV alongside the XML so the daily ETL runs unattended (TD1).
5. [fornitore-nome-ufficiale](fornitore-nome-ufficiale.md) — add official VAT-to-supplier-name mapping once an official source is verified (Q2).
