#!/usr/bin/env bash
#
# Civic Nexus developer helper.
#
# The Makefile is the primary interface (`make up`, `make test`, ...). This script
# carries the same commands for hosts without GNU make - this Windows/Git Bash
# machine has none - and it reproduces the GitHub workflow locally, because the
# workflow has never run against a remote yet:
#
#   bash scripts/dev.sh ci
#
# Usage: bash scripts/dev.sh <command>    (see `bash scripts/dev.sh help`)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

ENV_FILE="${ENV_FILE:-.env}"
COMPOSE=(docker compose)
PORTS_BUSY=0

# Host ports published by docker-compose.yml: variable name and compose default.
COMPOSE_PORTS="POSTGRES_PORT:5432 REDIS_PORT:6379 MINIO_PORT:9000 MINIO_CONSOLE_PORT:9001 API_PORT:8000 AI_PORT:8100 ADMIN_PORT:5173"

die() {
  printf 'error: %s\n' "$*" >&2
  exit 1
}

say() {
  printf '\n==> %s\n' "$*"
}

# ---------------------------------------------------------------------------
# Tool and environment discovery
# ---------------------------------------------------------------------------
find_python() {
  local candidate
  # `command -v` alone is not enough: Git Bash resolves python3 to the Windows
  # Store stub, which exits without running anything. Prove it works first.
  for candidate in python3 python; do
    if command -v "$candidate" >/dev/null 2>&1 \
      && "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; then
      command -v "$candidate"
      return 0
    fi
  done
  return 1
}

find_flutter() {
  if command -v flutter >/dev/null 2>&1; then
    command -v flutter
    return 0
  fi
  local candidate
  for candidate in "$ROOT/tools/flutter/bin/flutter" "$ROOT/.tools/flutter/bin/flutter"; do
    if [ -x "$candidate" ]; then
      printf '%s\n' "$candidate"
      return 0
    fi
  done
  return 1
}

venv_python() {
  local service="$1"
  if [ -x "$ROOT/$service/.venv/Scripts/python.exe" ]; then
    printf '%s\n' "$ROOT/$service/.venv/Scripts/python.exe"
  elif [ -x "$ROOT/$service/.venv/bin/python" ]; then
    printf '%s\n' "$ROOT/$service/.venv/bin/python"
  else
    return 1
  fi
}

require_compose() {
  command -v docker >/dev/null 2>&1 || die "docker is not installed: https://docs.docker.com/get-docker/"
  docker compose version >/dev/null 2>&1 || die "docker compose v2 is required (docker compose version failed)"
}

require_flutter() {
  find_flutter || die "flutter is not installed; unpack a Flutter 3.32+ SDK in .tools/flutter or put it on PATH"
}

require_service_python() {
  local service="$1"
  venv_python "$service" || die "no virtualenv for $service; run: bash scripts/dev.sh setup-${service#services/}"
}

env_value() {
  local key="$1" fallback="$2" value=""
  if [ -f "$ENV_FILE" ]; then
    value="$(grep -E "^${key}=" "$ENV_FILE" 2>/dev/null | tail -n 1 | cut -d= -f2- || true)"
  fi
  printf '%s\n' "${value:-$fallback}"
}

port_in_use() {
  "$PYTHON_BIN" - "$1" <<'PY'
import socket
import sys

sock = socket.socket()
sock.settimeout(0.5)
try:
    sock.connect(("127.0.0.1", int(sys.argv[1])))
except OSError:
    sys.exit(1)
finally:
    sock.close()
sys.exit(0)
PY
}

list_ports() {
  local entry key default port state
  PORTS_BUSY=0
  for entry in $COMPOSE_PORTS; do
    key="${entry%%:*}"
    default="${entry##*:}"
    port="$(env_value "$key" "$default")"
    if port_in_use "$port"; then
      state="in use"
      PORTS_BUSY=1
    else
      state="free"
    fi
    printf '  %-20s %-6s %s\n' "$key" "$port" "$state"
  done
}

PYTHON_BIN="$(find_python)" || die "python 3 is required (3.12+ for the services)"

# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------
cmd_help() {
  cat <<'EOF'
Civic Nexus dev helper - the same commands as the Makefile.

  doctor              check local tools and the compose host ports
  ports               show which compose host ports are already taken
  env                 create .env from .env.example when missing
  up | down | stop    start / remove / stop the dev stack
  logs | ps           follow logs / container status
  health              wait for the api and ai-service /health endpoints
  setup               both virtualenvs, npm ci, flutter pub get + gen-l10n
  test | lint         every suite / every linter
  migrate             alembic upgrade head in a one-off api container
  wards               load ward boundaries from infra/data/davanagere_wards.geojson
  pois                load schools/hospitals/markets from infra/data/davanagere_pois.geojson
  staff "--args"      create a staff account (scripts/create_staff.py)
  migration "text"    autogenerate a migration
  gen-l10n            regenerate Flutter localisations
  mobile-platform     generate the Android/iOS shells
  ci                  run every GitHub workflow step locally
EOF
}

cmd_doctor() {
  local failures=0 path
  printf 'Local tools\n'
  if path="$(command -v docker 2>/dev/null)"; then
    printf '  ok      %-10s %s\n' docker "$path"
  else
    printf '  MISSING %-10s %s\n' docker "install Docker Desktop or the Docker engine"
    failures=$((failures + 1))
  fi
  if docker compose version >/dev/null 2>&1; then
    printf '  ok      %-10s %s\n' compose "$(docker compose version --short 2>/dev/null || echo v2)"
  else
    printf '  MISSING %-10s %s\n' compose "docker compose v2 is required"
    failures=$((failures + 1))
  fi
  printf '  ok      %-10s %s\n' python "$PYTHON_BIN"
  if path="$(command -v node 2>/dev/null)"; then
    printf '  ok      %-10s %s\n' node "$path"
  else
    printf '  MISSING %-10s %s\n' node "install Node 20+"
    failures=$((failures + 1))
  fi
  if path="$(find_flutter 2>/dev/null)"; then
    printf '  ok      %-10s %s\n' flutter "$path"
  else
    printf '  --      %-10s %s\n' flutter "optional here; needed by test-mobile/lint-mobile"
  fi
  if path="$(command -v make 2>/dev/null)"; then
    printf '  ok      %-10s %s\n' make "$path"
  else
    printf '  --      %-10s %s\n' make "optional; this script replaces it"
  fi
  printf '\nHost ports (%s, compose defaults when unset)\n' "$ENV_FILE"
  list_ports
  if [ "$PORTS_BUSY" -ne 0 ]; then
    printf '\n"in use" is either this stack already running or another project holding the\nport. Change it in %s (for example POSTGRES_PORT=5433) and restart.\n' "$ENV_FILE"
  fi
  if [ "$failures" -ne 0 ]; then
    printf '\n%d required tool(s) missing.\n' "$failures"
    return 1
  fi
  printf '\nAll required tools are present.\n'
}

cmd_ports() {
  printf 'Host ports (%s, compose defaults when unset)\n' "$ENV_FILE"
  list_ports
  if [ "$PORTS_BUSY" -ne 0 ]; then
    printf '\n"in use" is either this stack already running or another project holding the\nport. Change it in %s (for example POSTGRES_PORT=5433) and restart.\n' "$ENV_FILE"
  fi
}

cmd_env() {
  if [ -f "$ENV_FILE" ]; then
    printf '%s already exists\n' "$ENV_FILE"
  else
    cp .env.example "$ENV_FILE"
    printf 'created %s from .env.example\n' "$ENV_FILE"
  fi
}

cmd_up() {
  require_compose
  cmd_env
  "${COMPOSE[@]}" up -d --build
  cmd_health
}

cmd_health() {
  local api_port ai_port url ok i
  api_port="$(env_value API_PORT 8000)"
  ai_port="$(env_value AI_PORT 8100)"
  for url in "http://localhost:$api_port/health" "http://localhost:$ai_port/health"; do
    printf 'waiting for %s ' "$url"
    ok=0
    i=0
    while [ "$i" -lt 60 ]; do
      if HEALTH_URL="$url" "$PYTHON_BIN" -c "import os, urllib.request; urllib.request.urlopen(os.environ['HEALTH_URL'], timeout=3)" >/dev/null 2>&1; then
        ok=1
        echo " ok"
        break
      fi
      printf '.'
      sleep 2
      i=$((i + 1))
    done
    if [ "$ok" -ne 1 ]; then
      echo " TIMEOUT"
      return 1
    fi
  done
}

cmd_setup_api() {
  local py
  say "api: virtualenv"
  ( cd services/api && "$PYTHON_BIN" -m venv .venv )
  py="$(venv_python services/api)" || die "virtualenv creation failed"
  "$py" -m pip install --upgrade pip
  ( cd services/api && "$py" -m pip install -e ".[dev]" )
}

cmd_setup_ai() {
  local py
  say "ai: virtualenv"
  ( cd services/ai && "$PYTHON_BIN" -m venv .venv )
  py="$(venv_python services/ai)" || die "virtualenv creation failed"
  "$py" -m pip install --upgrade pip
  ( cd services/ai && "$py" -m pip install -e ".[dev]" )
}

cmd_setup_admin() {
  say "admin: npm ci"
  ( cd apps/admin && npm ci )
}

cmd_setup_mobile() {
  local flutter
  flutter="$(require_flutter)"
  say "mobile: flutter pub get + gen-l10n"
  ( cd apps/mobile && "$flutter" pub get && "$flutter" gen-l10n )
}

cmd_setup() {
  cmd_setup_api
  cmd_setup_ai
  cmd_setup_admin
  if find_flutter >/dev/null 2>&1; then
    cmd_setup_mobile
  else
    printf '\nmobile: skipped, no Flutter SDK (see README)\n'
  fi
}

cmd_test_api() {
  local py
  py="$(require_service_python services/api)"
  ( cd services/api && "$py" -m pytest -q )
}

cmd_test_ai() {
  local py
  py="$(require_service_python services/ai)"
  ( cd services/ai && "$py" -m pytest -q )
}

cmd_test_admin() {
  ( cd apps/admin && npm run test )
}

cmd_test_mobile() {
  local flutter
  flutter="$(require_flutter)"
  ( cd apps/mobile && "$flutter" test )
}

cmd_lint_api() {
  local py
  py="$(require_service_python services/api)"
  ( cd services/api && "$py" -m ruff check . && "$py" -m ruff format --check . && "$py" -m mypy )
}

cmd_lint_ai() {
  local py
  py="$(require_service_python services/ai)"
  ( cd services/ai && "$py" -m ruff check . && "$py" -m ruff format --check . && "$py" -m mypy )
}

cmd_lint_admin() {
  ( cd apps/admin && npm run lint && npm run typecheck )
}

cmd_lint_mobile() {
  local flutter
  flutter="$(require_flutter)"
  ( cd apps/mobile && "$flutter" analyze )
}

cmd_migrate() {
  require_compose
  "${COMPOSE[@]}" run --rm api alembic upgrade head
}

cmd_wards() {
  require_compose
  "${COMPOSE[@]}" run --rm api python scripts/load_wards.py "$@"
}

cmd_pois() {
  require_compose
  "${COMPOSE[@]}" run --rm api python scripts/load_pois.py "$@"
}

cmd_staff() {
  require_compose
  "${COMPOSE[@]}" run --rm -i api python scripts/create_staff.py "$@"
}

cmd_migration() {
  local message="${1:-}"
  [ -n "$message" ] || die 'usage: bash scripts/dev.sh migration "description"'
  require_compose
  "${COMPOSE[@]}" run --rm api alembic revision --autogenerate -m "$message"
}

cmd_gen_l10n() {
  local flutter
  flutter="$(require_flutter)"
  ( cd apps/mobile && "$flutter" gen-l10n )
}

cmd_mobile_platform() {
  local flutter
  flutter="$(require_flutter)"
  ( cd apps/mobile && "$flutter" create --platforms=android,ios --org in.civicnexus . )
}

# Mirror of .github/workflows/ci.yml. Every step runs in the same order with the
# same commands, so a green run here means the workflow's steps pass.
cmd_ci() {
  local api ai flutter
  api="$(venv_python services/api)" || die "no api virtualenv; run: bash scripts/dev.sh setup-api"
  ai="$(venv_python services/ai)" || die "no ai virtualenv; run: bash scripts/dev.sh setup-ai"
  require_compose

  say "compose config"
  "${COMPOSE[@]}" config -q

  say "api: ruff check"
  ( cd services/api && "$api" -m ruff check . )
  say "api: ruff format"
  ( cd services/api && "$api" -m ruff format --check . )
  say "api: mypy"
  ( cd services/api && "$api" -m mypy )
  say "api: pytest"
  ( cd services/api && "$api" -m pytest -q )

  say "ai: ruff check"
  ( cd services/ai && "$ai" -m ruff check . )
  say "ai: ruff format"
  ( cd services/ai && "$ai" -m ruff format --check . )
  say "ai: mypy"
  ( cd services/ai && "$ai" -m mypy )
  say "ai: pytest"
  ( cd services/ai && "$ai" -m pytest -q )

  say "admin: npm ci"
  ( cd apps/admin && npm ci )
  say "admin: eslint"
  ( cd apps/admin && npm run lint )
  say "admin: typecheck"
  ( cd apps/admin && npm run typecheck )
  say "admin: vitest"
  ( cd apps/admin && npm run test )
  say "admin: build"
  ( cd apps/admin && npm run build )

  if flutter="$(find_flutter 2>/dev/null)"; then
    say "mobile: flutter pub get"
    ( cd apps/mobile && "$flutter" pub get )
    say "mobile: flutter gen-l10n"
    ( cd apps/mobile && "$flutter" gen-l10n )
    say "mobile: flutter analyze"
    ( cd apps/mobile && "$flutter" analyze )
    say "mobile: flutter test"
    ( cd apps/mobile && "$flutter" test )
  else
    say "mobile: skipped, no Flutter SDK (CI runs this job on Flutter 3.50.1)"
  fi

  say "all CI steps completed locally"
}

# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------
case "${1:-help}" in
  help | -h | --help) cmd_help ;;
  doctor) cmd_doctor ;;
  ports) cmd_ports ;;
  env) cmd_env ;;
  up) cmd_up ;;
  down) require_compose && "${COMPOSE[@]}" down ;;
  stop) require_compose && "${COMPOSE[@]}" stop ;;
  restart) require_compose && "${COMPOSE[@]}" up -d --build --force-recreate ;;
  logs) require_compose && "${COMPOSE[@]}" logs -f --tail=100 ;;
  ps) require_compose && "${COMPOSE[@]}" ps ;;
  health) cmd_health ;;
  setup) cmd_setup ;;
  setup-api) cmd_setup_api ;;
  setup-ai) cmd_setup_ai ;;
  setup-admin) cmd_setup_admin ;;
  setup-mobile) cmd_setup_mobile ;;
  test)
    cmd_test_api
    cmd_test_ai
    cmd_test_admin
    cmd_test_mobile
    ;;
  test-api) cmd_test_api ;;
  test-ai) cmd_test_ai ;;
  test-admin) cmd_test_admin ;;
  test-mobile) cmd_test_mobile ;;
  lint)
    cmd_lint_api
    cmd_lint_ai
    cmd_lint_admin
    cmd_lint_mobile
    ;;
  lint-api) cmd_lint_api ;;
  lint-ai) cmd_lint_ai ;;
  lint-admin) cmd_lint_admin ;;
  lint-mobile) cmd_lint_mobile ;;
  migrate) cmd_migrate ;;
  wards) cmd_wards "${@:2}" ;;
  pois) cmd_pois "${@:2}" ;;
  staff) cmd_staff "${@:2}" ;;
  migration) cmd_migration "${2:-}" ;;
  gen-l10n) cmd_gen_l10n ;;
  mobile-platform) cmd_mobile_platform ;;
  ci) cmd_ci ;;
  *) die "unknown command '${1}'; run: bash scripts/dev.sh help" ;;
esac
