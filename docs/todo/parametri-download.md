# Automatic parameters CSV download

Depends on: —
Open questions: Q1

## What
Download `PO_Parametri_Mercato_Libero_E_AAAAMMGG.csv` from the Open Data page
and load it into the ETL, replacing the manual snapshot in `data/` (TD1). The
dated filename stays the reference date; a manual file override remains possible.

## Done when
- `python -m etl scarica` (or the ETL command) downloads the dated parameters
  CSV alongside the XML, with allowlisted host, HTTPS, size and timeout limits.
- Filename date validation and the mandatory-parameter check still block the
  swap on a malformed or incomplete file.
- The fallback manual path is documented; tests cover the new download path;
  `just check` passes.
