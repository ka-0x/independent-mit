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
if [ -n "${IMIT_COMPOSE_FILE:-}" ]; then
  case "$IMIT_COMPOSE_FILE" in
    /*) COMPOSE_FILE="$IMIT_COMPOSE_FILE" ;;
    *) COMPOSE_FILE="$ROOT/$IMIT_COMPOSE_FILE" ;;
  esac
else
  COMPOSE_FILE="$ROOT/compose.production.yaml"
fi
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
# Use --exit-on-error so pg_restore stops at the first genuine error and
# returns non-zero.  --clean --if-exists ensures DROP statements for objects
# that do not yet exist are silently skipped (NOTICE, not error), so there are
# no false positives.  Any non-zero exit code is treated as a real failure.
set +e
"${COMPOSE[@]}" exec -T db pg_restore -U imit -d independent_mit \
  --clean --if-exists --no-owner --exit-on-error < "$TMP/database.dump"
PG_RESTORE_RC=$?
set -e
if [ "$PG_RESTORE_RC" -ne 0 ]; then
  echo "ERROR: pg_restore failed with exit code $PG_RESTORE_RC. Database restore aborted." >&2
  echo "ERROR: Media replacement will NOT be attempted." >&2
  exit 1
fi
echo "PostgreSQL restore completed successfully."

echo "Restoring uploaded media into the existing imit_media volume..."
# Extract into a staging directory first, validate, then swap. The original
# media is preserved until the new archive is fully extracted and validated.
STAGE_DIR="/tmp/imit-media-restore-$$"
"${COMPOSE[@]}" run --rm --no-deps -T backend sh -c "
  set -e
  rm -rf '$STAGE_DIR'
  mkdir -p '$STAGE_DIR'
  tar xzf - -C '$STAGE_DIR'
  # Validate extraction produced at least one entry or an empty-but-valid archive.
  test -d '$STAGE_DIR'
" < "$TMP/media.tar.gz" || {
  echo "ERROR: media archive extraction failed. Existing media is unchanged." >&2
  "${COMPOSE[@]}" run --rm --no-deps -T backend rm -rf "$STAGE_DIR" 2>/dev/null || true
  exit 1
}

# Swap: move current media to backup, move staged to destination, then remove backup.
"${COMPOSE[@]}" run --rm --no-deps -T backend sh -c "
  set -e
  BACKUP_DIR='/tmp/imit-media-backup-$$'
  if [ -d /app/backend/media ]; then
    mv /app/backend/media \"\$BACKUP_DIR\"
  fi
  mkdir -p /app/backend/media
  # Move staged contents into the destination.
  if [ -d '$STAGE_DIR' ]; then
    cp -a '$STAGE_DIR'/.' /app/backend/media/
  fi
  rm -rf '$STAGE_DIR' \"\$BACKUP_DIR\"
" || {
  echo "ERROR: media replacement failed. Attempting rollback." >&2
  "${COMPOSE[@]}" run --rm --no-deps -T backend sh -c "
    BACKUP_DIR='/tmp/imit-media-backup-$$'
    if [ -d \"\$BACKUP_DIR\" ]; then
      rm -rf /app/backend/media
      mv \"\$BACKUP_DIR\" /app/backend/media
    fi
    rm -rf '$STAGE_DIR'
  " 2>/dev/null || true
  exit 1
}
echo "Media restore completed."

echo "Restore complete. Start the backend again:"
echo "  docker compose --env-file $ENV_FILE -f $COMPOSE_FILE start backend"
