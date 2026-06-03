PYTHON ?= python
POETRY ?= poetry
APP ?= src.main:app
HOST ?= 0.0.0.0
PORT ?= 9876
COMPOSE ?= docker compose
PROD_COMPOSE_FILE ?= docker/docker-compose.yml
DEV_COMPOSE_FILE ?= .devcontainer/docker-compose.yml
PROD_ENV_FILE ?= docker/.env
DEVCONTAINER_ENV_FILE ?= .devcontainer/.env
PROD_IMAGE ?= compose-puller-update-center
DEV_IMAGE ?= compose-puller-update-center-dev
LOCAL_STATE_DIR ?= $(CURDIR)/.local-state
LOCAL_STACK_DIR ?= $(CURDIR)/.local-stack

.PHONY: help prebuild devcontainer-prebuild devcontainer-prebuildm install install-test test compile run build build-prod build-dev up down logs dev-up dev-down dev-logs clean clear

help:
	@printf "%s\n" "Common commands:"
	@printf "%s\n" "  make prebuild      Prepare docker/.env and local state/stack dirs"
	@printf "%s\n" "  make devcontainer-prebuildm  Prepare .devcontainer/.env and dev dirs"
	@printf "%s\n" "  make install       Install runtime dependencies from pyproject.toml"
	@printf "%s\n" "  make install-test  Install runtime + test dependencies"
	@printf "%s\n" "  make test          Run pytest"
	@printf "%s\n" "  make compile       Compile-check src and tests"
	@printf "%s\n" "  make run           Run API locally with uvicorn"
	@printf "%s\n" "  make build-prod    Build production image"
	@printf "%s\n" "  make build-dev     Build devcontainer image"
	@printf "%s\n" "  make up/down/logs  Manage production compose stack"
	@printf "%s\n" "  make dev-up/dev-down/dev-logs  Manage dev compose stack"
	@printf "%s\n" "  make clear         Remove Python cache files"

prebuild:
	@mkdir -p "$(LOCAL_STATE_DIR)" "$(LOCAL_STATE_DIR)/backups" "$(LOCAL_STACK_DIR)"
	@if [ ! -f "$(PROD_ENV_FILE)" ]; then \
		cp .env.example "$(PROD_ENV_FILE)"; \
		sed -i "s#^STATE_DIR=.*#STATE_DIR=$(LOCAL_STATE_DIR)#" "$(PROD_ENV_FILE)"; \
		sed -i "s#^BACKUP_DIR=.*#BACKUP_DIR=$(LOCAL_STATE_DIR)/backups#" "$(PROD_ENV_FILE)"; \
		sed -i "s#^STACK_WORKDIR=.*#STACK_WORKDIR=$(LOCAL_STACK_DIR)#" "$(PROD_ENV_FILE)"; \
		printf "%s\n" "Created $(PROD_ENV_FILE) from .env.example"; \
		printf "%s\n" "Edit $(PROD_ENV_FILE) and set GITLAB_TOKEN/GITLAB_PROJECT_PATH before using the poller."; \
	else \
		printf "%s\n" "$(PROD_ENV_FILE) already exists; leaving it unchanged."; \
	fi
	@sed -i "/^COMPOSE_PROJECT_NAME=/d" "$(PROD_ENV_FILE)"
	@if ! grep -q "^STACK_PROJECT_NAME=" "$(PROD_ENV_FILE)"; then \
		printf "%s\n" "STACK_PROJECT_NAME=managed_stack" >> "$(PROD_ENV_FILE)"; \
	fi

devcontainer-prebuild:
	@mkdir -p "$(LOCAL_STATE_DIR)" "$(LOCAL_STATE_DIR)/backups" "$(LOCAL_STACK_DIR)" ".devcontainer"
	@if [ ! -f "$(DEVCONTAINER_ENV_FILE)" ]; then \
		cp .env.example "$(DEVCONTAINER_ENV_FILE)"; \
		printf "%s\n" "Created $(DEVCONTAINER_ENV_FILE) from .env.example"; \
		printf "%s\n" "Edit $(DEVCONTAINER_ENV_FILE) and set GITLAB_TOKEN/GITLAB_PROJECT_PATH before using the poller."; \
	else \
		printf "%s\n" "$(DEVCONTAINER_ENV_FILE) already exists; leaving it unchanged."; \
	fi
	@sed -i "/^COMPOSE_PROJECT_NAME=/d" "$(DEVCONTAINER_ENV_FILE)"
	@if ! grep -q "^STACK_PROJECT_NAME=" "$(DEVCONTAINER_ENV_FILE)"; then \
		printf "%s\n" "STACK_PROJECT_NAME=managed_stack" >> "$(DEVCONTAINER_ENV_FILE)"; \
	fi

devcontainer-prebuildm: devcontainer-prebuild

install:
	$(POETRY) install --only main --no-root

install-test:
	$(POETRY) install --with test --no-root

test:
	$(POETRY) run pytest

compile:
	$(POETRY) run $(PYTHON) -m compileall src tests

run:
	$(POETRY) run uvicorn $(APP) --host $(HOST) --port $(PORT) --reload

build: build-prod

build-prod:
	docker build -f docker/Dockerfile -t $(PROD_IMAGE) .

build-dev: devcontainer-prebuildm
	$(COMPOSE) -f $(DEV_COMPOSE_FILE) build

up: prebuild
	$(COMPOSE) -f $(PROD_COMPOSE_FILE) up -d --build

down:
	$(COMPOSE) -f $(PROD_COMPOSE_FILE) down

logs:
	$(COMPOSE) -f $(PROD_COMPOSE_FILE) logs -f

dev-up: devcontainer-prebuildm
	$(COMPOSE) -f $(DEV_COMPOSE_FILE) up -d --build

dev-down:
	$(COMPOSE) -f $(DEV_COMPOSE_FILE) down

dev-logs:
	$(COMPOSE) -f $(DEV_COMPOSE_FILE) logs -f

clean:
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	rm -rf .pytest_cache

clear: clean
