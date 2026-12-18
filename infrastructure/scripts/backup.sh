#!/usr/bin/env bash
# Independent MIT — backup local data (SQLite database + uploaded media).
# For PostgreSQL use pg_dump with your DATABASE_URL instead.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

BACKUP_DIR="${IMIT_BACKUP_DIR:-$ROOT/infrastructure/backups}"
mkdir -p "$BACKUP_DIR"

DB="$ROOT/backend/db.sqlite3"
MEDIA="$ROOT/backend/media"

if [ ! -f "$DB" ]; then
  echo "ERROR: $DB not found. Nothing to back up." >&2
  exit 1
fi

# Warn if DATABASE_URL points somewhere else (PostgreSQL etc.)
if [ -f .env ] && grep -Eq '^DATABASE_URL=(postgres|postgresql|mysql)' .env; then
  echo "WARNING: .env uses a non-SQLite DATABASE_URL. This script backs up SQLite only."
  echo "Use pg_dump for PostgreSQL."
fi

STAMP="$(date -u +%Y%m%d-%H%M%S)"
NAME="imit-backup-${STAMP}.tar.gz"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# Safe copy of SQLite (use the sqlite3 .backup command when available to handle a live database)
mkdir -p "$TMP/payload"
if command -v sqlite3 >/dev/null 2>&1; then
  sqlite3 "$DB" ".backup '$TMP/payload/db.sqlite3'"
else
  cp "$DB" "$TMP/payload/db.sqlite3"
  for ext in -wal -shm -journal; do [ -f "${DB}${ext}" ] && cp "${DB}${ext}" "$TMP/payload/" || true; done
fi
[ -d "$MEDIA" ] && cp -a "$MEDIA" "$TMP/payload/media" || mkdir -p "$TMP/payload/media"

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
