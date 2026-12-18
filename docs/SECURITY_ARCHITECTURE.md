# Security Architecture

Independent MIT v1.0 is built for **local, single-user or small trusted-group use**. It includes solid application-level controls, and it has known limits that must be addressed before any internet-facing deployment.

## 1. Authentication

- Django custom user model with password validation (minimum 8 characters, common-password and similarity checks, numeric-only check).
- Passwords stored with Django's password hasher (PBKDF2 by default).
- JWT access token (12 h) and refresh token (7 d) from `djangorestframework-simplejwt`; refresh tokens can be blacklisted (`token_blacklist` app).
- Login returns user info; the SPA stores tokens in `localStorage` (`imit_tokens`) and sends `Authorization: Bearer`.
- On 401 the client attempts one refresh; on failure it clears tokens and returns to login.
- Django admin: `/admin/` requires a Django staff user (`is_staff`); seeded administrator is configured accordingly.

**Limits:** tokens in `localStorage` are accessible to injected scripts; no MFA; no rate limit specific to login beyond global anonymous throttling (60/min). For public deployment use HTTPS-only cookies and a login throttle or reverse-proxy rate limiting.

## 2. Authorisation

- Role model: `student`, `professor`, `teaching_assistant`, `grader`, `lab_instructor`, `advisor`, `administrator`; multiple roles per user.
- Server-side checks on every viewset action (`IsAdmin`, `IsGraderOrAdmin`, `is_staff_user`, role checks in viewsets). The UI hides controls but never is the security boundary.
- Object scoping: student-owned querysets filtered by `request.user` (records, plans, timetables, sessions, submissions, calendar events, AI sessions, bookings, notifications).
- Grade integrity: grading, finalization and review resolution are restricted to grader/professor/administrator roles. Finalized grades are changed only by the review flow, which records `GradeRevision` snapshots and audit log entries.
- Staff cannot grant themselves roles; only administrators can change roles.
- Profile and registration endpoints ignore privileged fields (`is_staff`, roles) from client input.

## 3. Input validation and uploads

- DRF serializers validate types, lengths, enums and cross-field rules (dates, points, late policy, grade bounds, booking capacity).
- Upload allow-list: extensions in `ALLOWED_UPLOAD_EXTENSIONS` (`.pdf`, `.txt`, `.md`, `.py`, `.c`, `.h`, `.cpp`, `.hpp`, `.json`, `.csv`, `.zip`, `.png`, `.jpg`, `.jpeg`, `.webp`, `.mp4`, `.webm`, `.ipynb`, `.s`, `.asm`).
- Size limit: `MAX_UPLOAD_SIZE` (default 20 MB) enforced by Django upload settings and serializer checks.
- Uploaded files are served from `MEDIA_ROOT` under `/media/` only when `DEBUG=true`; in the Docker stack nginx proxies `/media/` to the backend.
- HTML from AI replies and user markdown is rendered by a small custom renderer that escapes text (no `dangerouslySetInnerHTML` of raw HTML).

## 4. Code execution sandbox

The laboratory executes student code (`laboratories/services.py`).

**Order of preference**
1. **Docker** if installed and `LAB_USE_DOCKER` is not `false`: container runs with no network, memory/CPU/process limits, read-only-ish temporary directory, timeout.
2. **Local subprocess with rlimits** (`LAB_USE_DOCKER=false`, or Docker missing and mode `auto`):
   - `RLIMIT_CPU` (seconds), `RLIMIT_AS` (memory), `RLIMIT_FSIZE` (16 MB), `RLIMIT_NOFILE` (64), `RLIMIT_CORE` (0);
   - cleared environment; temporary working directory; subprocess timeout;
   - output truncated at `LAB_MAX_OUTPUT_CHARS` (20 000 characters).

**Limits:** the local subprocess runner is **not a full security boundary** against deliberately hostile code (it shares the OS kernel and user account). It is suitable for the learner's own code and exercises in a trusted local environment. For untrusted third-party code, install Docker and set `LAB_USE_DOCKER=true` so the runner fails closed if Docker is absent.

Toolchains are detected at runtime; missing compilers are reported, never simulated.

## 5. AI provider and data sharing

- Default `AI_PROVIDER=offline`: no external requests, no data leaves the machine.
- With `AI_PROVIDER=openai_compatible`: the backend sends the system prompt, recent conversation messages and retrieved course excerpts to the configured `AI_BASE_URL`. Nothing else is sent (no password, no other students' data). The operator chooses the provider and is responsible for its data policy.
- The API key stays on the server in `.env`; it is never sent to the browser. `/api/ai/status/` reports configured mode and model name only.
- AI replies store mode, model and citations. AI cannot finalize grades or change records.
- Network errors and missing keys degrade to a clear error, not to invented output.

## 6. Transport and headers

- Local: HTTP on `127.0.0.1` only (both servers bind loopback).
- Docker: frontend published on `127.0.0.1:8080`, backend on `127.0.0.1:8001`.
- Django security middleware enabled; CSRF middleware active for session endpoints; CORS restricted to listed origins.
- `X-Frame-Options` (Django default via middleware) and `nosniff` for whitenoise static files.

## 7. Secrets

- `.env` is git-ignored and excluded from release archives (checked by `package.sh`).
- `.env.example` contains placeholders only.
- `setup.sh` generates a random `DJANGO_SECRET_KEY` when creating `.env`.
- No secrets are committed in code; the fallback `SECRET_KEY` in settings is for local development only and must be replaced for any shared deployment.

## 8. Auditability

`AuditLog` records logins, role changes, catalogue imports, record creation, grade finalization and review decisions with actor, action, object and summary. Administrators can read it in the Admin Dashboard and via `/api/audit-logs/`.

## 9. Privacy

- All study data stays in `backend/db.sqlite3` (or your PostgreSQL) and `backend/media/`.
- No telemetry, analytics services or third-party scripts are loaded by the frontend.
- No cookies are used by the SPA; only `localStorage` for tokens and theme.

## 10. Known gaps and hardening checklist for public deployment

- [ ] Serve over HTTPS only; set `DJANGO_DEBUG=false`, strong `DJANGO_SECRET_KEY`, real `DJANGO_ALLOWED_HOSTS`.
- [ ] Replace demo accounts and passwords; consider disabling open registration.
- [ ] Move tokens to secure HTTP-only cookies (requires CSRF handling) or shorten lifetimes.
- [ ] Add a production WSGI server (gunicorn/uwsgi) instead of `runserver`.
- [ ] Run the sandbox with Docker (`LAB_USE_DOCKER=true`) and never expose the laboratory to untrusted users without it.
- [ ] Add login-specific rate limiting and account lockout at the reverse proxy or via a package.
- [ ] Regular encrypted backups stored off-machine.
- [ ] Review the AI provider's data processing terms if external AI is enabled.

## 11. Reporting

This is an independent project without a security team. If you find a problem, document the reproduction steps and fix it locally before sharing the deployment; do not expose the instance publicly until the checklist above is complete.
