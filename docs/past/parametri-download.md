# Automatic parameters CSV download

Done: 2026-12-31 (commit 20aa61e)
Outcome: `python -m etl scarica` downloads the dated parameters CSV from the
allowlisted `ilportaleofferte.it` host alongside the XML; invalid filenames and
missing mandatory parameters still block the swap; `--parametri` remains the
manual override.

Depends on: —
Open questions: —

## What
Download `PO_Parametri_Mercato_Libero_E_AAAAMMGG.csv` alongside the XML, at the
same time (the CSV is republished with every offer update), replacing the manual
snapshot in `data/` (TD1). Dated URL scheme and reference date:
`docs/open_questions.md`, verified facts. The filename date is the reference
date; a manual file override remains possible.

`etl/download.py` allowlists only `https://www.ilportaleofferte.it`: the
`ilportaleofferte.it` host without `www` must be added or normalised before this
works.

## Done when
- `python -m etl scarica` downloads both files, with allowlisted host, HTTPS,
  size and timeout limits.
- Filename date validation and the mandatory-parameter check still block the
  swap on a malformed or incomplete file.
- The fallback manual path is documented; tests cover the new download path;
  `just check` passes.
