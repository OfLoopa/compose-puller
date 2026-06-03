# Update Center

Pull-based Docker Compose update daemon for machines that should watch a remote
compose file, cache new revisions locally, and apply an update only when told to.

The current implementation supports GitLab as the poller source.

## How It Works

On application startup, Update Center performs one initial poll of the configured
GitLab compose file. If the compose file revision is new, it is downloaded into
the local queue. After that, the background watcher starts automatically.

Applying an update is intentionally separate from polling. `POST /api/update`
starts a background update job and returns immediately with a job id. The job
validates the queued compose file, backs up the current compose file and named
volumes when possible, pulls images, and runs `docker compose up -d`.

The managed compose stack uses `STACK_PROJECT_NAME`. Do not use
`COMPOSE_PROJECT_NAME` for the managed stack, because Docker Compose also uses it
for the Update Center service itself.

## Quick Start

Prepare local files:

```bash
make prebuild
```

Edit `docker/.env`:

```env
GITLAB_BASE_URL=https://gitlab.com
GITLAB_TOKEN=your-project-access-token
GITLAB_PROJECT_PATH=group/project
GITLAB_COMPOSE_FILE_PATH=path/to/docker-compose.yml
GITLAB_REF=main
STACK_PROJECT_NAME=managed_stack
```

Start the service:

```bash
make up
```

Open:

```text
http://localhost:9876/ui
```

Docker socket access is powerful. Treat this service as host-root equivalent.

## Make Commands

- `make prebuild` prepares `docker/.env`, `.local-state`, and `.local-stack`
- `make up` builds and starts Update Center with Docker Compose
- `make down` stops the Update Center compose stack
- `make logs` follows Update Center logs
- `make build-prod` builds the production image
- `make build-dev` builds the devcontainer image
- `make test` runs pytest through Poetry
- `make compile` compile-checks `src` and `tests`
- `make run` runs the API locally with Uvicorn

## Configuration

Main environment variables:

```env
UPDATE_CENTER_PORT=9876
STATE_DIR=/var/lib/update-center
BACKUP_DIR=/var/lib/update-center/backups
STACK_WORKDIR=/srv/machine-stack
STACK_COMPOSE_FILE=docker-compose.yml
STACK_PROJECT_NAME=managed_stack

GITLAB_BASE_URL=https://gitlab.com
GITLAB_TOKEN=replace-me
GITLAB_PROJECT_PATH=group/subgroup/config-service
GITLAB_COMPOSE_FILE_PATH=machines/machine-a/docker-compose.yml
GITLAB_REF=main

POLL_INTERVAL_SECONDS=60
UPDATE_PULL_IMAGES=true
UPDATE_REMOVE_ORPHANS=true
UPDATE_TIMEOUT_SECONDS=300
```

`make prebuild` creates `docker/.env` for local Docker Compose runs and rewrites
state/stack paths to local absolute folders under this repository.

## API

UI:

- `GET /ui`

Status and polling:

- `GET /api/status`
- `GET /api/health`
- `GET /api/compose-status`
- `POST /api/check`
- `POST /api/watch/start`
- `POST /api/watch/stop`
- `GET /api/history`

Updates:

- `POST /api/update`
- `POST /api/rollback`
- `GET /api/update/history`
- `GET /api/update/jobs/{job_id}`
- `GET /api/update/jobs/{job_id}/logs`
- `WS /api/update/jobs/{job_id}/logs/ws`

Compatibility aliases also exist for common root paths such as `/status`,
`/health`, `/compose-status`, `/check`, `/update`, and `/rollback`.

## Update Flow

Check queued revisions:

```bash
curl http://localhost:9876/api/history
```

Start an update job for the pending/latest revision:

```bash
curl -X POST http://localhost:9876/api/update
```

Start an update job for a specific queued revision:

```bash
curl -X POST http://localhost:9876/api/update \
  -H "Content-Type: application/json" \
  -d '{"revision":"<revision>"}'
```

Inspect job state:

```bash
curl http://localhost:9876/api/update/jobs/<job_id>
```

Read job logs:

```bash
curl http://localhost:9876/api/update/jobs/<job_id>/logs
```

Watch logs over websocket:

```text
ws://localhost:9876/api/update/jobs/<job_id>/logs/ws
```

Check the managed compose stack:

```bash
curl http://localhost:9876/api/compose-status
```

## Test Compose File

A small GitLab test-project compose file is available at:

```text
docker/test-stack.compose.yml
```

Upload it to your test GitLab project as the file configured by
`GITLAB_COMPOSE_FILE_PATH`. Change the visible version text and commit to test
polling and update detection.

## Development

Install dependencies:

```bash
poetry install --with test --no-root
```

Run checks:

```bash
make test
make compile
```

Run the API locally:

```bash
make run
```

More development notes live in [docs/development.md](docs/development.md).

## Ubuntu/Systemd Sketch

```bash
sudo mkdir -p /opt/update-center
sudo cp -r . /opt/update-center/
sudo cp /opt/update-center/.env.example /opt/update-center/docker/.env
sudo nano /opt/update-center/docker/.env

sudo chmod +x /opt/update-center/scripts/start.sh
sudo cp /opt/update-center/scripts/update-center.service /etc/systemd/system/update-center.service
sudo systemctl daemon-reload
sudo systemctl enable --now update-center
```
