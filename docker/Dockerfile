FROM python:3.12-slim

ARG DOCKER_COMPOSE_VERSION=v2.29.7

RUN set -eux; \
    apt-get update; \
    apt-get install -y --no-install-recommends ca-certificates curl docker-cli; \
    mkdir -p /usr/local/lib/docker/cli-plugins; \
    arch="$(dpkg --print-architecture)"; \
    case "$arch" in \
        amd64) compose_arch="x86_64" ;; \
        arm64) compose_arch="aarch64" ;; \
        armhf) compose_arch="armv7" ;; \
        *) echo "Unsupported architecture: $arch" >&2; exit 1 ;; \
    esac; \
    curl -fsSL \
        "https://github.com/docker/compose/releases/download/${DOCKER_COMPOSE_VERSION}/docker-compose-linux-${compose_arch}" \
        -o /usr/local/lib/docker/cli-plugins/docker-compose; \
    chmod +x /usr/local/lib/docker/cli-plugins/docker-compose; \
    docker compose version; \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml .
RUN pip install --no-cache-dir poetry==1.8.5 \
    && poetry config virtualenvs.create false \
    && poetry install --only main --no-root --no-interaction --no-ansi

COPY src ./src

ENV PYTHONUNBUFFERED=1
ENV UPDATE_CENTER_HOST=0.0.0.0
ENV UPDATE_CENTER_PORT=9876

CMD ["sh", "-c", "uvicorn src.main:app --host ${UPDATE_CENTER_HOST} --port ${UPDATE_CENTER_PORT}"]
