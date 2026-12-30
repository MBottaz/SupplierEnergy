# Deployment

This folder holds the deployment configuration only. `compose.local.yml` is the local fixture override (bind-mounts `build/`, no named volumes, no network downloads). `compose.prod.yml` is the production override (resource limits, Caddy, the pinned Datasette service for `/offerteEE`). `caddy/` holds the Caddyfile, the image that adds the rate-limit plugin and the instruction homepage. `datasette/` holds the `/offerteEE` settings (`serve.sh`) and metadata (`metadata.yaml`). `systemd/` holds the daily batch units (`offerte-etl.service`, `offerte-etl.timer`); they are installed with `systemctl`, not by Compose.

The image, the Compose services, the runtime layout, the ETL timer and the target VPS are documented in `../docs/deployment.md`.
