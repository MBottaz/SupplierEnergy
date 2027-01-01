# Add minimal Datasette plugin for offer links and live `stato` intro

Done: 2027-01-01 (commit 21691ae)
Outcome: `offerte_attive.py` loads via `--plugins-dir` and adds escaped
`nome` links with display/URL fallbacks and live `snapshot_date` /
`n_offerte_attive` template variables from `stato`; `just check` passes.

Depends on: offerte-attive-column-order
Open questions: —

## What
Add one small Datasette plugin module under `deploy/datasette/plugins/` loaded
via `--plugins-dir` in `deploy/datasette/serve.py` using only the standard
library and packages already inside the pinned Datasette 0.65.7 image (no new
dependencies, no image rebuild). Implement two minimal hooks:
- `render_cell` on `offerte_attive.nome`: display fallback `nome` →
  `nome_fornitore` → `cod_offerta`, linked to `url_offerta` with fallback to
  `url_sito`. Escape seller text (`markupsafe.escape`) and allow only `http` /
  `https` URL schemes (untrusted seller data); leave JSON output untouched.
- `extra_template_vars` on `offerte_attive`: read `snapshot_date` and
  `n_offerte_attive` from `stato` (read-only) so the Offerte Overview template
  shows the exact same dynamic snapshot sentence as the Landing Page.

## Done when
- `deploy/datasette/serve.py` passes `--plugins-dir` pointing to
  `deploy/datasette/plugins/` with no extra image build or packages.
- Unit tests verify display fallbacks (`nome` → `nome_fornitore` →
  `cod_offerta`), URL fallbacks (`url_offerta` → `url_sito` → plain text),
  HTML escaping of seller text and rejection of non-`http(s)` schemes (e.g.
  `javascript:`).
- `extra_template_vars` supplies live `snapshot_date` (date only) and
  `n_offerte_attive` from `stato` without hard-coding.
- `tests/test_compose.py` and `just check` pass.
