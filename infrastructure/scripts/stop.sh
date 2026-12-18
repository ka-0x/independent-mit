#!/usr/bin/env bash
# Independent MIT — stop local servers started by start.sh.
set -uo pipefail

stop_matching() {
  local pattern="$1" pids
  pids="$(pgrep -f "$pattern" 2>/dev/null || true)"
  if [ -z "$pids" ]; then
    return 0
  fi
  echo "Stopping: $pattern (pids: $pids)"
  kill $pids 2>/dev/null || true
  sleep 1
  pids="$(pgrep -f "$pattern" 2>/dev/null || true)"
  [ -n "$pids" ] && kill -9 $pids 2>/dev/null || true
}

PORT="${IMIT_BACKEND_PORT:-8001}"
FE_PORT="${IMIT_FRONTEND_PORT:-5173}"

stop_matching "manage\\.py runserver 127\\.0\\.0\\.1:${PORT}"
stop_matching "vite.*--port ${FE_PORT}"

# Also stop a plain `npm run dev` started from this project's frontend folder, if any.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
pids="$(pgrep -f "${ROOT}/frontend" 2>/dev/null || true)"
if [ -n "$pids" ]; then
  echo "Stopping frontend processes: $pids"
  kill $pids 2>/dev/null || true
fi

echo "Stopped (if anything was running)."
