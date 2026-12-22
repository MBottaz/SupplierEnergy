#!/bin/sh
# Avvio di Datasette in sola lettura su `offerte.db` (docs/datasette_offerteEE.md).
# Unica fonte delle impostazioni: usato da Compose e dall'avvio locale.
# Datasette 0.65 non accetta un file di configurazione, quindi le impostazioni
# passano da `--setting`; i metadati stanno in `metadata.yaml`.
set -eu

: "${OFFERTE_DB:=/var/lib/offerte/db/offerte.db}"

exec datasette serve "$OFFERTE_DB" \
	-h 0.0.0.0 -p "${OFFERTE_DATASETTE_PORT:-8001}" \
	-m "$(dirname "$0")/metadata.yaml" \
	--setting base_url /offerteEE/ \
	--setting default_page_size 50 \
	--setting max_returned_rows 200 \
	--setting sql_time_limit_ms 2000 \
	--setting default_allow_sql off \
	--setting allow_download off \
	--setting allow_csv_stream off \
	--setting max_csv_mb 20
