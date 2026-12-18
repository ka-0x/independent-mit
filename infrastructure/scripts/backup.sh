#!/usr/bin/env bash
# Independent MIT — consistent SQLite database + uploaded media backup.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

BACKUP_DIR="${IMIT_BACKUP_DIR:-$ROOT/infrastructure/backups}"
mkdir -p "$BACKUP_DIR"

DB="$ROOT/backend/db.sqlite3"
MEDIA="$ROOT/backend/media"
PYTHON="$ROOT/backend/.venv/bin/python"

if [ ! -f "$DB" ]; then
  echo "ERROR: $DB not found. Nothing to back up." >&2
  exit 1
fi

if [ ! -x "$PYTHON" ]; then
  echo "ERROR: Backend Python environment not found. Run setup.sh first." >&2
  exit 1
fi

if [ -f .env ] && grep -Eq '^[[:space:]]*DATABASE_URL=(postgres|postgresql|mysql)' .env; then
  echo "ERROR: This installation is configured for a non-SQLite database." >&2
  echo "Use infrastructure/scripts/backup_production.sh for the production PostgreSQL stack." >&2
  exit 1
fi

STAMP="$(date -u +%Y%m%d-%H%M%S)"
NAME="imit-backup-${STAMP}.tar.gz"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

mkdir -p "$TMP/payload"

echo "Creating a consistent SQLite database backup..."
"$PYTHON" - "$DB" "$TMP/payload/db.sqlite3" <<'PY'
import sqlite3
import sys

source_path, destination_path = sys.argv[1:3]

with sqlite3.connect(source_path) as source:
    with sqlite3.connect(destination_path) as destination:
        source.backup(destination)
        result = destination.execute("PRAGMA integrity_check").fetchone()[0]
        if result != "ok":
            raise SystemExit(f"SQLite integrity check failed: {result}")
PY

if [ -d "$MEDIA" ]; then
  cp -a "$MEDIA" "$TMP/payload/media"
else
  mkdir -p "$TMP/payload/media"
fi

{
  echo "independent-mit backup"
  echo "created_utc=${STAMP}"
  echo "db_sha256=$(sha256sum "$TMP/payload/db.sqlite3" | awk '{print $1}')"
  echo "media_files=$(find "$TMP/payload/media" -type f | wc -l | tr -d ' ')"
} > "$TMP/manifest.txt"

tar -czf "$BACKUP_DIR/$NAME" -C "$TMP" manifest.txt payload

echo "Backup written: $BACKUP_DIR/$NAME"
echo "Size: $(du -h "$BACKUP_DIR/$NAME" | cut -f1)"
echo "Restore with: bash infrastructure/scripts/restore.sh $BACKUP_DIR/$NAME"
