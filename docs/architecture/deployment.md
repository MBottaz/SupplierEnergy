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
| `OFFERTE_PARAMETRI` | unset | optional local parameters CSV override; when unset `scarica` downloads the dated CSV alongside the XML |
| `OFFERTE_FORNITORI` | unset | optional local ARERA seller-names export override (.zip/.xlsx); when unset `scarica` downloads the current export from the ARERA page (a failed download is only a note) |
| `OFFERTE_STATO_FILE` | `stato.txt` beside `OFFERTE_DB` | `stato.txt` homepage snippet written atomically after a successful swap (Compose uses `/var/lib/offerte/stato/stato.txt`) |
| `OFFERTE_DATASETTE_POLL` | `2` | seconds between `serve.py` checks of the database file identity |

An explicit command-line option takes precedence over its environment variable.
`--db` remains supported by the ETL. The ETL creates and swaps
`offerte.db.new` and `offerte.db.prev` in the same configured database
directory. Keep that directory on one writable volume for the ETL and a
read-only mount for Datasette; the raw directory is a separate ETL-only mount.

A single Debian 13 host (Netcup, user `elf`) runs Docker Compose: `offerte-etl`
is a one-shot batch job, `offerte-datasette` (defined in `compose.yml`) serves
the read-only table at `/offerteEE`, and Caddy (`deploy/compose.prod.yml`) is
the only public ingress.
Caddy serves the instruction homepage at `/` from `deploy/caddy/index.html`
(with the live `stato` sentence included from the `stato.txt` snippet), the
public Markdown agent guide at `/guide.md` from `deploy/caddy/guide.md`, and
provides public TLS and per-IP rate limiting on `/offerteEE/*` (read-only
Datasette browsing, port 8001). Agents have no shell, filesystem, database or
CLI access: Datasette is the only public query surface. Production ingress is
`https://energia.firewrks.net` (A and AAAA records set).

## Runtime layout

```text
/var/lib/offerte/db/offerte.db
/var/lib/offerte/db/offerte.db.new
/var/lib/offerte/db/offerte.db.prev
/var/lib/offerte/stato/stato.txt
/var/lib/offerte/raw/YYYY-MM-DD/
/var/lib/offerte/db/etl.lock
```

`offerte.db`, `.new` and `.prev` stay in the same directory and on the same
volume: the ETL completes validation and then uses the atomic rename. The
database and the raw files are separate directories. The ETL service mounts the
database, `offerte-stato` and raw directories read-write; the Datasette service
mounts only the database read-only and does not mount the raw directory; Caddy
mounts only the `offerte-stato` volume read-only to read `stato.txt` (never
`offerte.db`). There is no auth volume: the deployment uses no application
credentials or sessions.

Paths are configurable without code changes; the environment variables are
listed under Configuration above; a command-line option takes precedence over
its environment variable. The `offerte-etl` user owns the database and raw
directories; Datasette runs as UID `1002` with GID `1000` (the shared
`offerte-db` group). The effective protection of the Datasette read-only mount
is the responsibility of the Docker/systemd configuration, in addition to
`mode=ro` and `PRAGMA query_only=ON` in the code.

## Docker image

`Dockerfile` builds one multi-stage image for the one-shot ETL batch: the build
stage creates the Python environment from `uv.lock` (`--locked --no-dev`), while
the runtime stage copies only `etl/` and contains the virtual environment and the
runtime directories. There is no `offerte-mcp` user or server command. Base
Python and uv images are pinned by digest; the image includes no tests, raw
files, local databases or development tools, and starts as the non-root
`offerte-etl` user.

The entrypoint is `python` with default `-m etl scarica`; the batch job selects
the same artifact explicitly with `-m etl scarica`. Read-only filesystem,
`no-new-privileges`, dropped capabilities and the `tmpfs` for `/tmp` are applied
by the Docker services, not implicitly by the application process. Build from
the repository root:

```bash
docker build --tag offerte:local .
```

The same image runs the ETL batch job (the parameters CSV is downloaded
alongside the XML; a local file can override it with `--parametri`):

```bash
docker run --rm --user offerte-etl \
  --security-opt no-new-privileges --cap-drop ALL \
  -v offerte-db:/var/lib/offerte/db \
  -v offerte-raw:/var/lib/offerte/raw \
  offerte:local -m etl scarica \
  --db /var/lib/offerte/db/offerte.db \
  --raw-dir /var/lib/offerte/raw
```

The Datasette container must keep its database mount read-only and must not be
given a raw mount.

## Docker Compose services

`compose.yml` defines the ETL batch job and the read-only Datasette surface; the
production override adds the ingress and the production resource limits
(`deploy/compose.local.yml` replaces the named volumes with local bind mounts and
runs as the host UID/GID):

- `offerte-etl` is a batch job from the `offerte:local` image under the `etl`
  profile, runs as `offerte-etl`, mounts the database and the dated raw directory
  read-write, uses `restart: "no"` and exits when the ETL finishes. It is never
  started by `docker compose up`.
- `offerte-datasette` (in `compose.yml`) serves the same database read-only
  through a pinned third-party image at `/offerteEE` (`web.md`). It runs as UID
  `1002` with GID `1000` (the shared `offerte-db` group) so it reads the `0640`
  database without being root, mounts the database volume read-only, has a
  read-only root filesystem, publishes `127.0.0.1:8001` on host loopback only,
  and runs `deploy/datasette/serve.sh`, which holds all settings. It is not part
  of the `offerte:local` image. Local and production use the same service
  definition, image and `serve.sh`/metadata configuration.
- `caddy` (production override only) terminates public TLS, renders the homepage
  with `templates` from the ETL-written `stato.txt` snippet (`offerte-stato`
  volume mounted read-only), serves `/guide.md` and the `/offerteEE` surface,
  returns an Italian 404 for unknown paths, and depends on a healthy
  `offerte-datasette`.

The database volume holds `offerte.db`, its `.new` and `.prev` snapshots, and
the `etl.lock` file; the `offerte-stato` volume holds the tiny `stato.txt`
homepage snippet (and its `.new` temporary during atomic replace), never
`offerte.db`. The ETL downloads the dated parameters CSV and the ARERA
seller export together with the XML into the raw volume. Local files remain
possible as manual overrides (`--parametri`/`OFFERTE_PARAMETRI` and
`--fornitori`/`OFFERTE_FORNITORI`) mounted into the container; the parameters
filename must keep the `PO_Parametri_..._AAAAMMGG.csv` form because the date is
read from it.

Copy `.env.example` to `.env` to override the parameter CSV or seller export location, then build
the image and run the ETL (the database volume must be produced by the ETL
before Datasette starts):

```bash
cp .env.example .env
docker compose build
docker compose --profile etl run --rm offerte-etl
```

With the production override (`COMPOSE_FILE=compose.yml:deploy/compose.prod.yml`)
start the `/offerteEE` surface and the ingress:

```bash
docker compose build                     # offerte:local image
docker compose build caddy               # Caddy image with the rate-limit plugin
docker compose up -d offerte-datasette caddy
```

`offerte-datasette` pulls the pinned third-party image (no build) and needs no
extra environment variables: it reads `offerte.db` from the database volume.
Its entrypoint (`deploy/datasette/serve.sh`) runs `serve.py`, which supervises
Datasette and restarts it when the database file is atomically replaced, so no
operator restart is needed after an ETL run (scheduled or manual):

```bash
docker compose --profile etl run --rm offerte-etl
```

## ETL timer (systemd)

`deploy/systemd/` holds the two units of the daily batch. They are the only
scheduling mechanism: no cron, no in-process scheduler, no auto-deploy.

- `offerte-etl.service` (`Type=oneshot`) runs
  `docker compose --profile etl run --rm offerte-etl` in the repository
  directory as user `elf`. A failed run and a run refused by the lock leave the
  database untouched, so the `/offerteEE` surface keeps serving the previous
  snapshot; a successful swap changes the DB file identity and Datasette
  restarts itself within its poll interval.
- `offerte-etl.timer` fires every day at 05:00 Europe/Rome (the time zone is in
  the calendar expression, the host clock is UTC) with `Persistent=true`, so a
  run skipped while the machine was off happens at the next boot.
- The overlap guard is the ETL lock, not systemd: a manual run holding
  `etl.lock` makes the scheduled one exit with code 3 (`etl_in_corso`), the unit
  fails, the database is untouched and Datasette keeps serving it. The unit
  takes `TimeoutStartSec=3600` (download plus full parse) and the hardening
  listed in the unit file: `ProtectSystem=strict`, `ProtectHome=read-only`,
  `PrivateDevices`, `RestrictNamespaces`, `UMask=0077`, `MemoryMax=512M`. The
  limits on the container itself stay in `compose.yml` and
  `deploy/compose.prod.yml`.

Prerequisites on the host: the production clone in `/home/elf/offerte`, an
`.env` there with `COMPOSE_FILE=compose.yml:deploy/compose.prod.yml`, user `elf`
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
journalctl -u offerte-etl.service -n 50          # ETL JSON output
systemctl show offerte-etl.service -p Result     # success
curl -fsS 'http://127.0.0.1:8001/offerte/stato.json'   # Datasette serves the new snapshot
```

The `snapshot_date` and `n_offerte_attive` in `stato.json` must match the run
just started; wait one poll interval of `serve.py` if the restart is still in
progress. A run refused by the lock shows `Result=exit-code` and
`etl_in_corso` in the journal: nothing to fix.

To change the time or the frequency, edit `OnCalendar=` in the timer, reinstall
it as above and check the result with `systemd-analyze calendar
'*-*-* 05:00:00 Europe/Rome'`. Units are not reloaded automatically: after a
`git pull` that changes them, reinstall.

If the first scheduled run fails inside the sandbox while the same command
works by hand, the journal names the blocked path; the fix is a narrow
`ReadWritePaths=` for that path, not disabling the hardening.

## Deploy and shut down (runbook)

Copy-paste commands to load the database and bring the Datasette surface up and
down, on a local machine and on the target VPS. The image, the service and the
database format are the same in both cases; only the database location and the
ingress differ. Verify with the Datasette JSON endpoint (200 only when the
database is readable).

### Local machine

Prerequisites: Docker Engine with the Compose v2 plugin (or Podman with
`podman-compose`), `uv` and `just` for the ETL commands.

Load and serve locally:

```bash
# 1. database: fixture (small smoke fixture, active offer) or real data
just etl-fixture          # tiny checked-in fixture with one active offer
just etl-scarica          # download the current XML and load it
just etl-pun              # optional: monthly PUN

# 2. serve build/offerte.db with Datasette on 127.0.0.1:8001
just datasette-locale    # docker compose -f compose.yml -f deploy/compose.local.yml up -d offerte-datasette

# 3. verify (in another shell)
curl -fsS 'http://127.0.0.1:8001/offerte/stato.json'
```

The `compose.local.yml` override bind-mounts `build/` for both services, runs
them as the host UID/GID (set `OFFERTE_LOCAL_UID` and `OFFERTE_LOCAL_GID` if
yours differ from `1000`) and adds `:z` to the bind mounts for SELinux hosts. It
needs no network downloads. Its `offerte-etl` service runs only the local
fixture mode; do not run it after `just etl-scarica`: it would replace the real
database with the small fixture database.

Shut down:

```bash
# stop and remove the local services (the build/ database is kept)
docker compose -f compose.yml -f deploy/compose.local.yml down
# optional: remove the generated database and raw downloads (both ignored by Git)
rm -f build/offerte.db build/offerte.db.new build/offerte.db.prev
rm -rf raw/
```

Podman is a drop-in replacement for the local Compose commands, verified on a
host without Docker:

```bash
podman-compose -f compose.yml -f deploy/compose.local.yml run --rm offerte-etl
podman-compose -f compose.yml -f deploy/compose.local.yml up -d offerte-datasette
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

# no public origin port: keep only SSH reachable
sudo ufw default deny incoming
sudo ufw allow OpenSSH
sudo ufw enable

# clone the repository and prepare the configuration
git clone <repository> offerte && cd offerte
cp .env.example .env      # parameter CSV location; edit if needed
```

Deploy:

```bash
# 1. build the application image and the Caddy image
docker compose build
docker compose build caddy

# 2. load a database on the host (downloads the current XML)
docker compose --profile etl run --rm offerte-etl

# 3. start Datasette (port published only on host loopback) and Caddy
docker compose up -d offerte-datasette caddy

# 4. verify on the host loopback
curl -fsS 'http://127.0.0.1:8001/offerte/offerte_attive.json?_size=1'   # 200

# 5. verify through Caddy (public TLS)
curl -fsS -o /dev/null -w '%{http_code}\n' https://energia.firewrks.net/                 # 200 homepage
curl -s  -o /dev/null -w '%{http_code}\n' https://energia.firewrks.net/offerteEE          # 302 -> table
curl -fsS 'https://energia.firewrks.net/offerteEE/offerte/offerte_attive.json?_facet=tipo_offerta&_size=1'
curl -s  -o /dev/null -w '%{http_code}\n' 'https://energia.firewrks.net/offerteEE/offerte.json?sql=select+1'   # 403
curl -s  -o /dev/null -w '%{http_code}\n' 'https://energia.firewrks.net/offerteEE/offerte/etl_run.json'       # 403
```

The Datasette port `8001` is bound to host loopback only and is never opened in
the firewall: `/offerteEE` reaches it through Caddy. The UFW rules above stay as
they are (SSH plus 80/443 for Let's Encrypt and TLS).

Update after a new commit (deployments are manual by design: no auto-deploy polling).
`deploy/aggiorna-vps.sh` runs the whole sequence from the production clone in
one command:

```bash
./deploy/aggiorna-vps.sh
```

It does `git pull --ff-only`, `docker compose build`, `docker compose build
caddy`, `docker compose up -d offerte-datasette caddy`, `docker compose --profile
etl run --rm offerte-etl` (a failed ETL is a warning: the database stays on the
previous snapshot), warns if an installed systemd unit differs from
`deploy/systemd/`, and verifies Datasette on loopback and the homepage through
Caddy. The same steps by hand:

```bash
git pull
docker compose build                                   # offerte:local image
docker compose build caddy                             # Caddyfile, homepage and guide changed
docker compose up -d offerte-datasette caddy           # recreate on the new image/config
docker compose --profile etl run --rm offerte-etl      # refresh offers/PUN (one-shot, locked; Datasette reloads itself)
```

If `offerte-datasette` restarts in a loop, the container cannot read the
database: check that the volume is mounted read-only at `/var/lib/offerte/db`
and that the file mode is `0640` in group `1000` (`docker compose logs
offerte-datasette` shows the SQLite permission error). If `/offerteEE` returns
`404` while the container answers on `8001`, the Caddy image was not rebuilt:
the route lives in `deploy/caddy/Caddyfile`.

Shut down, keeping the data:

```bash
# stop Datasette and Caddy
docker compose stop offerte-datasette caddy   # keep the containers and the volumes
docker compose down                           # remove the containers, keep the named volumes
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
docker volume rm offerte_offerte-db offerte_offerte-raw offerte_offerte-stato
```

Host-directory persistence (recommended for backup and restore; the design
prefers explicit paths over named volumes). Replace the named volumes with bind
mounts through an override:

```yaml
# deploy/compose.vps.yml
services:
  offerte-datasette:
    volumes:
      - /var/lib/offerte/db:/var/lib/offerte/db:ro
  offerte-etl:
    volumes:
      - /var/lib/offerte/db:/var/lib/offerte/db
      - /var/lib/offerte/raw:/var/lib/offerte/raw
```

Compose merges `volumes` by container path, so each entry above replaces the
named volume mounted at the same target; the ephemeral `offerte-stato` snippet
volume stays named and is regenerated by the ETL. Create the directories with the
container UID/GID (image defaults: `offerte-etl` 1001, group `offerte-db` 1000;
Datasette uses UID `1002` in the same group), then confirm the resolved mounts
before starting:

```bash
sudo groupadd -g 1000 offerte-db || true
sudo useradd -u 1001 -g offerte-db --no-create-home --shell /usr/sbin/nologin offerte-etl || true
sudo install -d -o offerte-etl -g offerte-db -m 0750 /var/lib/offerte/db
sudo install -d -o offerte-etl -g offerte-db -m 0700 /var/lib/offerte/raw
docker compose -f compose.yml -f deploy/compose.vps.yml config | grep -A2 volumes
docker compose -f compose.yml -f deploy/compose.vps.yml up -d offerte-datasette caddy
```

The Datasette container reads the database through the group permissions of that
directory: `/var/lib/offerte/db` is `0750` `offerte-etl:offerte-db` and
`offerte.db` is `0640`, so UID `1002` with GID `1000` is enough and no `chmod`
change is needed. With the production override the files are combined as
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

Datasette readiness is its Compose healthcheck (`offerte/offerte_attive.json?_size=1`
on `127.0.0.1:8001`): it becomes healthy only when the database is readable
read-only. The service never creates an empty database: an uninitialized volume
stays a controlled error, not a silently empty database.

## Target host and Caddy

- Target: Netcup VPS, Debian 13, 2 GB RAM / 2 vCore / 60 GB SSD, user `elf`,
  domain `energia.firewrks.net` with A and AAAA records set. Automatic security
  updates, key-based SSH.
- **Caddy is the only public ingress** (`deploy/compose.prod.yml` +
  `deploy/caddy/`): public TLS via Let's Encrypt (HTTP-01, so port 80 must be
  open), the server-rendered instruction homepage at `/`, per-IP rate limiting
  on `/offerteEE/*`, Italian 404 for every other path. Routes and the `handle_path`
  stripping rule: `web.md` §4. The Datasette port stays published on host
  loopback only (`127.0.0.1:8001`); the origin is not directly reachable from
  the Internet. `admin off` in the Caddyfile matters because Caddy runs with
  `network_mode: host` (real client IPs for the rate limiter), so its admin API
  must not sit on loopback.
- Production `.env` (not committed, `chmod 600`): `COMPOSE_FILE=compose.yml:deploy/compose.prod.yml`,
  `OFFERTE_DOMAIN` and `ACME_EMAIL` (Let's Encrypt contact, not a secret).
- Services on the target host with the production override: `offerte-datasette`
  (8001, the `/offerteEE` surface, no build and only its internal `OFFERTE_DB`
  path) and `caddy` (80/443, the only public ingress). `docker compose up -d`
  without arguments starts both; the ETL stays under the `etl` profile.
- Updates are manual (`git pull`, build, `up -d`); there is deliberately no
  auto-deploy polling.
- Container users: the application image has `offerte-etl` (1001, writes in
  `/var/lib/offerte`) in group `offerte-db` (1000); the third-party Datasette
  container runs as numeric UID `1002` in the same group to read the DB. systemd
  units for the ETL timer use hardening:
  `NoNewPrivileges`, `ProtectSystem=strict`, `ProtectHome`, `PrivateTmp`,
  minimal `ReadWritePaths`, `MemoryMax`.
- VPS persistence: named volumes `offerte-db` / `offerte-raw` by default;
  host-directory bind mounts (`/var/lib/offerte/db`, `/var/lib/offerte/raw`) via
  an override are the documented alternative for backup/restore. In both cases
  the active DB, `.new`, `.prev` and the lock must stay on the same filesystem.
- Backup: the DB is rebuildable; save at least the configuration and the
  active/previous database. Raw files are not kept as a functional requirement.
- Datasette's readiness endpoint is checked on host loopback (or via
  `docker compose exec`), not through Caddy (which exposes the homepage and
  serves `/offerteEE`).
- ETL timer and the Datasette reload rule: see `etl.md` and the systemd
  section above.
