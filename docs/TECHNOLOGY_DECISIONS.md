# Technology Decisions

Recorded as short Architecture Decision Records. Each entry states the decision, why, and the trade-off accepted.

## TD-01 Backend: Django 6 + Django REST Framework
- **Decision:** Django 6.0 with DRF 3.18, SimpleJWT, django-cors-headers, dj-database-url, python-dotenv, reportlab, psycopg 3, whitenoise.
- **Why:** mature ORM and migrations for a data-heavy domain (curricula, grades, audit); DRF viewsets give consistent permissions, pagination and validation; Django admin is a ready maintenance backstop; a single language for all 14 backend apps.
- **Trade-off:** Django's conventions are heavier than a micro-framework; accepted for reliability and built-in admin/auth.

## TD-02 Database: SQLite by default, PostgreSQL by `DATABASE_URL`
- **Decision:** `dj_database_url.parse` reads `DATABASE_URL`; default is `backend/db.sqlite3`.
- **Why:** local-first means zero setup; one env variable switches to PostgreSQL for shared or container deployment (compose uses `postgres:17-alpine`).
- **Trade-off:** SQLite is single-writer; acceptable for personal/small-group use.

## TD-03 Frontend: React 19 + TypeScript + Vite 7, custom CSS
- **Decision:** React 19, react-router-dom 7, Vite 7, strict TypeScript, hand-written CSS design system (tokens, base, components). No UI component library.
- **Why:** small bundle, full control over accessibility and look (cardinal/navy academic identity), no dependency churn from UI frameworks; Vite gives fast dev server with `/api` and `/media` proxy.
- **Trade-off:** more CSS written by hand; components are simple and consistent.

## TD-04 Authentication: JWT (SimpleJWT) with manual client handling
- **Decision:** access token 12 h, refresh token 7 d; token blacklist app installed; tokens kept in `localStorage` under `imit_tokens`; `api.ts` attaches `Authorization: Bearer` and retries once on 401 after refresh.
- **Why:** decouples frontend and backend, works with the Vite proxy and container nginx, easy to test with `curl`.
- **Trade-off:** `localStorage` is readable by injected scripts; acceptable for local-first single-user deployment; a production hardening step is HTTP-only cookies. Documented in `SECURITY_ARCHITECTURE.md`.

## TD-05 AI: OpenAI-compatible HTTP client with offline knowledge-base fallback
- **Decision:** `integrations/ai_providers/client.py` calls any OpenAI-compatible `/chat/completions` endpoint using `urllib` (no SDK dependency). When `AI_PROVIDER=offline` or no key is set, agents use local knowledge sources and state “Offline knowledge-base mode”.
- **Why:** vendor-neutral; works with OpenAI, OpenRouter, Groq, Ollama, LM Studio; the platform remains fully usable and testable without external services or keys.
- **Trade-off:** offline mode cannot reason freely; it retrieves and composes from sources and says so.

## TD-06 Sandbox: Docker when available, else restricted local subprocess
- **Decision:** runner detects Docker; `LAB_USE_DOCKER=auto|true|false`. Local runner uses `preexec_fn` with `resource` limits (CPU, address space, file size, open files, core dumps), cleared environment, temporary work directory and timeout.
- **Why:** Labs must work honestly with and without Docker on the host. Docker gives stronger isolation on machines that have it, and the local fallback keeps the platform usable without it.
- **Trade-off:** local subprocess is not a complete security boundary against hostile code. The platform is for the learner's own code; documented limitation. See `SECURITY_ARCHITECTURE.md`.

## TD-07 Grading: deterministic auto-grading first, AI-assisted second, manual always available
- **Decision:** programming/lab work runs tests + rubric heuristics; written work uses AI (if configured) and is flagged AI-assisted; staff finalize. Finalized grades change only through reviews that create `GradeRevision` snapshots.
- **Why:** auditability; no silent overwrite of a grade; AI never has final authority.
- **Trade-off:** more steps for staff; intentional.

## TD-08 PDF: reportlab
- **Decision:** transcript PDF generated with reportlab (pure Python, no system libraries).
- **Why:** reliable on a minimal machine; no LaTeX or headless browser required.
- **Trade-off:** manual layout code for a simple one-page transcript.

## TD-09 Static files and production serving: whitenoise + nginx container
- **Decision:** backend serves collected static files with whitenoise (Django admin styling works with `DEBUG=false`); frontend container uses nginx to serve the SPA and proxy `/api`, `/admin`, `/media`, `/static`.
- **Why:** simple, dependable two-container deployment without extra services.
- **Trade-off:** Django development server is still used inside the backend container for simplicity; production should use a WSGI server (documented).

## TD-10 Calendar: projection, not duplication
- **Decision:** calendar endpoint composes events from class meetings, assessment deadlines, exam sessions, office-hour bookings, milestones and the `CalendarEvent` table; personal events live in `CalendarEvent`; booked office hours also create a linked event for ICS export; ICS parsing is small and self-contained (no external library).
- **Why:** one truth per item; avoids drift and duplicates.
- **Trade-off:** read logic touches several apps; mitigated by a single service function.

## TD-11 Data files: JSON in `academic_data/`
- **Decision:** catalogue and curriculum live as versioned JSON, loaded by `seed_academic` and by the admin import endpoint.
- **Why:** easy to review, diff and replace with verified data later; no database migration needed to change curriculum drafts.
- **Trade-off:** import validation must be explicit (implemented and tested).

## TD-12 Testing: Django test runner, one workflow test file
- **Decision:** 29 acceptance-style tests in `backend/tests/test_workflows.py` using DRF `APIClient`; frontend checked with `tsc` and `vite build`.
- **Why:** covers end-to-end behaviour of all twelve apps and cross-cutting rules quickly (about 45 s).
- **Trade-off:** no browser automation suite; UI flows were checked manually in the preview during the build.

## TD-13 Scripts: bash with plain coreutils
- **Decision:** `setup.sh`, `start.sh`, `stop.sh`, `backup.sh`, `restore.sh`, `package.sh` use only bash, curl, tar, zip/unzip, python3, sqlite3 (optional).
- **Why:** works on a bare Linux machine without extra tooling.
- **Trade-off:** Linux/macOS oriented; Windows users would need WSL or the Docker path.

## TD-14 Moodle and Jupyter: integration boundaries only
- **Decision:** reserved env variables and documented boundaries in `integrations/moodle/README.md` and `integrations/jupyter/README.md`; no active code in v1.0.
- **Why:** the twelve applications are self-contained; integrating external LMS or notebook servers adds authentication, data-mapping and security work that should not be half-done.
- **Trade-off:** no direct sync yet; the import format and API are ready to build on.
