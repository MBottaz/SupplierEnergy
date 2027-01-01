#!/usr/bin/env bash
# Aggiorna la produzione sul VPS in un solo comando:
# git pull, build delle immagini, riavvio dei servizi, ETL e verifica.
# Va eseguito nella clone di produzione (dove c'è `.env` con COMPOSE_FILE).
set -euo pipefail

cd "$(dirname "$0")/.."
DOMINIO="${OFFERTE_DOMAIN:-energia.firewrks.net}"

echo "==> git pull"
git pull --ff-only

echo "==> docker compose build"
docker compose build

echo "==> docker compose build caddy"
docker compose build caddy

echo "==> docker compose up -d offerte-datasette caddy"
docker compose up -d offerte-datasette caddy

echo "==> docker compose --profile etl run --rm offerte-etl"
if ! docker compose --profile etl run --rm offerte-etl; then
  echo "ATTENZIONE: ETL fallito, il database resta sulla snapshot precedente." >&2
fi

for unit in offerte-etl.service offerte-etl.timer; do
  if [ -f "/etc/systemd/system/$unit" ] && ! cmp -s "deploy/systemd/$unit" "/etc/systemd/system/$unit"; then
    echo "NOTA: $unit è cambiato; reinstallalo e fai daemon-reload." >&2
  fi
done

echo "==> verifica"
curl -fsS -m 10 -o /dev/null "http://127.0.0.1:8001/offerte/stato.json"
echo "Datasette: ok"
curl -fsS -m 15 -o /dev/null --resolve "${DOMINIO}:443:127.0.0.1" "https://${DOMINIO}/"
echo "Homepage: ok"
