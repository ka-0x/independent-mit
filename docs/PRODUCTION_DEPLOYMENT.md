# Production Deployment (VPS)

This document explains how to deploy Independent MIT to a public VPS with
Docker Compose, HTTPS, PostgreSQL, and gunicorn.

The local development stack (`docker-compose.yml`, `start.sh`, SQLite) is
unchanged. Production uses separate files, a separate Compose project name
(`independent-mit-prod`), and separate volumes. It never touches the
development database volume (`independent-mit_imit_pgdata`).

## 1. Production stack

```
Internet
  |  HTTPS 80/443 (only published public ports)
  v
caddy            TLS certificate (automatic), security headers, reverse proxy
  v
frontend         nginx-unprivileged :8080, serves React SPA, proxies API/admin/static
  |              /media/ returns 404; nginx has no media volume
  v
backend          gunicorn (2 workers x 2 threads), Django config.settings_production
  |              runs as non-root uid 10001, read-only root filesystem, DEBUG=False
  |              authenticated downloads at /api/media/...
  v
db               PostgreSQL 17, private network only, no published port
                 data in volume independent-mit-prod_imit_pgdata
```

Files used by production:

| File | Purpose |
|------|---------|
| `compose.production.yaml` | Production stack definition |
| `.env.production.example` | Production environment template (placeholders only) |
| `infrastructure/docker/backend.production.Dockerfile` | gunicorn image, non-root, no compilers |
| `infrastructure/docker/frontend.production.Dockerfile` | Unprivileged nginx image |
| `infrastructure/docker/nginx.production.conf` | SPA routing, proxy, `/media/` denied, login rate limit |
| `infrastructure/docker/Caddyfile` | HTTPS reverse proxy; domain from `DOMAIN` |
| `backend/config/settings_production.py` | Fail-closed production settings |
| `backend/requirements-production.txt` | Runtime requirements plus gunicorn |
| `infrastructure/scripts/backup_production.sh` | PostgreSQL + media backup |
| `infrastructure/scripts/restore_production.sh` | Restore into the existing volumes |

All commands below assume you are in the project root on the VPS. Set a short
alias first:

```bash
cd ~/independent-mit
alias dprod='docker compose --env-file .env.production -f compose.production.yaml'
```

## 2. VPS prerequisites

1. A VPS with a public IPv4 address (2 GB RAM is a practical minimum) and
   Docker Engine with the Compose plugin:
   `docker --version`, `docker compose version`.
2. A DNS **A** record (and **AAAA** if IPv6 is enabled) that points
   `DOMAIN` to the VPS address. Caddy can obtain a certificate only after DNS
   resolves to this server.
3. Firewall: allow inbound **80/tcp** and **443/tcp** (and 443/udp for HTTP/3).
   Allow SSH for administration. Do not open 5432, 8001 or 8080. The production
   Compose file publishes none of those ports.
4. A dedicated non-root Linux user for deployment (member of the `docker`
   group), with the repository checked out from GitHub.
5. Enough disk space in `/var/lib/docker` and in the backup directory.

## 3. Environment variables

Create the production environment file. It is ignored by Git.

```bash
cp .env.production.example .env.production
chmod 600 .env.production
```

Generate a secret key and a strong database password:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(50))"
python3 -c "import secrets; print(secrets.token_hex(24))"
```

Edit `.env.production` and set every required value:

| Variable | Required | Meaning |
|----------|----------|---------|
| `DOMAIN` | Yes | Public host name, for example `mit.example.org`. No protocol, no path. Do not invent a value: use your real domain. |
| `DJANGO_SECRET_KEY` | Yes | Unique random value, at least 50 characters. Required. Weak values stop Django. |
| `POSTGRES_PASSWORD` | Yes | Strong password, at least 16 characters. Use letters and digits only, because compose builds `DATABASE_URL` from it. |
| `DJANGO_ALLOWED_HOSTS` | Yes | Comma-separated host names, usually the same as `DOMAIN`. `*` is rejected. |
| `CSRF_TRUSTED_ORIGINS` | Yes | Comma-separated `https://` origins, for example `https://mit.example.org`. |
| `CORS_ALLOWED_ORIGINS` | Recommended | Set to `https://mit.example.org`. The SPA calls the API on the same origin, so this is an extra restriction. |
| `HTTP_PORT`, `HTTPS_PORT` | No | Host ports for Caddy. Defaults: `80`, `443`. |
| `DJANGO_TIME_ZONE` | No | Default `UTC`. |
| `DJANGO_LOG_LEVEL` | No | Default `INFO`. |
| `AI_PROVIDER`, `AI_API_KEY`, `AI_BASE_URL`, `AI_MODEL` | No | External AI is off by default (`offline`). The API key stays on the server. |
| `LAB_EXECUTION_ENABLED`, `LAB_USE_DOCKER`, `IMIT_ENABLE_PUBLIC_LABS` | Fixed | Leave all three `false`. Lab execution is disabled in production. |

Public self-registration is fixed off in production (`ALLOW_PUBLIC_REGISTRATION =
False`). Setting `DJANGO_ALLOW_PUBLIC_REGISTRATION=true` stops Django from
starting. Do not try to enable it on a public server.

`POSTGRES_PASSWORD` is used only when the PostgreSQL volume is first created.
If you change it later, change it inside PostgreSQL as well, or restore from a
backup into a new deployment.

## 4. First deployment

```bash
# 1. Build both images (frontend build + backend image with collected static files)
dprod build

# 2. Create and start the database
dprod up -d db

# 3. Apply database migrations (separate step, safe to repeat)
dprod run --rm backend python manage.py migrate --noinput

# 4. Seed academic data WITHOUT demo accounts
#    (--no-demo-users keeps the 14 courses, curriculum, labs and assessments,
#     but creates no student/faculty/admin account with a known password)
dprod run --rm backend python manage.py seed_academic --no-demo-users

# 5. Create your own administrator account (interactive, strong password)
dprod run --rm backend python manage.py createsuperuser

# 6. Start the full stack (Caddy obtains the TLS certificate)
dprod up -d
```

You can also give the superuser the application administrator role, so the
Admin Dashboard and role checks work in the SPA:

```bash
dprod run --rm backend python manage.py shell -c "
from apps.identity.models import Role, User
u = User.objects.get(username='YOUR_ADMIN_USERNAME')
u.is_staff = True
role, _ = Role.objects.get_or_create(slug='administrator', defaults={'name': 'Administrator'})
u.roles.add(role)
u.save()
"
```

Do not run `seed_academic` without `--no-demo-users` on a public server. The
plain command creates demo accounts with published passwords and is intended
for local development only.

### Create accounts for students and instructors

Public self-registration is disabled in production. Accounts exist only when
an administrator creates them.

1. Open `https://YOUR_DOMAIN/admin/` and sign in with the superuser account.
2. Open **Users** → **Add user**. Enter a username and a strong password.
   Keep `is_active` checked. Save the user.
3. Assign application roles. Use the SPA **Admin Dashboard → Users & roles**
   tab (sign in as an administrator or superuser), or run:

```bash
dprod run --rm backend python manage.py shell -c "
from apps.identity.models import Role, StudentProfile, User
u = User.objects.get(username='NEW_USERNAME')
for slug in ['student']:  # or 'professor', 'teaching_assistant', 'grader', ...
    role, _ = Role.objects.get_or_create(slug=slug, defaults={'name': slug.replace('_', ' ').title()})
    u.roles.add(role)
if u.has_role('student'):
    StudentProfile.objects.get_or_create(user=u, defaults={'student_number': f'IMIT-{u.pk:05d}'})
print('roles:', sorted(u.role_slugs))
"
```

For an instructor, use the role `professor` (plus `teaching_assistant`,
`grader` or `laboratory_instructor` as needed). For an administrator, add
`administrator` and set `is_staff = True` in Django admin.

A user created in Django admin can sign in immediately with the password you
set. Do not create accounts with shared or published passwords.

## 5. Check the deployment

```bash
dprod ps
dprod logs --tail=50 caddy
dprod logs --tail=50 backend
curl -fsS https://YOUR_DOMAIN/api/health/
```

Expected health reply: `{"status": "ok", "service": "independent-mit", "version": "1.0.0"}`.

Check that internal services are not public (run from another machine):

```bash
curl -m 5 http://YOUR_DOMAIN:8001/api/health/   # must fail / time out
nc -zv YOUR_DOMAIN 5432                         # must fail
```

Open `https://YOUR_DOMAIN` in a browser. The HTTP address must redirect to HTTPS.

View logs:

```bash
dprod logs -f backend
dprod logs -f frontend
dprod logs -f caddy
```

Logs go to stdout. Django does not log secrets or environment values.

## 6. HTTPS details

- `DOMAIN` is the only domain input. Caddy reads it from the environment.
- Caddy stores certificates and account keys in the `independent-mit-prod_caddy_data`
  volume. Keep this volume between restarts to avoid new certificate requests.
- Caddy redirects HTTP to HTTPS automatically and adds HSTS and other headers.
- Django trusts `X-Forwarded-Proto: https` from the proxy, sets
  `SECURE_SSL_REDIRECT`, secure session/CSRF cookies, and HSTS.
- If DNS or port 80/443 is wrong, `dprod logs caddy` shows the certificate error.
  Fix DNS or firewall first; do not disable HTTPS.

## 7. Update and rollback

### 7.1 Before you update

1. Record the current state (checkpoint 1): git HEAD commit, image IDs and
   digests, migration state, baseline counts.
2. Preserve the current images with rollback tags (do not rely on `latest`):
   ```bash
   docker tag independent-mit-prod-backend:latest independent-mit-prod-backend:rollback-$(date -u +%Y%m%d-%H%M%S)
   docker tag independent-mit-prod-frontend:latest independent-mit-prod-frontend:rollback-$(date -u +%Y%m%d-%H%M%S)
   ```
3. Preserve the working environment file securely (mode 600, outside the tree):
   ```bash
   cp .env.production /secure/location/.env.production.before-update
   chmod 600 /secure/location/.env.production.before-update
   sha256sum /secure/location/.env.production.before-update
   ```
4. Preserve git state: record `git rev-parse HEAD`; tag it or create a rollback
   branch. Do not use `git checkout` on `main` to roll back.
5. Take and verify a backup:
   ```bash
   bash infrastructure/scripts/backup_production.sh
   ```
   Verify the archive and record its checksum and path (checkpoint 2).

### 7.2 Update

```bash
git pull --ff-only
dprod build
dprod run --rm backend python manage.py migrate --noinput
dprod up -d
dprod ps
```

Take a backup before every update (see `docs/BACKUP_AND_RESTORE.md`).

### 7.3 Rollback (corrected)

**[AUTH REQUIRED]** for every step below.

1. Stop application traffic so no new writes arrive:
   ```bash
   dprod stop backend frontend
   ```
2. Confirm no active application sessions on PostgreSQL (block writes).
3. Restore the database and media from the verified pre-update backup:
   ```bash
   bash infrastructure/scripts/restore_production.sh \
     infrastructure/backups/production/imit-prod-BEFORE-UPDATE.tar.gz
   ```
   `restore_production.sh` verifies checksums, runs `pg_restore --clean
   --if-exists`, and replaces media inside the existing volume. It never deletes
   a volume.
4. Restore configuration from the saved copy if it changed:
   ```bash
   cp /secure/location/.env.production.before-update .env.production
   chmod 600 .env.production
   ```
5. Switch to the preserved previous images (do not rebuild):
   ```bash
   # set the image in compose or run by digest/tag, then:
   dprod up -d backend frontend
   ```
6. Verify before reopening traffic:
   ```bash
   dprod exec backend python manage.py check
   dprod exec backend python manage.py showmigrations catalog
   curl -fsS https://YOUR_DOMAIN/api/health/
   ```
   Run the read-only integrity queries from `docs/DEPLOYMENT_READINESS_STAGE1.md`
   section E against the database.
7. Reopen traffic only after all checks pass.

Do not rely on a migration downgrade as the primary recovery path. Migrations
are not automatically reversible and may lose data. Restore from the verified
backup instead.

The release ZIP and `independent-mit-v1.0.sha256` in the parent folder are
release artifacts. Do not modify them during deployment.

## 8. Stop, restart, data safety

```bash
dprod stop        # stop containers, keep volumes
dprod down        # remove containers and networks, keep named volumes
```

Never run `dprod down -v` or `docker volume rm` on the production volumes:
`independent-mit-prod_imit_pgdata` (database),
`independent-mit-prod_imit_media` (uploads),
`independent-mit-prod_caddy_data` / `_caddy_config` (certificates).

The development stack is separate. Do not start `docker-compose.yml` and
`compose.production.yaml` with the same project name. The names are already
different (`independent-mit` and `independent-mit-prod`).

## 9. Local development still works

No production command is needed for local work:

```bash
cp .env.example .env
docker compose up -d --build
docker compose exec backend python manage.py seed_academic
```

The development Compose file, Dockerfiles, nginx config and `config.settings`
are unchanged. Local development keeps public registration and static media
serving. Accessing a resource file in the SPA uses the same authenticated
endpoint in both environments.

## 10. Production differences from development

| Item | Development (`docker-compose.yml`) | Production (`compose.production.yaml`) |
|------|------------------------------------|------------------------------------------|
| Web entry | nginx on `127.0.0.1:8080` | Caddy on public 80/443 with HTTPS |
| App server | Django `runserver` | gunicorn |
| Debug | `DEBUG=false` via compose, but dev settings | `config.settings_production`, refuses debug |
| Secrets | `.env` with fallbacks | required, weak values fail closed |
| Container user | root | backend uid 10001, frontend nginx-unprivileged |
| DB visibility | `127.0.0.1` not published | no published port, private `dbnet` |
| Media | Django DEBUG static serving (`/media/`) and authenticated `/api/media/...` | only authenticated `/api/media/...`; nginx `/media/` returns 404 |
| Registration | enabled in development | disabled; accounts created by administrators |
| Labs | enabled (local subprocess) | disabled (`IMIT_ENABLE_PUBLIC_LABS=false`) |
| Demo accounts | `seed_academic` creates them | `seed_academic --no-demo-users`; never auto-created |
| Volumes | `independent-mit_imit_*` | `independent-mit-prod_imit_*` |

## 11. Media access and registration

The production stack implements:

- **Private media downloads.** Uploaded files are stored in the backend media
  volume. Nginx does not mount that volume and returns 404 for `/media/`.
  Every download goes through Django at `/api/media/resources/<id>/` or
  `/api/media/submissions/<id>/` after authentication and a permission check.
- **Disabled registration.** `/api/auth/register/` returns HTTP 403 and creates
  no user. The production frontend build hides the registration link and the
  demo-account notice. Django admin and the administrator API remain available
  for authorised account creation.

Full rules are in `docs/PRODUCTION_SECURITY.md`.

## 12. Known deployment blockers

See the end of `docs/PRODUCTION_SECURITY.md`. The stack is ready for a public
VPS for a small trusted user group, but the risks listed there must be accepted
or fixed before an open, large-scale public service.

---

## 13. Isolated backup and restore testing

The backup and restore scripts support an optional `IMIT_COMPOSE_FILE` environment
variable for isolated testing. When unset, the default is `compose.production.yaml`.
See `docs/BACKUP_AND_RESTORE.md` sections 11 and 12 for details and test results.
