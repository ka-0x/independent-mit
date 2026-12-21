#!/usr/bin/env bash
# Independent MIT — production backup (PostgreSQL dump + uploaded media).
#
# Runs against the running production stack (compose.production.yaml):
#   db container        -> pg_dump custom-format archive of database
#   backend container   -> tar.gz of the imit_media volume (/app/backend/media)
#
# It only reads data. It never stops, removes or replaces containers or volumes.
# Result: infrastructure/backups/production/imit-prod-<UTC stamp>.tar.gz
#         (contains database.dump, media.tar.gz, manifest.txt)
#
# Usage:
#   bash infrastructure/scripts/backup_production.sh
#   IMIT_ENV_FILE=/path/.env.production IMIT_BACKUP_DIR=/secure/dir bash infrastructure/scripts/backup_production.sh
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
BACKUP_DIR="${IMIT_BACKUP_DIR:-$ROOT/infrastructure/backups/production}"

[ -f "$ENV_FILE" ] || { echo "ERROR: env file not found: $ENV_FILE" >&2; exit 1; }
COMPOSE=(docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE")

mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR" 2>/dev/null || true

STAMP="$(date -u +%Y%m%d-%H%M%S)"
NAME="imit-prod-${STAMP}.tar.gz"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "Dumping PostgreSQL database (custom format)..."
"${COMPOSE[@]}" exec -T db pg_dump -U imit -d independent_mit -Fc > "$TMP/database.dump"
[ -s "$TMP/database.dump" ] || { echo "ERROR: database dump is empty." >&2; exit 1; }

echo "Archiving uploaded media..."
"${COMPOSE[@]}" run --rm --no-deps -T backend tar czf - -C /app/backend/media . > "$TMP/media.tar.gz"
[ -s "$TMP/media.tar.gz" ] || { echo "ERROR: media archive is empty." >&2; exit 1; }

{
  echo "independent-mit production backup"
  echo "created_utc=${STAMP}"
  echo "database_sha256=$(sha256sum "$TMP/database.dump" | awk '{print $1}')"
  echo "media_sha256=$(sha256sum "$TMP/media.tar.gz" | awk '{print $1}')"
  echo "media_files=$(tar -tzf "$TMP/media.tar.gz" | grep -vc '/$' || true)"
  echo "restore_with=bash infrastructure/scripts/restore_production.sh $BACKUP_DIR/$NAME"
} > "$TMP/manifest.txt"

tar -czf "$BACKUP_DIR/$NAME" -C "$TMP" manifest.txt database.dump media.tar.gz
chmod 600 "$BACKUP_DIR/$NAME"

echo "Backup written: $BACKUP_DIR/$NAME"
echo "Size: $(du -h "$BACKUP_DIR/$NAME" | cut -f1)"
cat "$TMP/manifest.txt"
echo
echo "Copy this archive off the server (encrypted storage or another host)."
