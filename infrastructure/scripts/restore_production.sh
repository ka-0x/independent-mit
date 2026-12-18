#!/usr/bin/env bash
# Independent MIT — production restore from a backup_production.sh archive.
#
# Restores the PostgreSQL database into the EXISTING production database and
# replaces the files in the EXISTING imit_media volume. It does NOT remove or
# recreate Docker volumes or containers.
#
# Requirements:
#   - The backend service must be stopped first (to avoid writes during restore):
#       docker compose --env-file .env.production -f compose.production.yaml stop backend
#   - The db service must be running.
#
# Usage:
#   bash infrastructure/scripts/restore_production.sh infrastructure/backups/production/imit-prod-<stamp>.tar.gz
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ENV_FILE="${IMIT_ENV_FILE:-$ROOT/.env.production}"
COMPOSE_FILE="$ROOT/compose.production.yaml"
ARCHIVE="${1:-}"

[ -n "$ARCHIVE" ] || { echo "Usage: bash infrastructure/scripts/restore_production.sh <imit-prod-*.tar.gz>" >&2; exit 1; }
[ -f "$ARCHIVE" ] || { echo "ERROR: archive not found: $ARCHIVE" >&2; exit 1; }
[ -f "$ENV_FILE" ] || { echo "ERROR: env file not found: $ENV_FILE" >&2; exit 1; }

COMPOSE=(docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE")

if "${COMPOSE[@]}" ps --status running --services 2>/dev/null | grep -qx "backend"; then
  echo "ERROR: backend is running. Stop it first:" >&2
  echo "  docker compose --env-file $ENV_FILE -f $COMPOSE_FILE stop backend" >&2
  exit 1
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
tar -xzf "$ARCHIVE" -C "$TMP"

[ -f "$TMP/database.dump" ] || { echo "ERROR: archive has no database.dump" >&2; exit 1; }
[ -f "$TMP/media.tar.gz" ] || { echo "ERROR: archive has no media.tar.gz" >&2; exit 1; }

if [ -f "$TMP/manifest.txt" ]; then
  echo "Manifest:"
  sed 's/^/  /' "$TMP/manifest.txt"
  EXPECTED_DB="$(grep '^database_sha256=' "$TMP/manifest.txt" | cut -d= -f2 || true)"
  EXPECTED_MEDIA="$(grep '^media_sha256=' "$TMP/manifest.txt" | cut -d= -f2 || true)"
  ACTUAL_DB="$(sha256sum "$TMP/database.dump" | awk '{print $1}')"
  ACTUAL_MEDIA="$(sha256sum "$TMP/media.tar.gz" | awk '{print $1}')"
  if [ -n "$EXPECTED_DB" ] && [ "$EXPECTED_DB" != "$ACTUAL_DB" ]; then
    echo "ERROR: database checksum mismatch. Archive is damaged." >&2; exit 1
  fi
  if [ -n "$EXPECTED_MEDIA" ] && [ "$EXPECTED_MEDIA" != "$ACTUAL_MEDIA" ]; then
    echo "ERROR: media checksum mismatch. Archive is damaged." >&2; exit 1
  fi
fi

echo "Restoring PostgreSQL database (existing volume, no volume deletion)..."
# --clean --if-exists replaces objects inside the existing database; the
# PostgreSQL data volume is kept.
"${COMPOSE[@]}" exec -T db pg_restore -U imit -d independent_mit --clean --if-exists --no-owner < "$TMP/database.dump" || {
  echo "WARNING: pg_restore reported errors (see above). Check the database before restarting." >&2
}

echo "Restoring uploaded media into the existing imit_media volume..."
# Clear the current media files, then unpack the archive. The volume itself stays.
"${COMPOSE[@]}" run --rm --no-deps -T backend sh -c 'find /app/backend/media -mindepth 1 -delete && tar xzf - -C /app/backend/media' < "$TMP/media.tar.gz"

echo "Restore complete. Start the backend again:"
echo "  docker compose --env-file $ENV_FILE -f $COMPOSE_FILE start backend"
