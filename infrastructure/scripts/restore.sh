#!/usr/bin/env bash
# Independent MIT — restore a backup created by backup.sh.
# Stop the servers before restoring.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ARCHIVE="${1:-}"

if [ -z "$ARCHIVE" ]; then
  echo "Usage: bash infrastructure/scripts/restore.sh <path-to-backup.tar.gz>" >&2
  echo "Available backups:"
  ls -1 "$ROOT/infrastructure/backups"/imit-backup-*.tar.gz 2>/dev/null || echo "  (none)"
  exit 1
fi

[ -f "$ARCHIVE" ] || { echo "ERROR: backup file not found: $ARCHIVE" >&2; exit 1; }

# Refuse while local servers are running
if pgrep -f "manage\\.py runserver 127\\.0\\.0\\.1:800" >/dev/null 2>&1 || pgrep -f "${ROOT}/frontend" >/dev/null 2>&1; then
  echo "ERROR: Independent MIT servers appear to be running. Stop them first: bash infrastructure/scripts/stop.sh" >&2
  exit 1
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
tar -xzf "$ARCHIVE" -C "$TMP"

[ -f "$TMP/payload/db.sqlite3" ] || { echo "ERROR: archive does not contain payload/db.sqlite3" >&2; exit 1; }

if [ -f "$TMP/manifest.txt" ]; then
  echo "Manifest:"
  sed 's/^/  /' "$TMP/manifest.txt"
  EXPECTED="$(grep '^db_sha256=' "$TMP/manifest.txt" | cut -d= -f2 || true)"
  ACTUAL="$(sha256sum "$TMP/payload/db.sqlite3" | awk '{print $1}')"
  if [ -n "$EXPECTED" ] && [ "$EXPECTED" != "$ACTUAL" ]; then
    echo "ERROR: database checksum mismatch. Archive is damaged." >&2
    exit 1
  fi
fi

# Keep the current database as a safety copy
STAMP="$(date -u +%Y%m%d-%H%M%S)"
if [ -f "$ROOT/backend/db.sqlite3" ]; then
  cp "$ROOT/backend/db.sqlite3" "$ROOT/backend/db.sqlite3.before-restore-$STAMP"
  echo "Previous database saved as backend/db.sqlite3.before-restore-$STAMP"
fi
rm -f "$ROOT/backend/db.sqlite3-wal" "$ROOT/backend/db.sqlite3-shm" "$ROOT/backend/db.sqlite3-journal"

cp "$TMP/payload/db.sqlite3" "$ROOT/backend/db.sqlite3"

if [ -d "$TMP/payload/media" ]; then
  if [ -d "$ROOT/backend/media" ]; then
    mv "$ROOT/backend/media" "$ROOT/backend/media.before-restore-$STAMP"
  fi
  cp -a "$TMP/payload/media" "$ROOT/backend/media"
  echo "Media files restored."
fi

echo "Restore complete. Start the servers with: bash infrastructure/scripts/start.sh"
