#!/usr/bin/env bash
# Independent MIT — first-time local setup.
# Creates the Python environment, installs packages, prepares .env, migrates and seeds the database.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

say() { printf '\n==> %s\n' "$1"; }
fail() { printf 'ERROR: %s\n' "$1" >&2; exit 1; }

# --- Check tools -----------------------------------------------------------
command -v python3 >/dev/null 2>&1 || fail "python3 not found. Install Python 3.12 or newer."
command -v npm >/dev/null 2>&1 || fail "npm not found. Install Node.js 20 or newer."
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)' \
  || fail "Python 3.12 or newer is required (found $(python3 --version))."

# --- Environment file ------------------------------------------------------
if [ ! -f .env ]; then
  say "Creating .env from .env.example"
  cp .env.example .env
  if command -v python3 >/dev/null 2>&1; then
    SECRET="$(python3 -c 'import secrets; print(secrets.token_urlsafe(50))')"
    if sed --version >/dev/null 2>&1; then
      sed -i "s|^DJANGO_SECRET_KEY=.*|DJANGO_SECRET_KEY=${SECRET}|" .env
    else
      sed -i '' "s|^DJANGO_SECRET_KEY=.*|DJANGO_SECRET_KEY=${SECRET}|" .env
    fi
  fi
  echo "Edit .env to change ports, AI provider or database settings."
else
  say ".env already exists — keeping it"
fi

# --- Backend ---------------------------------------------------------------
say "Creating Python virtual environment (backend/.venv)"
cd "$ROOT/backend"
[ -d .venv ] || python3 -m venv .venv
say "Installing Python packages"
.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/python -m pip install --quiet -r requirements.txt

say "Applying database migrations"
.venv/bin/python manage.py migrate --noinput

say "Seeding demo academic data (idempotent)"
.venv/bin/python manage.py seed_academic

say "Collecting static files"
.venv/bin/python manage.py collectstatic --noinput >/dev/null

# --- Frontend --------------------------------------------------------------
say "Installing frontend packages (npm install)"
cd "$ROOT/frontend"
npm install --no-audit --no-fund

say "Setup complete."
echo "Next: bash infrastructure/scripts/start.sh"
echo "Then open: http://127.0.0.1:5173"
echo "Demo accounts: student / StudentPass123!   faculty / FacultyPass123!   admin / AdminPass123!"
