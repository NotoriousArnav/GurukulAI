#!/usr/bin/env bash
# ============================================================================
# GurukulAI — one-command dev startup
#
#   ./start.sh                  # backend (api :8000, planner :8001) + frontend :5173
#   ./start.sh --backend-only   # api + planner only
#   ./start.sh --frontend-only  # frontend only
#   ./start.sh --no-install     # skip dependency sync (uv sync / npm install)
#   SKIP_INSTALL=1 ./start.sh   # same as --no-install
#
# All configuration lives in .env at the repo root (template: .env.example).
# Press Ctrl+C once to stop every service.
# ============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

API_DIR="backend/services/api"
PLANNER_DIR="backend/services/planner"
FRONTEND_DIR="frontend"

usage() {
  cat <<'EOF'
GurukulAI — one-command dev startup

  ./start.sh                  # backend (api :8000, planner :8001) + frontend :5173
  ./start.sh --backend-only   # api + planner only
  ./start.sh --frontend-only  # frontend only
  ./start.sh --no-install     # skip dependency sync (uv sync / npm install)
  SKIP_INSTALL=1 ./start.sh   # same as --no-install

All configuration lives in .env at the repo root (template: .env.example).
Press Ctrl+C once to stop every service.
EOF
}

# --- Flags -------------------------------------------------------------------
BACKEND_ONLY=0
FRONTEND_ONLY=0
SKIP_INSTALL="${SKIP_INSTALL:-0}"
for arg in "$@"; do
  case "$arg" in
    --backend-only)  BACKEND_ONLY=1 ;;
    --frontend-only) FRONTEND_ONLY=1 ;;
    --no-install)    SKIP_INSTALL=1 ;;
    -h|--help)       usage; exit 0 ;;
    *) echo "Unknown flag: $arg (try --help)" >&2; exit 1 ;;
  esac
done

# --- Pretty output -------------------------------------------------------------
if [[ -t 1 ]]; then
  C_API=$'\033[36m'        # cyan
  C_PLANNER=$'\033[35m'    # magenta
  C_WEB=$'\033[33m'        # yellow
  C_OK=$'\033[32m'         # green
  C_WARN=$'\033[31m'       # red
  C_NC=$'\033[0m'
else
  C_API=""; C_PLANNER=""; C_WEB=""; C_OK=""; C_WARN=""; C_NC=""
fi

info() { printf '%s==>%s %s\n' "$C_OK" "$C_NC" "$1"; }
warn() { printf '%s[warn]%s %s\n' "$C_WARN" "$C_NC" "$1"; }
die()  { printf '%s[error]%s %s\n' "$C_WARN" "$C_NC" "$1" >&2; exit 1; }

# Prefix every output line of a service with a colored [label].
tagged() {
  local label="$1" color="$2"
  sed -u "s/^/${color}[${label}]${C_NC} /"
}

# --- Environment ----------------------------------------------------------------
if [[ ! -f .env ]]; then
  die ".env not found at the repo root. Create it from the template:
    cp .env.example .env    # then fill in your API keys"
fi
info "Loading environment from .env"
set -a
# shellcheck disable=SC1091
source .env
set +a

# --- Preflight --------------------------------------------------------------------
need() { command -v "$1" >/dev/null 2>&1 || die "'$1' is required but not installed."; }

port_open() {
  (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null
}

check_port() {
  local port="$1" name="$2"
  if port_open "$port"; then
    info "$name is up on :$port"
  else
    warn "$name not reachable on :$port — auth/uploads/doubts/podcasts will fail until it is started"
  fi
}

# Refuse to start a component whose port is already bound (e.g. a stray dev
# server from an earlier session) — otherwise it would crash-loop and tear
# everything down via `wait -n`.
ensure_port_free() {
  local port="$1" name="$2"
  if port_open "$port"; then
    die "$name port $port is already in use — stop the existing process first
  (hint: fuser -k $port/tcp, or run ./start.sh --backend-only / --frontend-only)"
  fi
}

if [[ $FRONTEND_ONLY -eq 0 ]]; then
  need uv
  check_port 5432  "Postgres"
  check_port 27017 "MongoDB"
  check_port 9000  "RustFS (S3)"
  command -v ffmpeg >/dev/null 2>&1 || warn "ffmpeg not found on PATH — podcast generation will fail"
fi
if [[ $BACKEND_ONLY -eq 0 ]]; then
  need npm
fi

# --- Dependencies ------------------------------------------------------------------
if [[ $SKIP_INSTALL != 1 ]]; then
  if [[ $FRONTEND_ONLY -eq 0 ]]; then
    info "Syncing Python dependencies (uv sync)"
    (cd "$API_DIR" && uv sync --quiet)
    (cd "$PLANNER_DIR" && uv sync --quiet)
  fi
  if [[ $BACKEND_ONLY -eq 0 ]] && [[ ! -d "$FRONTEND_DIR/node_modules" ]]; then
    info "Installing frontend dependencies (npm install)"
    (cd "$FRONTEND_DIR" && npm install --no-fund --no-audit)
  fi
else
  info "SKIP_INSTALL=1 — skipping dependency sync"
fi

# --- Launch --------------------------------------------------------------------------
PIDS=()

cleanup() {
  trap - EXIT INT TERM
  if [[ ${#PIDS[@]} -gt 0 ]]; then
    printf '\n%s==>%s Stopping services...\n' "$C_OK" "$C_NC"
    local pid
    for pid in "${PIDS[@]}"; do kill "$pid" 2>/dev/null || true; done
    for pid in "${PIDS[@]}"; do wait "$pid" 2>/dev/null || true; done
  fi
}
trap cleanup EXIT INT TERM

start_api() {
  info "Starting API gateway on http://localhost:8000"
  (
    cd "$API_DIR"
    export APP_NAME="GurukulAI API" API_PREFIX="/api" CORS_ORIGINS="${CORS_ORIGINS}"
    # Absolute venv path: $API_DIR is relative and cwd changes inside this subshell.
    exec "$ROOT_DIR/$API_DIR/.venv/bin/uvicorn" app.main:app --reload --host 0.0.0.0 --port 8000
  ) > >(tagged "api" "$C_API") 2>&1 &
  PIDS+=("$!")
}

start_planner() {
  info "Starting Planner service on http://localhost:8001"
  (
    cd "$PLANNER_DIR"
    export APP_NAME="GurukulAI Planner Service" API_PREFIX="/api/v1"
    export CORS_ORIGINS="${CORS_ORIGINS},http://localhost:8000"
    exec "$ROOT_DIR/$PLANNER_DIR/.venv/bin/uvicorn" app.main:app --reload --host 0.0.0.0 --port 8001
  ) > >(tagged "planner" "$C_PLANNER") 2>&1 &
  PIDS+=("$!")
}

start_frontend() {
  info "Starting frontend on http://localhost:5173"
  (
    cd "$FRONTEND_DIR"
    exec ./node_modules/.bin/vite dev
  ) > >(tagged "web" "$C_WEB") 2>&1 &
  PIDS+=("$!")
}

if [[ $FRONTEND_ONLY -eq 0 ]]; then
  [[ -x "$API_DIR/.venv/bin/uvicorn" ]] || die "API venv missing. Run ./start.sh without --no-install first."
  [[ -x "$PLANNER_DIR/.venv/bin/uvicorn" ]] || die "Planner venv missing. Run ./start.sh without --no-install first."
  ensure_port_free 8000 "API gateway"
  ensure_port_free 8001 "Planner service"
  start_api
  start_planner
fi
if [[ $BACKEND_ONLY -eq 0 ]]; then
  [[ -x "$FRONTEND_DIR/node_modules/.bin/vite" ]] || die "Frontend not installed. Run ./start.sh without --no-install first."
  ensure_port_free 5173 "Frontend"
  start_frontend
fi

printf '\n'
info "GurukulAI is running — press Ctrl+C to stop everything"
if [[ $FRONTEND_ONLY -eq 0 ]]; then
  printf '  • API gateway : %shttp://localhost:8000%s  (docs: /docs, GraphQL IDE: /api/graphql)\n' "$C_API" "$C_NC"
  printf '  • Planner     : %shttp://localhost:8001%s\n' "$C_PLANNER" "$C_NC"
fi
if [[ $BACKEND_ONLY -eq 0 ]]; then
  printf '  • Frontend    : %shttp://localhost:5173%s\n' "$C_WEB" "$C_NC"
fi
printf '\n'

# Block until any service exits, then tear down the rest via the EXIT trap.
wait -n || true
warn "A service exited — shutting down the rest"
