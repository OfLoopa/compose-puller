#!/usr/bin/env bash
set -Eeuo pipefail

APP_DIR="${APP_DIR:-/opt/update-center}"
ENV_FILE="${ENV_FILE:-${APP_DIR}/.env}"

cd "${APP_DIR}"

if [[ ! -f "${ENV_FILE}" ]]; then
  echo "Missing env file: ${ENV_FILE}" >&2
  echo "Copy .env.example to .env and edit values." >&2
  exit 1
fi

set -a
# shellcheck disable=SC1090
source "${ENV_FILE}"
set +a

STATE_DIR="${STATE_DIR:-/var/lib/update-center}"
BACKUP_DIR="${BACKUP_DIR:-${STATE_DIR}/backups}"
STACK_WORKDIR="${STACK_WORKDIR:-/srv/machine-stack}"

mkdir -p "${STATE_DIR}" "${BACKUP_DIR}" "${STACK_WORKDIR}"

if [[ ! -S /var/run/docker.sock ]]; then
  echo "Docker socket not found at /var/run/docker.sock" >&2
  exit 1
fi

if docker compose version >/dev/null 2>&1; then
  COMPOSE_CMD=(docker compose)
elif command -v docker-compose >/dev/null 2>&1; then
  COMPOSE_CMD=(docker-compose)
else
  echo "Neither 'docker compose' nor 'docker-compose' found." >&2
  exit 1
fi

"${COMPOSE_CMD[@]}" --env-file "${ENV_FILE}" -f "${APP_DIR}/docker/docker-compose.yml" up -d --build
