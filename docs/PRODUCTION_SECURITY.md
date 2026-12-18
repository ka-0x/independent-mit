# Production Security

This document records the security audit of Independent MIT v1.0 and the
controls in the production configuration (`compose.production.yaml`).
It is a living checklist, not a guarantee.

## 1. Security issues found in the original stack

| # | Issue | Severity | Status |
|---|-------|----------|--------|
| 1 | Backend ran Django `runserver` in the Docker stack | High | Fixed in production: gunicorn |
| 2 | `DEBUG=false` returned 404 for all uploaded files (`/media/`) | High (broken uploads) | Fixed in production: nginx serves read-only media volume with safe types |
| 3 | Lab runner enabled; inside the container it fell back to an unconfined subprocess | Critical | Fixed in production: `settings_production` forces execution off and refuses `IMIT_ENABLE_PUBLIC_LABS=true` |
| 4 | `seed_academic` always created `student`, `faculty`, `admin` with published passwords | High | Fixed: `--no-demo-users`; production docs never create them |
| 5 | Weak fallback `SECRET_KEY` and `POSTGRES_PASSWORD` (`change-me-...`) | High | Fixed: production settings fail closed; compose requires variables |
| 6 | No HTTPS, secure cookies, HSTS or proxy SSL header | High | Fixed: Caddy TLS + production settings |
| 7 | Containers ran as root | Medium | Fixed: backend uid 10001, unprivileged nginx; Caddy/db official images |
| 8 | `POSTGRES_PASSWORD` embedded in URL without required check | Medium | Fixed: `:?` required variables, password length/weakness check |
| 9 | Backend and frontend ports published on host loopback | Medium | Fixed: no host ports in production; only Caddy 80/443 |
| 10 | No healthcheck on frontend; migrations ran on every backend start | Medium | Fixed: healthchecks on db/backend/frontend; migration is an explicit deploy step |
| 11 | No login rate limit | Medium | Fixed: nginx `limit_req` on `/api/auth/login/` (10 requests/min per IP, burst 5) |
| 12 | Uploaded files were served directly under `/media/` with no auth | High | Fixed: nginx denies `/media/`; Django serves files only after auth and object permission checks |
| 13 | Open self-registration (`/api/auth/register/`) | Medium | Fixed: production settings disable registration and the production UI hides it |
| 14 | No logging configuration | Low | Fixed: console logging to stdout for Docker |
| 15 | Media backup and DB backup procedures were SQLite-only scripts | Medium | Fixed: `backup_production.sh` / `restore_production.sh` |

## 2. Controls in the production profile

**Configuration fails closed.** `backend/config/settings_production.py` stops
start-up when:
- `DJANGO_DEBUG` is true,
- `DJANGO_SECRET_KEY` is missing, shorter than 50 characters, or a known placeholder,
- `DATABASE_URL` is not PostgreSQL or the password is shorter than 16 characters or a placeholder,
- `DJANGO_ALLOWED_HOSTS` is empty or contains `*`,
- `CSRF_TRUSTED_ORIGINS` is missing or contains a non-HTTPS origin,
- `IMIT_ENABLE_PUBLIC_LABS=true`.

**Transport and cookies.** `SECURE_PROXY_SSL_HEADER`, `USE_X_FORWARDED_HOST`,
`SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS=31536000` (with subdomains and
preload), `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`,
`SESSION_COOKIE_HTTPONLY`, `SameSite=Lax`, `X_FRAME_OPTIONS=DENY`,
`SECURE_CONTENT_TYPE_NOSNIFF`, `Referrer-Policy: same-origin`.

**Container hardening.**
- Backend: gunicorn, non-root uid 10001, read-only root filesystem, `/tmp`
  `noexec,nosuid`, no compilers in the image, no Docker socket, no package
  build tools. Writable paths: only the media volume.
- Frontend: `nginxinc/nginx-unprivileged` on 8080, media volume mounted read-only.
- Database: no published port; private `dbnet` network with `internal: true`.
- All services: `no-new-privileges`, restart `unless-stopped`, healthchecks
  (db, backend, frontend).
- Only Caddy publishes ports (80/443). No container mounts the Docker socket.

**Network layout.**
- `dbnet` (internal): db + backend only. No route to the internet.
- `webnet`: caddy + frontend + backend. Backend needs egress only for an
  optional external AI provider.

**Secrets.** `.env` and `.env.production` are ignored by Git and excluded from
Docker build context. `.env.production.example` has placeholders only. Secrets
reach containers through `env_file` / environment, never through images. Logs
do not print environment values.

**Authenticated media access.** nginx does not mount the media volume and
returns 404 for `/media/` (and exact `/media`). Django is the only path to an
uploaded file:

| Endpoint | Who can download |
|----------|------------------|
| `GET /api/media/resources/<id>/` | Academic staff and administrators (`administrator`, `professor`, `teaching_assistant`, `grader`, `laboratory_instructor`, or superuser); the uploader; a student with a non-dropped enrolment in the resource's course |
| `GET /api/media/submissions/<id>/` | The student who owns the submission; academic staff and administrators in the roles above; superuser |

Rules:
- Unauthenticated request → HTTP 401.
- Authenticated but not permitted → HTTP 403.
- Missing record or missing file → HTTP 404.
- The file path comes only from the database record; the request cannot supply
  a path. The resolved path must be inside `MEDIA_ROOT`; paths that escape it
  (for example `../`) return 404.
- Responses use Django `FileResponse` as an attachment with
  `Content-Type: application/octet-stream`, `X-Content-Type-Options: nosniff`,
  `Content-Security-Policy: default-src 'none'; sandbox` and
  `Cache-Control: private, no-store`. No absolute server path is sent.
- The SPA downloads resource files with the signed-in API token and saves the
  returned file as a blob. The public URL field is the API endpoint, never
  `/media/...`.
- Upload allow-list and size limits in Django are unchanged.
- Nothing under `/media/` is public. Course resources require authentication
  and course enrolment (or staff role), so no file is intentionally public.

**Academic data vs demo users.** `seed_academic --no-demo-users` loads courses,
curriculum, agents, labs and assessments only. It creates no users. Production
steps create an administrator manually with `createsuperuser`.

**Public registration is disabled.** Production settings set
`ALLOW_PUBLIC_REGISTRATION = False`; `DJANGO_ALLOW_PUBLIC_REGISTRATION=true`
stops Django from starting. `POST /api/auth/register/` returns HTTP 403 and
creates no account. The production frontend build
(`VITE_ALLOW_REGISTRATION=false`) hides the registration form, links and the
demo-account notice. Local development keeps registration enabled.

**Account provisioning.** Administrators create users in Django admin
(`/admin/` → Users → Add user, with a strong password) and assign application
roles in the SPA Admin Dashboard or with the management shell command in
`docs/PRODUCTION_DEPLOYMENT.md`. The admin user API (`/api/users/`) remains
restricted to users with the `administrator` role or superusers. Anonymous
users cannot create accounts through it.

## 3. Laboratory code execution policy

Production disables all student code execution:
- `settings_production` sets `LAB_EXECUTION_ENABLED = False` and
  `LAB_USE_DOCKER = False` unconditionally.
- `IMIT_ENABLE_PUBLIC_LABS=true` raises `ImproperlyConfigured` (fail closed).
- API calls to `/api/lab/run/` and `/api/lab-exercises/{id}/run/` return
  HTTP 403 with the disabled message.
- Programming submissions still save. Automated test runs are skipped without
  a server error, and grading falls back to AI or manual review.
- `/api/lab/capabilities/` reports `execution_enabled: false`; the UI shows
  `EXECUTION DISABLED`.

Local development keeps the existing behavior (`LAB_EXECUTION_ENABLED=true`).

**What is needed before enabling labs later**

1. A separate sandbox service (for example gVisor, Firecracker microVM or a
   dedicated worker host) with no host Docker socket mounted into Django.
2. Network egress disabled by default, strict CPU/memory/pids/disk limits,
   read-only root, non-root user, hard timeouts, output limits, cleanup.
3. A request queue with authentication and per-user quotas; no synchronous
   arbitrary execution inside a web worker.
4. Verified escape and abuse tests, monitoring and an incident procedure.
5. Only after those exist: implement that backend and add a separate,
   documented opt-in. Do not set `IMIT_ENABLE_PUBLIC_LABS=true` on this release.

The existing host Docker runner mounts the Docker socket or CLI access, which
gives effective root control of the host. The existing local subprocess runner
shares the kernel and user account. Neither is acceptable for untrusted public
code.

## 4. Remaining risks (not fixed, require accept or follow-up)

1. **JWT in `localStorage`.** Access tokens live in browser storage, where an XSS
   bug could read them. React escapes output, but HTTP-only cookies would be
   stronger. Token lifetime is 12 hours (access) and 7 days (refresh).
2. **No MFA, no account lockout.** Login is rate-limited per IP at nginx, not per
   account. Distributed password guessing is still possible with weak passwords.
3. **Uploads are not virus-scanned.** Extensions and size are checked; content
   is not inspected. Files are always downloaded as attachments with a neutral
   content type, which limits browser-side execution.
4. **Staff access is role-wide, not course-scoped.** Academic staff roles can
   download submission attachments for any course, matching the existing
   submission review model. Restrict staff to their courses if that is required.
5. **Backups are not encrypted by the scripts.** Store archives on encrypted
   storage and copy them off-site.
6. **Single host.** No high availability; database and app share one VPS.
7. **Image tags are not pinned by digest.** Rebuilds can pick up newer base
   image patches. Review and rebuild regularly, and watch security notices.
8. **No central monitoring or alerting.** Health checks are local to Docker.
   Add an external uptime check for `/api/health/` and log shipping if needed.
9. **AI provider (optional).** If enabled, prompts and course excerpts leave the
   server to the configured provider. Review that provider's data policy.
10. **Django admin at `/admin/`.** It is password-protected and served over
    HTTPS, but it is publicly reachable. Use a strong admin password.
11. **File downloads pass through gunicorn.** Large files use Django
    `FileResponse` through the backend workers. For very large files or high
    download load, add an nginx `X-Accel-Redirect` handler after Django
    authorises the request. This is an operational scaling limit, not an access
    control gap.

## 5. Operational rules

- Never commit `.env`, `.env.production`, dumps, backups or media.
- Do not mount `/var/run/docker.sock` into any production container.
- Do not open ports 5432, 8001 or 8080 in the VPS firewall.
- Keep the host patched, Docker updated, and disk space monitored.
- Review `dprod logs` after every deployment.
- Keep the release ZIP and checksum unchanged.
- Do not mount the media volume into the frontend/nginx container.
- Do not enable public registration in production; create accounts in Django
  admin or the administrator UI.
- Media access rules are covered by `backend/tests/test_security_media_registration.py`.
  Run it after changes to files, roles, courses or registration.
