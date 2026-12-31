#!/bin/sh
# Entrypoint del container Datasette: delega a serve.py la sorveglianza del DB
# e le impostazioni di Datasette (docs/architecture/web.md).
set -eu

: "${OFFERTE_DB:=/var/lib/offerte/db/offerte.db}"
export OFFERTE_DB

exec python "$(dirname "$0")/serve.py"
