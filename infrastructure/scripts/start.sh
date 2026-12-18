#!/usr/bin/env bash
# Independent MIT — start backend and frontend for local use.
# Logs: /tmp/imit-backend.log and /tmp/imit-frontend.log
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

BACKEND_PORT="${IMIT_BACKEND_PORT:-8001}"
FRONTEND_PORT="${IMIT_FRONTEND_PORT:-5173}"
BACKEND_HOST="127.0.0.1"
BACKEND_URL="http://${BACKEND_HOST}:${BACKEND_PORT}"
BACKEND_LOG="${IMIT_BACKEND_LOG:-/tmp/imit-backend.log}"
FRONTEND_LOG="${IMIT_FRONTEND_LOG:-/tmp/imit-frontend.log}"

fail() { printf 'ERROR: %s\n' "$1" >&2; exit 1; }

[ -x backend/.venv/bin/python ] || fail "Backend environment missing. Run: bash infrastructure/scripts/setup.sh"
[ -d frontend/node_modules ] || fail "Frontend packages missing. Run: bash infrastructure/scripts/setup.sh"
command -v npm >/dev/null 2>&1 || fail "npm not found."

port_busy() {
  # returns 0 if something is listening on 127.0.0.1:$1
  (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null && { exec 3>&- 3<&-; return 0; } || return 1
}

if port_busy "$BACKEND_PORT"; then
  echo "Backend port $BACKEND_PORT is already in use."
  echo "Stop the other program, or start with another port: IMIT_BACKEND_PORT=8011 bash infrastructure/scripts/start.sh"
  echo "(If you change the backend port, also set BACKEND_URL when starting the frontend; see frontend/vite.config.ts.)"
  exit 1
fi
if port_busy "$FRONTEND_PORT"; then
  echo "Frontend port $FRONTEND_PORT is already in use."
  echo "Stop the other program, or start with another port: IMIT_FRONTEND_PORT=5180 bash infrastructure/scripts/start.sh"
  exit 1
fi

cleanup() {
  echo
  echo "Stopping servers..."
  [ -n "${BACKEND_PID:-}" ] && kill "$BACKEND_PID" 2>/dev/null || true
  [ -n "${FRONTEND_PID:-}" ] && kill "$FRONTEND_PID" 2>/dev/null || true
  wait 2>/dev/null || true
}
trap cleanup INT TERM EXIT

echo "Starting backend on ${BACKEND_URL} (log: ${BACKEND_LOG})"
"$ROOT/backend/.venv/bin/python" "$ROOT/backend/manage.py" runserver "${BACKEND_HOST}:${BACKEND_PORT}" --noreload >"$BACKEND_LOG" 2>&1 &
BACKEND_PID=$!

# Wait for backend health
for _ in $(seq 1 30); do
  if curl -fsS "${BACKEND_URL}/api/health/" >/dev/null 2>&1; then break; fi
  sleep 0.5
done
if ! curl -fsS "${BACKEND_URL}/api/health/" >/dev/null 2>&1; then
  echo "Backend did not start. Last log lines:"
  tail -20 "$BACKEND_LOG" || true
  exit 1
fi

echo "Starting frontend on http://127.0.0.1:${FRONTEND_PORT} (log: ${FRONTEND_LOG})"
(cd "$ROOT/frontend" && BACKEND_URL="$BACKEND_URL" npm run dev -- --port "$FRONTEND_PORT" >"$FRONTEND_LOG" 2>&1) &
FRONTEND_PID=$!

for _ in $(seq 1 40); do
  if curl -fsS "http://127.0.0.1:${FRONTEND_PORT}/" >/dev/null 2>&1; then break; fi
  sleep 0.5
done
if ! curl -fsS "http://127.0.0.1:${FRONTEND_PORT}/" >/dev/null 2>&1; then
  echo "Frontend did not start. Last log lines:"
  tail -20 "$FRONTEND_LOG" || true
  exit 1
fi

echo
echo "Independent MIT is running:"
echo "  Interface : http://127.0.0.1:${FRONTEND_PORT}"
echo "  API       : ${BACKEND_URL}/api/"
echo "  Admin     : ${BACKEND_URL}/admin/"
echo
echo "Sign in: student / StudentPass123!   faculty / FacultyPass123!   admin / AdminPass123!"
echo "Press Ctrl+C to stop both servers."

wait "$BACKEND_PID" "$FRONTEND_PID"
