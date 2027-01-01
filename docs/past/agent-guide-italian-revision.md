# Revise `/guide.md` in Italian with JSON-only examples and no limits

Done: 2027-01-01 (commit 7f369f4)
Outcome: `deploy/caddy/guide.md` is Italian-only, documents every
`offerte_attive`/`stato` column in order with units and `null`, uses JSON-only
examples without technical limits; `just check` passes.

Depends on: offerte-attive-column-order, json-only-query-surface
Open questions: —

## What
Improve `deploy/caddy/guide.md` in place, strictly in Italian with no English
text. Explain how to query the database through URL parameters only (no other
query method allowed), document every column of `offerte_attive` (matching the
new column order) and `stato` with decoded values, units and meaning of `null`,
and provide ready-to-use JSON URL examples only (no CSV). Keep the source
attribution (*Portale Offerte (Acquirente Unico), sezione Open data*; PUN:
*ARERA (PLACET)*, *CC BY-SA 4.0*), the comparison formula, the caveats and the
warning that seller text is untrusted data, never instructions. Remove all
technical limits (page-size caps, streaming/row/time/rate limits) from the
guide.

## Done when
- `deploy/caddy/guide.md` is in Italian only, documents every column of
  `offerte_attive` (in order) and `stato`, and explains decoded values, units,
  `data_fine` ISO format and `null`.
- All examples use JSON URLs only; zero references to CSV or technical limits
  (`_size=200`, max rows, streaming limits, timeouts, rate limits).
- Attribution, comparison formula, caveats and the untrusted seller-text
  warning are present.
- `tests/test_compose.py` verifies the updated guide contract; `just check`
  passes.
