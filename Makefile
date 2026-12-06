# Civic Nexus - developer commands.
# Shell is bash so the same recipes work on Linux, macOS and Git Bash on Windows.
#
# No GNU make on this machine (Windows/Git Bash)? `bash scripts/dev.sh help` runs
# the same commands, and `bash scripts/dev.sh ci` reproduces the GitHub workflow
# locally.
SHELL := /bin/bash

COMPOSE ?= docker compose
ENV_FILE ?= .env
PYTHON ?= python
# Override when Flutter is not on PATH:
#   make lint-mobile FLUTTER=/path/to/flutter
# Prefer an SDK on PATH, then the in-repo one (see README, "Flutter toolchain").
FLUTTER ?= $(shell command -v flutter 2>/dev/null || ([ -x tools/flutter/bin/flutter ] && echo tools/flutter/bin/flutter) || ([ -x .tools/flutter/bin/flutter ] && echo .tools/flutter/bin/flutter))

# Each Python service keeps its own virtualenv; pick the right interpreter per OS.
ifeq ($(OS),Windows_NT)
VENV_PY := .venv/Scripts/python.exe
else
VENV_PY := .venv/bin/python
endif

.PHONY: help doctor ports env up down stop logs ps restart health test test-api test-ai test-admin \
	test-mobile lint lint-api lint-ai lint-admin lint-mobile setup setup-api setup-ai setup-admin \
	setup-mobile migrate migration wards pois staff gen-l10n mobile-platform ci

help: ## List the available commands
	@grep -hE '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

doctor: ## Check the local tools and the host ports the stack needs
	@bash scripts/dev.sh doctor

ports: ## Show which compose host ports are already taken (reads .env)
	@bash scripts/dev.sh ports

ci: ## Run the same checks as the GitHub workflow, locally
	@bash scripts/dev.sh ci

# ---------------------------------------------------------------------------
# Dev stack
# ---------------------------------------------------------------------------
env: ## Create .env from .env.example when it does not exist yet
	@test -f $(ENV_FILE) || (cp .env.example $(ENV_FILE) && echo "created $(ENV_FILE) from .env.example")

up: env ## Build and start postgres, redis, minio, api, ai-service and admin
	$(COMPOSE) up -d --build
	@$(MAKE) --no-print-directory health

down: ## Stop and remove the stack (named volumes are kept)
	$(COMPOSE) down

stop: ## Stop running containers without removing them
	$(COMPOSE) stop

logs: ## Follow logs from every service
	$(COMPOSE) logs -f --tail=100

ps: ## Show container status
	$(COMPOSE) ps

restart: ## Recreate every container with the current code and env
	$(COMPOSE) up -d --build --force-recreate

# Uses the published ports from .env, python (already required for the services)
# and a plain bash loop: no curl, no seq.
health: ## Wait until the api and ai-service /health endpoints answer
	@set -e; \
	api_port=$$(grep -E '^API_PORT=' $(ENV_FILE) 2>/dev/null | tail -n 1 | cut -d= -f2- || true); \
	ai_port=$$(grep -E '^AI_PORT=' $(ENV_FILE) 2>/dev/null | tail -n 1 | cut -d= -f2- || true); \
	for url in "http://localhost:$${api_port:-8000}/health" "http://localhost:$${ai_port:-8100}/health"; do \
		printf "waiting for %s " "$$url"; \
		ok=0; i=0; \
		while [ "$$i" -lt 60 ]; do \
			if HEALTH_URL="$$url" $(PYTHON) -c "import os, urllib.request; urllib.request.urlopen(os.environ['HEALTH_URL'], timeout=3)" >/dev/null 2>&1; then \
				ok=1; echo " ok"; break; \
			fi; \
			printf "."; sleep 2; i=$$((i + 1)); \
		done; \
		if [ "$$ok" -ne 1 ]; then echo " TIMEOUT"; exit 1; fi; \
	done

# ---------------------------------------------------------------------------
# Local toolchains (tests run natively; the stack runs in Docker)
# ---------------------------------------------------------------------------
setup: setup-api setup-ai setup-admin setup-mobile ## Install every local toolchain

setup-api: ## Create the API virtualenv
	cd services/api && $(PYTHON) -m venv .venv
	cd services/api && $(VENV_PY) -m pip install --upgrade pip
	cd services/api && $(VENV_PY) -m pip install -e ".[dev]"

setup-ai: ## Create the AI service virtualenv
	cd services/ai && $(PYTHON) -m venv .venv
	cd services/ai && $(VENV_PY) -m pip install --upgrade pip
	cd services/ai && $(VENV_PY) -m pip install -e ".[dev]"

setup-admin: ## Install admin dependencies from the lockfile
	cd apps/admin && npm ci

setup-mobile: ## Fetch Flutter packages and generate localisations
	@command -v $(FLUTTER) >/dev/null 2>&1 || (echo "flutter not found on PATH or in tools/flutter; run with FLUTTER=/path/to/flutter" && exit 1)
	cd apps/mobile && $(FLUTTER) pub get
	cd apps/mobile && $(FLUTTER) gen-l10n

mobile-platform: ## Generate the Android/iOS native shells (needs the Flutter SDK)
	@command -v $(FLUTTER) >/dev/null 2>&1 || (echo "flutter not found on PATH or in tools/flutter; run with FLUTTER=/path/to/flutter" && exit 1)
	cd apps/mobile && $(FLUTTER) create --platforms=android,ios --org in.civicnexus .

gen-l10n: ## Regenerate Flutter localisation classes from the ARB files
	@command -v $(FLUTTER) >/dev/null 2>&1 || (echo "flutter not found on PATH or in tools/flutter; run with FLUTTER=/path/to/flutter" && exit 1)
	cd apps/mobile && $(FLUTTER) gen-l10n

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------
migrate: ## Apply all migrations inside a one-off api container
	$(COMPOSE) run --rm api alembic upgrade head

wards: ## Load ward boundaries from infra/data/davanagere_wards.geojson
	$(COMPOSE) run --rm api python scripts/load_wards.py

pois: ## Load schools/hospitals/markets from infra/data/davanagere_pois.geojson
	$(COMPOSE) run --rm api python scripts/load_pois.py

staff: ## Create a staff account: make staff m="--email x --role super_admin --password-stdin"
	@test -n "$(m)" || (echo 'usage: make staff m="--email x@y --role super_admin --password-stdin"' && exit 1)
	$(COMPOSE) run --rm api python scripts/create_staff.py $(m)

migration: ## Create a migration: make migration m="add events table"
	@test -n "$(m)" || (echo 'usage: make migration m="description"' && exit 1)
	$(COMPOSE) run --rm api alembic revision --autogenerate -m "$(m)"

# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------
test: test-api test-ai test-admin test-mobile ## Run every test suite

test-api: ## pytest for services/api
	@test -x services/api/$(VENV_PY) || (echo "run 'make setup-api' first" && exit 1)
	cd services/api && $(VENV_PY) -m pytest -q

test-ai: ## pytest for services/ai
	@test -x services/ai/$(VENV_PY) || (echo "run 'make setup-ai' first" && exit 1)
	cd services/ai && $(VENV_PY) -m pytest -q

test-admin: ## Vitest for apps/admin
	cd apps/admin && npm run test

test-mobile: ## flutter test for apps/mobile
	@command -v $(FLUTTER) >/dev/null 2>&1 || (echo "flutter not found on PATH or in tools/flutter; run with FLUTTER=/path/to/flutter" && exit 1)
	cd apps/mobile && $(FLUTTER) test

# ---------------------------------------------------------------------------
# Lint / typecheck
# ---------------------------------------------------------------------------
lint: lint-api lint-ai lint-admin lint-mobile ## Lint every app

lint-api: ## ruff + mypy for services/api
	@test -x services/api/$(VENV_PY) || (echo "run 'make setup-api' first" && exit 1)
	cd services/api && $(VENV_PY) -m ruff check . && $(VENV_PY) -m ruff format --check . && $(VENV_PY) -m mypy

lint-ai: ## ruff + mypy for services/ai
	@test -x services/ai/$(VENV_PY) || (echo "run 'make setup-ai' first" && exit 1)
	cd services/ai && $(VENV_PY) -m ruff check . && $(VENV_PY) -m ruff format --check . && $(VENV_PY) -m mypy

lint-admin: ## eslint + tsc for apps/admin
	cd apps/admin && npm run lint && npm run typecheck

lint-mobile: ## flutter analyze for apps/mobile
	@command -v $(FLUTTER) >/dev/null 2>&1 || (echo "flutter not found on PATH or in tools/flutter; run with FLUTTER=/path/to/flutter" && exit 1)
	cd apps/mobile && $(FLUTTER) analyze
