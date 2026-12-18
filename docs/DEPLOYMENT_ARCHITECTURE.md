# Deployment Architecture

Three deployment options are supported, in order of test status.

## 1. Local computer (tested in this release)

```
bash infrastructure/scripts/setup.sh   # once
bash infrastructure/scripts/start.sh   # every time
```

- Backend: `127.0.0.1:8001` (Django runserver, `--noreload`), SQLite at `backend/db.sqlite3`, media at `backend/media/`.
- Frontend: `127.0.0.1:5173` (Vite dev server with `/api` and `/media` proxy to `BACKEND_URL`).
- Logs: `/tmp/imit-backend.log`, `/tmp/imit-frontend.log`.
- Stop: Ctrl+C or `bash infrastructure/scripts/stop.sh`.

Port 8001 is the default because port 8000 is commonly occupied. Change it with `IMIT_BACKEND_PORT` on `start.sh`; Vite receives `BACKEND_URL` automatically. To use a manually started frontend, set `BACKEND_URL` in its environment or edit `frontend/vite.config.ts`.

Requirement: Python 3.12+, Node 20+, `npm`, `curl`, `tar`. Optional: gcc/g++, Docker, RISC-V toolchain.

## 2. Docker Compose (tested on Ubuntu 26.04)

The stack was built and tested with Docker Engine 29.10.2 and Docker Compose v5.8.1: containers healthy, PostgreSQL migrations and seed applied, nginx proxy and login verified. See `PROJECT_STATUS.md` for the full results.

```
cp .env.example .env
# edit .env: DJANGO_SECRET_KEY
# optional: POSTGRES_PASSWORD (default password is not for public use)
docker compose up -d --build
docker compose exec backend python manage.py seed_academic
```

The compose file overrides the local `.env` values: it always uses PostgreSQL, `DJANGO_DEBUG=false`, and `LAB_USE_DOCKER=false` inside the backend container.

Services:
- `db`: `postgres:17-alpine`, data in volume `imit_pgdata`, not published to the host.
- `backend`: built from `infrastructure/docker/backend.Dockerfile` (Python 3.12-slim, requirements, whitenoise for static). On start: migrate, collectstatic, runserver on `0.0.0.0:8001`. Published on `127.0.0.1:8001` only. Media in volume `imit_media`. Healthcheck on `/api/health/`.
- `frontend`: built from `infrastructure/docker/frontend.Dockerfile` (Node 24 build, nginx 1.29 runtime). nginx serves the SPA and proxies `/api/`, `/admin/`, `/media/`, `/static/` to `backend:8001`. Published on `127.0.0.1:8080`.

Open `http://127.0.0.1:8080`. Stop with `docker compose down`. Update with `docker compose build && docker compose up -d`.

Notes:
- The backend container uses Django's development server for simplicity. For production, switch to gunicorn/uwsgi behind nginx with HTTPS.
- `LAB_USE_DOCKER=false` in compose because executing Docker inside the backend container would need a Docker socket mount, which is a large security risk. Use the local subprocess runner inside Compose, or run the backend on the host with Docker installed for containerised labs.
- If you change `POSTGRES_PASSWORD` after first start, update the password in PostgreSQL as well (the volume keeps the initial credentials).

## 3. Manual / production-style deployment (guidance)

1. **Database:** managed PostgreSQL; set `DATABASE_URL`.
2. **Backend:** install `backend/requirements.txt` in a virtualenv on the server; run migrations; `collectstatic`; serve with a WSGI server (e.g. gunicorn) as a systemd service, bound to `127.0.0.1:8001`.
3. **Frontend:** `cd frontend && npm ci && npm run build`; serve `frontend/dist` with nginx; proxy `/api/`, `/media/`, `/admin/`, `/static/` to the backend.
4. **HTTPS:** TLS certificate on nginx (Let's Encrypt or internal CA); redirect HTTP → HTTPS; set `DJANGO_DEBUG=false`, strong `DJANGO_SECRET_KEY`, correct `DJANGO_ALLOWED_HOSTS` and `CORS_ALLOWED_ORIGINS`.
5. **Accounts:** change or remove demo accounts; create your own administrator; disable open registration if the instance is public (code change or proxy rule).
6. **Labs:** install Docker on the host and set `LAB_USE_DOCKER=true` so untrusted code is isolated; otherwise limit access to trusted users.
7. **Backups:** schedule `pg_dump` (or `backup.sh` for SQLite) and copy media to off-site storage; test restore.
8. **Monitoring:** check `/api/health/` externally; collect Django/nginx logs; disk space for media.

## 4. Environment variables

| Variable | Default | Used by |
|----------|---------|---------|
| `DJANGO_SECRET_KEY` | dev fallback (change) | Django |
| `DJANGO_DEBUG` | `true` | Django |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Django |
| `DJANGO_TIME_ZONE` | `UTC` | Django |
| `DATABASE_URL` | `sqlite:///backend/db.sqlite3` | Django |
| `CORS_ALLOWED_ORIGINS` | localhost:5173/8080 variants | Django |
| `MAX_UPLOAD_SIZE` | `20971520` (20 MB) | Django |
| `AI_PROVIDER` | `offline` | AI client |
| `AI_API_KEY`, `AI_BASE_URL`, `AI_MODEL`, `AI_REQUEST_TIMEOUT` | empty, OpenAI URL, `gpt-4o-mini`, `60` | AI client |
| `LAB_EXECUTION_ENABLED` | `true` | Laboratory |
| `LAB_USE_DOCKER` | `auto` | Laboratory runner (`auto`, `true`, `false`) |
| `MEDIA_ROOT` | `backend/media` | Django |
| `BACKEND_URL` | `http://127.0.0.1:8001` | Vite dev proxy |
| `IMIT_BACKEND_PORT`, `IMIT_FRONTEND_PORT` | `8001`, `5173` | `start.sh` |
| `MOODLE_BASE_URL`, `MOODLE_TOKEN`, `MOODLE_COURSE_MAP` | empty | reserved for future Moodle integration |

## 5. Backup and restore

- SQLite local: `bash infrastructure/scripts/backup.sh` → `infrastructure/backups/imit-backup-<UTC stamp>.tar.gz` (database + media + manifest + checksum).
- Restore: stop servers, `bash infrastructure/scripts/restore.sh <archive>` (verifies checksum, saves the current DB first).
- PostgreSQL: `pg_dump "$DATABASE_URL" -Fc -f imit-$(date +%F).dump`; restore with `pg_restore`.
- Media folder `backend/media/` (or the `imit_media` volume) must be backed up together with the database.

## 6. Release packaging

`bash infrastructure/scripts/package.sh` creates `independent-mit-v1.0.zip` next to the project folder with a single root `independent-mit/`, excluding `.venv`, `node_modules`, databases, media, build output, caches and secrets. It writes `SHA256SUMS.txt` inside the archive, checks the zip integrity and root layout, and writes `independent-mit-v1.0.sha256` beside the archive.
