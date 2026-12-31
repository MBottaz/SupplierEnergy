# Deployment

Operational detail for configuration, the Docker image, the Compose services and
the target VPS. System map: `index.md`; ETL internals: `etl.md`; the `/offerteEE`
and homepage side: `web.md`. The folder `deploy/` holds only the configuration
files; this document explains them.

## Configuration

The runtime defaults are suitable for the deployment volume:

| Variable | Default | Used for |
| --- | --- | --- |
| `OFFERTE_DB` | `/var/lib/offerte/db/offerte.db` | active SQLite database (with `.new` and `.prev` beside it) |
| `OFFERTE_RAW_DIR` | `/var/lib/offerte/raw` | dated raw downloads |
| `OFFERTE_PARAMETRI` | unset | parameter CSV; v1 mounts the current snapshot and updates it manually (automatic download is a production task) |
| `OFFERTE_MCP_HOST` | `127.0.0.1` | MCP HTTP bind address (loopback only in this phase) |
| `OFFERTE_MCP_PORT` | `8000` | MCP HTTP port; takes precedence over `PORT` |
| `PORT` | unset | fallback port convention for hosted HTTP platforms |
| `OFFERTE_MCP_CONSENTI_NON_LOOPBACK` | unset | explicit opt-in to a non-loopback HTTP bind (containers only) |
| `OFFERTE_MCP_ALLOWED_HOSTS` | unset | comma-separated public hostnames for DNS-rebinding protection (required in production behind Caddy) |

An explicit command-line option takes precedence over its environment variable.
`--db` remains supported by the MCP server and by the ETL. The ETL creates and
swaps `offerte.db.new` and `offerte.db.prev` in the same configured database
directory. Keep that directory on one writable volume for the ETL and a
read-only mount for MCP; the raw directory is a separate ETL-only mount.

A single Debian 13 host (Netcup, user `elf`) runs Docker Compose: `offerte-mcp`
is long-running, `offerte-etl` is a one-shot batch job, and Caddy
(`deploy/compose.prod.yml`) is the only public ingress. Caddy serves the
instruction homepage at `/` from `deploy/caddy/index.html`, and provides public
TLS and per-IP rate limiting on `/mcp` (MCP, port 8000) and `/offerteEE/*`
(read-only Datasette browsing, port 8001). Agents have no shell, filesystem,
database or CLI access: MCP is the only agent-facing interface. Production
ingress is `https://energia.firewrks.net` (A and AAAA records set).

## Runtime layout

```text
/var/lib/offerte/db/offerte.db
/var/lib/offerte/db/offerte.db.new
/var/lib/offerte/db/offerte.db.prev
/var/lib/offerte/raw/YYYY-MM-DD/
/var/lib/offerte/db/etl.lock
```

`offerte.db`, `.new` and `.prev` stay in the same directory and on the same
volume: the ETL completes validation and then uses the atomic rename. The
database and the raw files are separate directories. The ETL service mounts both
read-write; the MCP service mounts only the database read-only and does not
mount the raw directory. There is no auth volume: the deployment uses no
application credentials or sessions.

Paths and the HTTP bind are configurable without code changes; the environment
variables are listed under Configuration above; a command-line option takes
precedence over its environment variable. The `offerte-etl` user owns the database and raw
directories; `offerte-mcp` belongs to the shared read group of the database. The
effective protection of the MCP read-only mount is the responsibility of the
Docker/systemd configuration, in addition to `mode=ro` and `PRAGMA query_only=ON`
in the code.

## Docker image

`Dockerfile` builds one multi-stage image: the build stage creates the Python
environment from `uv.lock` (`--locked --no-dev`), while the runtime stage
contains only the virtual environment, the `etl` and `offerte` packages, and the
runtime directories. Base Python and uv images are pinned by digest; the image
includes no tests, raw files, local databases or development tools, and starts as
the non-root `offerte-mcp` user.

The entrypoint is `python` with default `-m offerte.mcp`; the batch job selects
the same artifact with `-m etl scarica`, and the Docker configuration selects
`offerte-etl` without duplicating the image. Read-only filesystem,
`no-new-privileges`, dropped capabilities and the `tmpfs` for `/tmp` are applied
by the Docker services, not implicitly by the application process. Build from
the repository root:

```bash
docker build --tag offerte:local .
```

The same image selects the ETL module by replacing the command and, for a batch
run, the user (the parameter CSV is mounted from `data/`):

```bash
docker run --rm --user offerte-etl \
  --security-opt no-new-privileges --cap-drop ALL \
  -v offerte-db:/var/lib/offerte/db \
  -v offerte-raw:/var/lib/offerte/raw \
  -v "$PWD/data:/var/lib/offerte/parametri:ro" \
  offerte:local -m etl scarica \
  --db /var/lib/offerte/db/offerte.db \
  --raw-dir /var/lib/offerte/raw \
  --parametri /var/lib/offerte/parametri/PO_Parametri_Mercato_Libero_E_20261014.csv
```

The MCP container must keep its database mount read-only and must not be given a
raw mount.

## Docker Compose services

`compose.yml` runs both processes from that image:

- `offerte-mcp` is long-running, runs as the non-root `offerte-mcp` user, mounts
  the database read-only, has a read-only root filesystem with a `tmpfs` for
  `/tmp`, drops all capabilities, and publishes the MCP port only on the host
  loopback (`127.0.0.1:${OFFERTE_MCP_PORT:-8000}:8000`). It does not mount the
  raw directory. Inside the container it listens on `0.0.0.0`, because only then
  does the published port reach the process: the non-loopback bind is made
  explicit by `OFFERTE_MCP_CONSENTI_NON_LOOPBACK`, never implicit. A healthcheck
  runs `python -m offerte.mcp --verifica`.
- `offerte-etl` is a batch job under the `etl` profile, runs as `offerte-etl`,
  mounts the database and the dated raw directory read-write, uses
  `restart: "no"` and exits when the ETL finishes. It is never started by
  `docker compose up` and is not started by MCP.
- `offerte-datasette` (production override only, `deploy/compose.prod.yml`)
  serves the same database read-only through a pinned third-party image at
  `/offerteEE` (`web.md`). It runs as UID `1002` with GID
  `1000` (the shared `offerte-db` group) so it reads the `0640` database without
  being root, mounts the database volume read-only, has a read-only root
  filesystem, publishes `127.0.0.1:8001` on host loopback only, and runs
  `deploy/datasette/serve.sh`, which holds all settings. It is not part of the
  `offerte:local` image.

The database volume holds `offerte.db`, its `.new` and `.prev` snapshots, and
the `etl.lock` file. The parameter CSV is mounted (not baked into the image):
the snapshot in `data/` (`OFFERTE_PARAMETRI_DIR`, default `./data`;
`OFFERTE_PARAMETRI_NOME`, default `PO_Parametri_Mercato_Libero_E_20261014.csv`)
is updated **manually** by replacing the file on the host. Its filename must keep
the `PO_Parametri_..._AAAAMMGG.csv` form because the date is read from it. A
stale snapshot is a known limitation (TD1 in `../open_questions.md`).

Copy `.env.example` to `.env` to override the port and the parameter CSV
location, then build and start MCP (the database volume must already contain a
database produced by the ETL):

```bash
cp .env.example .env
docker compose build
docker compose up -d offerte-mcp
```

With the production override (`COMPOSE_FILE=compose.yml:deploy/compose.prod.yml`)
start also the `/offerteEE` surface and the ingress:

```bash
docker compose build                     # offerte:local image
docker compose build caddy               # Caddy image with the rate-limit plugin
docker compose up -d offerte-mcp offerte-datasette caddy
```

`offerte-datasette` pulls the pinned third-party image (no build) and needs no
extra environment variables: it reads `offerte.db` from the same volume as MCP,
so it must start after the ETL has produced a database.

Run the ETL manually, then restart the Datasette surface so it serves the new
snapshot (it keeps the replaced file open). Scheduled runs do this themselves
(`offerte-etl.service`), manual runs do not:

```bash
docker compose --profile etl run --rm offerte-etl
docker compose restart offerte-datasette   # production file only
```

## ETL timer (systemd)

`deploy/systemd/` holds the two units of the daily batch. They are the only
scheduling mechanism: no cron, no in-process scheduler, no auto-deploy.

- `offerte-etl.service` (`Type=oneshot`) runs
  `docker compose --profile etl run --rm offerte-etl` in the repository
  directory as user `elf`, then `ExecStartPost` restarts `offerte-datasette`.
  `ExecStartPost` runs only when `ExecStart` exits 0, so a failed run and a run
  refused by the lock never restart Datasette: the `/offerteEE` surface keeps
  serving the previous snapshot instead of switching to a broken one.
- `offerte-etl.timer` fires every day at 05:00 Europe/Rome (the time zone is in
  the calendar expression, the host clock is UTC) with `Persistent=true`, so a
  run skipped while the machine was off happens at the next boot.
- The overlap guard is the ETL lock, not systemd: a manual run holding
  `etl.lock` makes the scheduled one exit with code 3 (`etl_in_corso`), the unit
  fails, the database is untouched and Datasette is not restarted. The unit
  takes `TimeoutStartSec=3600` (download plus full parse) and the hardening
  listed in the unit file: `ProtectSystem=strict`, `ProtectHome=read-only`,
  `PrivateDevices`, `RestrictNamespaces`, `UMask=0077`, `MemoryMax=512M`. The
  limits on the container itself stay in `compose.yml` and
  `deploy/compose.prod.yml`.

Prerequisites on the host: the production clone in `/home/elf/offerte`, an
`.env` there with `COMPOSE_FILE=compose.yml:deploy/compose.prod.yml` (the
`restart` step needs the production override to know the service), user `elf`
in the `docker` group, and a database already loaded by a first manual run.

Install and enable:

```bash
cd /home/elf/offerte
git pull
sudo install -m 0644 deploy/systemd/offerte-etl.service deploy/systemd/offerte-etl.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now offerte-etl.timer
systemctl list-timers offerte-etl.timer          # next elapse, in local and UTC time
```

Verify that it works, without waiting for 05:00:

```bash
sudo systemctl start offerte-etl.service         # manual fire, same command line as the timer
journalctl -u offerte-etl.service -n 50          # ETL JSON output, then the Datasette restart
systemctl show offerte-etl.service -p Result     # success
curl -fsS http://127.0.0.1:8000/healthz          # MCP reads the new snapshot
curl -fsS 'http://127.0.0.1:8001/offerte/etl_run.json?_size=1'   # Datasette serves the new run
```

The last `etl_run` row must match the run just started; if it is older, the
restart did not happen (see the troubleshooting note below). A run refused by
the lock shows `Result=exit-code` and `etl_in_corso` in the journal: nothing to
fix.

To change the time or the frequency, edit `OnCalendar=` in the timer, reinstall
it as above and check the result with `systemd-analyze calendar
'*-*-* 05:00:00 Europe/Rome'`. Units are not reloaded automatically: after a
`git pull` that changes them, reinstall.

If the first scheduled run fails inside the sandbox while the same command
works by hand, the journal names the blocked path; the fix is a narrow
`ReadWritePaths=` for that path, not disabling the hardening. If the unit fails
only at the `docker compose restart offerte-datasette` step, `COMPOSE_FILE` is
missing from `.env` or `offerte-datasette` is not running.

## Deploy and shut down (runbook)

Copy-paste commands to bring the MCP service up and down, on a local machine and
on the target VPS. The image and the services are the same in both cases; only
the database location and the ingress differ. Always verify with `/healthz` (200
only when the database is readable) and `python -m offerte.mcp --verifica` (exit
0 readable, 1 missing, 2 unreadable).

### Local machine

Prerequisites: Docker Engine with the Compose v2 plugin (or Podman with
`podman-compose`), `uv` and `just` for the ETL commands.

Deploy:

```bash
# 1. database: fixture (smoke test only, it expired) or real data
just etl-fixture          # tiny checked-in fixture; the default validity filter returns nothing
just etl-scarica          # download the current XML and load it
just etl-pun              # optional: monthly PUN

# 2. build the image and start MCP on host loopback with the local override
docker compose -f compose.yml -f deploy/compose.local.yml up --build -d offerte-mcp

# 3. verify
curl -fsS http://127.0.0.1:8000/healthz
docker compose -f compose.yml -f deploy/compose.local.yml ps
```

The `compose.local.yml` override bind-mounts `build/`, runs as the host UID/GID
(set `OFFERTE_LOCAL_UID` and `OFFERTE_LOCAL_GID` if yours differ from `1000`)
and adds `:z` to the bind mounts for SELinux hosts. It needs no network
downloads. Do not run its `offerte-etl` service after `just etl-scarica`: that
service reloads the expired fixture and would replace the real database. Load
real data with `just etl-scarica`/`just etl-pun` and start only `offerte-mcp`.

Shut down:

```bash
# stop and remove the local services (the build/ database is kept)
docker compose -f compose.yml -f deploy/compose.local.yml down
# optional: remove the generated database and raw downloads (both ignored by Git)
rm -f build/offerte.db build/offerte.db.new build/offerte.db.prev
rm -rf raw/
```

Podman is a drop-in replacement for the Compose commands, verified on a host
without Docker:

```bash
podman-compose -f compose.yml -f deploy/compose.local.yml up --build -d offerte-mcp
podman-compose -f compose.yml -f deploy/compose.local.yml down
```

### VPS / target host

Prerequisites: stable Debian with automatic security updates, key-based SSH,
Docker Engine with the Compose v2 plugin, and no published port except the ones
bound to host loopback: Caddy is the only public ingress (ports 80/443).

Host bootstrap and configuration (once):

```bash
sudo apt update && sudo apt full-upgrade -y
# install Docker Engine and the Compose plugin from Docker's official repository
sudo systemctl enable --now docker

# no public MCP port: keep only SSH reachable
sudo ufw default deny incoming
sudo ufw allow OpenSSH
sudo ufw enable

# clone the repository and prepare the configuration
git clone <repository> offerte && cd offerte
cp .env.example .env      # port and parameter CSV location; edit if needed
```

Deploy:

```bash
# 1. build the application image and the Caddy image
docker compose build
docker compose build caddy

# 2. load a database on the host (downloads the current XML)
docker compose --profile etl run --rm offerte-etl

# 3. start MCP and Datasette (ports published only on host loopback) and Caddy
docker compose up -d offerte-mcp offerte-datasette caddy

# 4. verify on the host loopback
curl -fsS http://127.0.0.1:8000/healthz
docker compose exec offerte-mcp python -m offerte.mcp --verifica
curl -fsS -o /dev/null -w '%{http_code}\n' 'http://127.0.0.1:8001/offerte/offerta.json?_size=1'   # 200

# 5. verify through Caddy (public TLS)
curl -fsS -o /dev/null -w '%{http_code}\n' https://energia.firewrks.net/                 # 200 homepage
curl -s  -o /dev/null -w '%{http_code}\n' https://energia.firewrks.net/offerteEE          # 302 -> table
curl -fsS 'https://energia.firewrks.net/offerteEE/offerte/offerta.json?_facet=tipo_offerta&_size=1'
curl -s  -o /dev/null -w '%{http_code}\n' 'https://energia.firewrks.net/offerteEE/offerte.json?sql=select+1'   # 403
```

The Datasette port `8001` is bound to host loopback only and is never opened in
the firewall: `/offerteEE` reaches it through Caddy. The UFW rules above stay as
they are (SSH plus 80/443 for Let's Encrypt and TLS).

Update after a new commit (deployments are manual, TD3):

```bash
git pull
docker compose build                                   # offerte:local image
docker compose build caddy                             # Caddyfile and homepage changed
docker compose up -d offerte-mcp offerte-datasette caddy   # recreate on the new image/config
docker compose --profile etl run --rm offerte-etl      # refresh offers/PUN (one-shot, locked)
docker compose restart offerte-datasette               # serve the new snapshot on /offerteEE
```

If `offerte-datasette` restarts in a loop, the container cannot read the
database: check that the volume is mounted read-only at `/var/lib/offerte/db`
and that the file mode is `0640` in group `1000` (`docker compose logs
offerte-datasette` shows the SQLite permission error). If `/offerteEE` returns
`404` while the container answers on `8001`, the Caddy image was not rebuilt:
the route lives in `deploy/caddy/Caddyfile`.

Shut down, keeping the data:

```bash
# stop MCP, Datasette and Caddy
docker compose stop offerte-mcp offerte-datasette caddy   # keep the containers and the volumes
docker compose down                                      # remove the containers, keep the named volumes
```

Back up before any destructive step (the named volume holds `offerte.db`, `.new`,
`.prev` and the lock):

```bash
docker run --rm \
  -v offerte_offerte-db:/db \
  -v "$PWD:/backup" \
  alpine tar czf /backup/offerte-db-$(date +%F).tgz -C /db .
```

Full teardown (destructive; the database is rebuildable but the download and ETL
take time):

```bash
docker compose down
docker volume rm offerte_offerte-db offerte_offerte-raw
```

Host-directory persistence (recommended for backup and restore; the design
prefers explicit paths over named volumes). Replace the named volumes with bind
mounts through an override:

```yaml
# deploy/compose.vps.yml
services:
  offerte-mcp:
    volumes:
      - /var/lib/offerte/db:/var/lib/offerte/db:ro
  offerte-datasette:
    volumes:
      - /var/lib/offerte/db:/var/lib/offerte/db:ro
  offerte-etl:
    volumes:
      - /var/lib/offerte/db:/var/lib/offerte/db
      - /var/lib/offerte/raw:/var/lib/offerte/raw
```

Compose merges `volumes` by container path, so each entry above replaces the
named volume mounted at the same target. Create the directories with the
container UID/GID (image defaults: `offerte-etl` 1001, `offerte-mcp` 1002, group
`offerte-db` 1000), then confirm the resolved mounts before starting:

```bash
sudo groupadd -g 1000 offerte-db || true
sudo useradd -u 1001 -g offerte-db --no-create-home --shell /usr/sbin/nologin offerte-etl || true
sudo useradd -u 1002 -g offerte-db --no-create-home --shell /usr/sbin/nologin offerte-mcp || true
sudo install -d -o offerte-etl -g offerte-db -m 0750 /var/lib/offerte/db
sudo install -d -o offerte-etl -g offerte-db -m 0700 /var/lib/offerte/raw
docker compose -f compose.yml -f deploy/compose.vps.yml config | grep -A2 volumes
docker compose -f compose.yml -f deploy/compose.vps.yml up -d offerte-mcp offerte-datasette
```

The Datasette container reads the database through the group permissions of that
directory: `/var/lib/offerte/db` is `0750` `offerte-etl:offerte-db` and
`offerte.db` is `0640`, so UID `1002` with GID `1000` is enough and no `chmod`
change is needed. With the production override the three files are combined as
`compose.yml:deploy/compose.prod.yml:deploy/compose.vps.yml`.

Keep `offerte.db`, `.new`, `.prev` and `etl.lock` on the same filesystem: never
split the database directory across mounts.

## ETL lock and readiness

Two overlapping ETLs must never read and replace the same database. The lock is
an `etl.lock` file in the database directory (exclusive non-blocking `flock`),
acquired before reading and before the swap: it lives on the same persistent
volume, is shared between containers and is released even on error or
termination. If it is already held, the ETL exits with code 3 and a structured
`etl_in_corso` error, without touching the database.

MCP readiness is `python -m offerte.mcp --verifica`: exit 0 if the database is
readable read-only, 1 if missing, 2 if unreadable. It never creates an empty
database: an uninitialized volume stays a controlled error, not a silently empty
database.

## Target host and Caddy

- Target: Netcup VPS, Debian 13, 2 GB RAM / 2 vCore / 60 GB SSD, user `elf`,
  domain `energia.firewrks.net` with A and AAAA records set. Automatic security
  updates, key-based SSH.
- **Caddy is the only public ingress** (`deploy/compose.prod.yml` +
  `deploy/caddy/`): public TLS via Let's Encrypt (HTTP-01, so port 80 must be
  open), the instruction homepage at `/`, per-IP rate limiting on `/mcp` and
  `/offerteEE/*`, 404 for every other path. Routes and the `handle_path`
  stripping rule: `web.md` §4. The MCP and Datasette ports stay published on
  host loopback only (`127.0.0.1:8000`, `127.0.0.1:8001`); the origin is not
  directly reachable from the Internet. `admin off` in the Caddyfile matters
  because Caddy runs with `network_mode: host` (real client IPs for the rate
  limiter), so its admin API must not sit on loopback.
- The MCP server enforces DNS-rebinding protection via `OFFERTE_MCP_ALLOWED_HOSTS`
  (set to the public domain in production; see
  `offerte/mcp.py:impostazioni_sicurezza_trasporto`). Without it the SDK protects
  nothing when bound to `0.0.0.0`.
- Production `.env` (not committed, `chmod 600`): `COMPOSE_FILE=compose.yml:deploy/compose.prod.yml`,
  `OFFERTE_DOMAIN`, `ACME_EMAIL` (Let's Encrypt contact, not a secret),
  `OFFERTE_PARAMETRI_NOME`, and `OFFERTE_MCP_ALLOWED_HOSTS=<domain>`.
- Services on the target host with the production override: `offerte-mcp`
  (8000), `offerte-datasette` (8001, the `/offerteEE` surface, no build and no
  environment), `caddy` (80/443, the only public ingress). `docker compose up -d`
  without arguments starts all three; the ETL stays under the `etl` profile.
- Updates are manual (`git pull`, build, `up -d`); there is deliberately no
  auto-deploy polling.
- Separate container users already exist in the image: `offerte-etl` (writes in
  `/var/lib/offerte`) and `offerte-mcp` (reads the DB). systemd units for the ETL
  timer use hardening: `NoNewPrivileges`, `ProtectSystem=strict`, `ProtectHome`,
  `PrivateTmp`, minimal `ReadWritePaths`, `MemoryMax`.
- VPS persistence: named volumes `offerte-db` / `offerte-raw` by default;
  host-directory bind mounts (`/var/lib/offerte/db`, `/var/lib/offerte/raw`) via
  an override are the documented alternative for backup/restore. In both cases
  the active DB, `.new`, `.prev` and the lock must stay on the same filesystem.
- Backup: the DB is rebuildable; save at least the configuration and the
  active/previous database. Raw files are not kept as a functional requirement.
- `/healthz` is an HTTP route with no authentication and no application data: it
  returns 200 only when the DB is readable, otherwise 503. It is checked on host
  loopback (or via `docker compose exec`), not through Caddy (which exposes the
  homepage, forwards `/mcp` and serves `/offerteEE`).
- ETL timer and the Datasette restart rule: see `etl.md` and the systemd
  section above (TD2).

## Connect an MCP client

The MCP endpoint is `https://energia.firewrks.net/mcp` in production, or
`http://127.0.0.1:8000/mcp` on a local machine.

Streamable HTTP client configuration (the URL carries the `/mcp` suffix):

- **Claude Code:** `claude mcp add --transport http offerte https://<hostname>/mcp`
- **Cursor** (`~/.cursor/mcp.json`): `{"mcpServers":{"offerte":{"url":"https://<hostname>/mcp"}}}`
- **VS Code** (`.vscode/mcp.json`): `{"servers":{"offerte":{"type":"http","url":"https://<hostname>/mcp"}}}`
- **Claude Desktop** (stdio bridge, since it speaks stdio only): `{"mcpServers":{"offerte":{"command":"npx","args":["-y","mcp-remote","https://<hostname>/mcp"]}}}`
- **MCP Inspector:** `npx @modelcontextprotocol/inspector`

For a client on the same machine, stdio needs no public URL:
`uv run python -m offerte.mcp --db build/offerte.db`.

For a client on another machine during local debugging, a temporary tunnel
(e.g. `cloudflared tunnel --url http://127.0.0.1:8000`) gives a public
unauthenticated URL: use it only for debugging, never for third-party traffic,
and do not publish the MCP port directly on the Internet.
