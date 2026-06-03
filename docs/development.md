# Development

This project is a FastAPI application that controls Docker through the host
Docker socket. Local development should assume the service has high privileges.

## Project Layout

- `src/api` contains FastAPI route modules.
- `src/components/poller` downloads and queues remote compose revisions.
- `src/components/updater` validates, backs up, and applies compose revisions.
- `src/core` contains settings and the central `UpdateCenter` orchestration.
- `docker/` contains production Docker assets and sample compose files.
- `tests/` contains pytest coverage for API routes and components.

## Dependencies

Dependencies live in `pyproject.toml`. The project currently uses Poetry in
application mode with `package-mode = false`.

Install runtime and test dependencies:

```bash
poetry install --with test --no-root
```

Run tests:

```bash
make test
```

Run compile checks:

```bash
make compile
```

## Local Docker Run

Prepare the local environment:

```bash
make prebuild
```

This creates:

- `docker/.env`
- `.local-state`
- `.local-state/backups`
- `.local-stack`

Edit `docker/.env` and set at least:

```env
GITLAB_TOKEN=...
GITLAB_PROJECT_PATH=group/project
GITLAB_COMPOSE_FILE_PATH=path/to/docker-compose.yml
GITLAB_REF=main
```

Start Update Center:

```bash
make up
```

Follow logs:

```bash
make logs
```

Stop it:

```bash
make down
```

## Local Uvicorn Run

When running without Docker, make sure the Python process can access Docker if
you intend to apply updates.

```bash
make run
```

The app is available at:

```text
http://localhost:9876
```

## Startup Behavior

On FastAPI startup, the app tries to:

1. create the `UpdateCenter`;
2. run one initial poll against GitLab;
3. queue the first/new compose revision;
4. start the background watcher.

If startup polling/watch fails, the watcher is stopped and the error is recorded
in status output.

## Update Jobs

`POST /api/update` returns immediately with a job id. The update continues in an
async background task.

Useful endpoints:

- `GET /api/update/jobs/{job_id}`
- `GET /api/update/jobs/{job_id}/logs`
- `WS /api/update/jobs/{job_id}/logs/ws`

This prevents long Docker operations from tying up the HTTP request and makes
the command output inspectable.

## Compose Project Names

Use `STACK_PROJECT_NAME` for the managed compose stack.

Avoid using `COMPOSE_PROJECT_NAME` for the managed stack. Docker Compose also
uses that variable when starting Update Center itself, so it can accidentally
make the updater target the Update Center container.

## VS Code Dev Container

The dev container config lives in `.devcontainer/`.

Before opening:

```bash
make prebuild
```

Then use **Dev Containers: Reopen in Container**.

The dev container mounts:

- the repository into `/workspaces/update-center`
- `/var/run/docker.sock`
- local state and stack folders

Inside the dev container:

```bash
make test
make run
```

## Test Compose Stack

`docker/test-stack.compose.yml` is a tiny nginx stack intended for GitLab test
projects. It has one service, one named volume, a healthcheck, and a visible
version string that can be edited to test update detection.
