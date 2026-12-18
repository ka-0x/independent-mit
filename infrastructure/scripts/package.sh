#!/usr/bin/env bash
# Independent MIT — build a clean release archive.
# Output: <parent folder>/independent-mit-v1.0.zip containing a single root folder "independent-mit/".
# Excludes environments, caches, secrets, database dumps, uploads and build output.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PARENT="$(dirname "$ROOT")"
NAME="independent-mit"
VERSION="1.0"
OUT="${1:-$PARENT/independent-mit-v${VERSION}.zip}"

command -v zip >/dev/null 2>&1 || { echo "ERROR: 'zip' command not found. Install zip." >&2; exit 1; }

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
STAGE="$TMP/$NAME"
mkdir -p "$STAGE"

# Copy with exclusions
( cd "$ROOT" && tar -cf - \
    --exclude='./backend/.venv' \
    --exclude='./backend/venv' \
    --exclude='./backend/db.sqlite3' \
    --exclude='./backend/db.sqlite3-*' \
    --exclude='./backend/media' \
    --exclude='./backend/staticfiles' \
    --exclude='./frontend/node_modules' \
    --exclude='./frontend/dist' \
    --exclude='./frontend/.vite' \
    --exclude='*.tsbuildinfo' \
    --exclude='__pycache__' \
    --exclude='*.pyc' \
    --exclude='.pytest_cache' \
    --exclude='.env' \
    --exclude='.env.local' \
    --exclude='./infrastructure/backups/*.tar.gz' \
    --exclude='./infrastructure/backups/*.sqlite3' \
    --exclude='./infrastructure/backups/*.sql' \
    --exclude='./infrastructure/backups/*.json' \
    --exclude='.DS_Store' \
    --exclude='./independent-mit-v*.zip' \
    . ) | tar -xf - -C "$STAGE"

# Safety checks: no secrets or heavy folders in the staged copy
for forbidden in ".env" "backend/.venv" "frontend/node_modules" "backend/db.sqlite3" "backend/media" "frontend/dist"; do
  if [ -e "$STAGE/$forbidden" ]; then
    echo "ERROR: forbidden path found in release staging: $forbidden" >&2
    exit 1
  fi
done
if find "$STAGE" -name ".env" -o -name "*.pyc" -o -name "__pycache__" | grep -q .; then
  echo "ERROR: secrets or cache files found in release staging." >&2
  exit 1
fi

# Release manifest with checksums of all included files
( cd "$STAGE" && \
  { echo "# Independent MIT v${VERSION} — release file manifest"; \
    echo "# Generated: $(date -u +%Y-%m-%dT%H:%M:%SZ)"; \
    echo "# SHA256  relative-path"; \
    find . -type f ! -name "SHA256SUMS.txt" | LC_ALL=C sort | sed 's|^\./||' | xargs sha256sum; } > SHA256SUMS.txt )
FILE_COUNT="$(grep -vc '^#' "$STAGE/SHA256SUMS.txt")"

rm -f "$OUT"
( cd "$TMP" && zip -qr -X "$OUT" "$NAME" )

# Verify archive
unzip -tq "$OUT" >/dev/null || { echo "ERROR: zip integrity check failed." >&2; exit 1; }
if unzip -Z1 "$OUT" | grep -Ev "^${NAME}/" | grep -q .; then
  echo "ERROR: archive has entries outside the ${NAME}/ root." >&2
  exit 1
fi

( cd "$(dirname "$OUT")" && sha256sum "$(basename "$OUT")" > "$(basename "$OUT" .zip).sha256" )

echo "Release archive: $OUT"
echo "Files: $FILE_COUNT"
echo "Size: $(du -h "$OUT" | cut -f1)"
echo "SHA256: $(cut -d' ' -f1 "$(dirname "$OUT")/$(basename "$OUT" .zip).sha256")"
